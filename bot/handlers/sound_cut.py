from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.types import Message, FSInputFile, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext
from aiogram.exceptions import TelegramBadRequest
from aiogram.enums import ChatAction
from aiogram.utils.chat_action import ChatActionSender


from bot.keyboards import cancel_operation
from bot.bot_states import botState
from bot.services import parse_cut_range, trim_audio, clean

import logging
import os

router = Router()

log = logging.getLogger(__name__)

MAX_DOWNLOAD_SIZE = 20 * 1024 * 1024

@router.message(Command("sound_cut"))
async def soundCut(msg: Message, state: FSMContext):
    await msg.answer(
        "Waiting the sound...",
        reply_markup=cancel_operation()
    )

    await state.set_state(botState.wait_audio_cut)


@router.message(botState.wait_audio_cut, F.audio | F.voice)
async def waitingTiming(msg: Message, state: FSMContext, bot: Bot):
    audio = msg.audio or msg.voice
        
    if audio.file_size and audio.file_size > MAX_DOWNLOAD_SIZE:
        size_mb = round(audio.file_size / (1024 * 1024), 1)
        await msg.answer(
            f"⚠️ **Error**: The file size is too large - **{size_mb} MB**. Please try sending an audio with a smaller file size.",
            parse_mode="Markdown"
        )
        return

    os.makedirs("temp", exist_ok=True)
    input_path = f"temp/cut_in_{msg.from_user.id}.mp3"

    try:
        await bot.download(audio, destination=input_path)
    except TelegramBadRequest as e:
        if "file is too big" in str(e).lower():
            await msg.answer(
                "⚠️ **Error**: Telegram declined downloading - the file size limit exceeded",
                parse_mode="Markdown"
            )
            return

    file_title: str | None = getattr(audio, "title", "trimmed_audio") or "trimmed_audio"
    duration: int | None = getattr(audio, "duration", None) # duration seconds

    await state.update_data(
        cut_input_path=input_path,
        cut_file_title=file_title,
        audio_duration=duration,
        is_voice=msg.voice is not None,
    )

    await state.set_state(botState.timing_sound_cut)

    await msg.answer(
        "🔊 Downloading succeed.\n"
        "⏱ **Specify trimming interval:**\n\n"
        "Write the beginning and end through a hyphen or space.\n"
        "*or you can send just the beginning timing and the end will be by default*\n"
        "For example:\n"
        "• `0:15 - 0:45`\n"
        "• `1:20 - 2:05`\n"
        "• `30 75` (seconds)",
        parse_mode="Markdown"
    )

@router.message(botState.timing_sound_cut, F.text)
async def processingTiming(msg: Message, state: FSMContext, bot: Bot):
    message = msg.text
    data = await state.get_data()
    duration = data.get("audio_duration", None)

    time_range = parse_cut_range(message, duration)

    if not time_range:
        dur_info = ""
        if duration:
            m, s = duration // 60, duration % 60
            dur_info = f"\n⏲️ Track duration: **{m:02d}:{s:02d}**."

        await msg.answer(
            f"⚠️ **Invalid time format or time exceeds track duration.**{dur_info}\n"
            "Please enter a valid range (e.g. `0:15 - 0:45`) or start time (e.g. `30`):",
            parse_mode="Markdown"
        )
        return

    start_time, end_time = time_range

    await state.set_state(botState.proccessing_cut)

    status_msg = await msg.answer("✂️ Cut the audio...", reply_markup=ReplyKeyboardRemove())


    input_path = data.get("cut_input_path")
    file_title = data.get("cut_file_title")
    is_voice = data.get("is_voice", False)

    output_path = f"temp/cut_out_{msg.from_user.id}.mp3"

    if not input_path or not os.path.exists(input_path):
        await msg.answer("❌ File not found or session expired. Try again: /soundcut")
        await state.clear()
        return 

    try:
        action = ChatAction.RECORD_VOICE
        async with ChatActionSender(bot=bot, chat_id=msg.chat.id, action=action):
            success: bool = await trim_audio(
                input_path,
                output_path,
                start_time,
                end_time
            )

        if not success:
            await msg.answer(
                "⚠️ **Error**: Failed while cut the audio. Try again.",
                parse_mode="Markdown"
            )
            return

        result_media = FSInputFile(output_path, filename=f"{file_title}.mp3")

        caption = (
            f"✂️ Period: {start_time} - {end_time}" 
            if end_time 
            else f"✂️ Period: from {start_time} till the track end"
        )

        if is_voice:
            await msg.answer_voice(voice=result_media, caption=caption)
        else:
            await msg.answer_audio(audio=result_media, caption=caption)

        await status_msg.delete()
        
    except Exception as e:
        await status_msg.edit_text("Error occured while cutting.")
        log.exception(f"Soundcut error: {e}")

    finally:
        result: bool = clean(input_path, output_path)
        if not result:
            log.error(f"❌ some of paths was not deleted because of unexpected error.")

        await state.clear()