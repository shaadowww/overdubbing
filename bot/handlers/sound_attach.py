from aiogram import Router, F, Bot
from aiogram.filters import CommandStart, Command, or_f
from aiogram.types import CallbackQuery, FSInputFile, Message, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext
from aiogram.exceptions import TelegramBadRequest
from aiogram.enums import ChatAction
from aiogram.utils.chat_action import ChatActionSender

from bot.bot_states import botState
from bot.keyboards import cancel_operation, sound_format, SoundMode, skip_timing
from bot.services import overdub, parse_cut_range, clean
from bot.presets import Sounds

import os 
import logging

router = Router()

log = logging.getLogger(__name__)

MAX_DOWNLOAD_SIZE = 20 * 1024 * 1024

@router.message(CommandStart())
async def start(msg: Message):

    await msg.answer(
        text=(
            "Available opportunities:\n" 
            "{pass}" # FIXME
        )
    )


@router.message(or_f(Command("cancel"), F.text == "❌ Cancel"))
async def cancel_op(msg: Message, state: FSMContext):
    """Cancel current operation and clearing the trash"""
    user_state = await state.get_state()

    if user_state is None:
        await msg.answer("There's nothing to cancel.")
        return
    
    data = await state.get_data()

    temp_files = [
        data.get(file) for file in data
        if file.endswith("_path")
    ]

    clean(*temp_files)
        
    await state.clear()

    await msg.answer(
        "❌ Operation cancelled.",
        reply_markup=ReplyKeyboardRemove()
    )

@router.message(Command("sound_attach"))
async def sound_attach(msg: Message, state: FSMContext):
    await msg.answer(
        "First, I’m waiting for the video to which you want to attach the sound, which in turn you will send a little later.",
        parse_mode="Markdown",
        reply_markup=cancel_operation()
    )

    await state.set_state(botState.waiting_video)


@router.message(botState.waiting_video, F.video | F.video_note)
async def process_video(msg: Message, state: FSMContext, bot: Bot):
    """Proccessing user video"""

    is_note = msg.video_note is not None
    media = msg.video_note if is_note else msg.video

    if media.file_size and media.file_size > MAX_DOWNLOAD_SIZE:
        size_mb = round(media.file_size / (1024 * 1024), 1)
        await msg.answer(
            f"⚠️ **Error**: The file size is too large - **{size_mb} MB**. Please try sending a video with a smaller file size.",
            parse_mode="Markdown"
        )
        return

    os.makedirs("temp", exist_ok=True)
    video_path = f"temp/video_{msg.from_user.id}.mp4"

    try:
        await bot.download(media, destination=video_path)
    except TelegramBadRequest as e:
        if "file is too big" in str(e).lower():
            await msg.answer(
                "⚠️ **Error**: Telegram declined downloading - the file size limit exceeded",
                parse_mode="Markdown"
            )
            return
        
        log.error(f"Downloading error occured: {str(e)}")
        await msg.answer("⚠️ **Error**: Video failed to download. Try again.")
        return

    await state.update_data(
        video_path=video_path,
        is_video_note=is_note,
        duration=media.duration
    )

    await state.set_state(botState.waiting_audio)

    await msg.answer(
        "📹 **The video successfully saved.**\nSend any your **track** / **sound** / **voice** to overlay on the video.\n‼️ Maximum: 20 mb",
        parse_mode="Markdown"
    )


@router.message(botState.waiting_audio, F.audio | F.voice)
async def preparing_audio(msg: Message, state: FSMContext, bot: Bot):
    audio = msg.audio or msg.voice
    
    if audio.file_size and audio.file_size > MAX_DOWNLOAD_SIZE:
        size_mb = round(audio.file_size / (1024 * 1024), 1)
        await msg.answer(
            f"⚠️ **Error**: The file size is too large - **{size_mb} MB**. Please try sending an audio with a smaller file size.",
            parse_mode="Markdown"
        )
        return

    await msg.answer(
        "✔️ Audio received!",
        reply_markup=ReplyKeyboardRemove()
    )

    try:
        user_id = msg.from_user.id
        audio_path = f"temp/audio_{user_id}.mp3"
        duration = getattr(audio, "duration", None)
        await bot.download(audio, destination=audio_path)
    except TelegramBadRequest as e:
        await msg.answer(
            f"⚠️ **Error**: Telegram API failed downloading this file. Please try again.",
            parse_mode="Markdown"
        )
        log.error(f"An unexpected error during downloading file: {str(e)}")
        await state.clear()
        return

    await state.update_data(
        audio_path=audio_path,
        audio_duration=duration,
    )

    await state.set_state(botState.waiting_timings)

    await msg.answer(
        "🔊 Downloading succeed.\n"
        "⏱ **Track Start Timing:**\n\n" \
        f"Media Duration: {audio.duration}\n"
        "Send the start time (e.g. `0:45`, `1:20` or just seconds `30`).\n" \
        "Or press the button to start from the beginning",
        reply_markup=skip_timing(),
        parse_mode="Markdown"
    )

@router.message(botState.waiting_timings, F.text)
async def timings(msg: Message, state: FSMContext):
    data = await state.get_data()
    duration = data.get("audio_duration")
    timing = parse_cut_range(msg.text, duration)

    if not timing:
        await msg.answer(
            "⚠️ **Invalid time format or time exceeds audio duration.**.\n" \
            "Please enter seconds (e.g. `45`) or timestamp (e.g. `1:15`):",
            parse_mode="Markdown",
        )
        return

    start_time, _ = timing

    await state.update_data(start_time=start_time)

    await msg.answer(
        f"✅ Start timing set to: **{start_time}**\n\nNow select the sound format:",
        parse_mode="Markdown",
        reply_markup=sound_format()
    )

@router.callback_query(SoundMode.filter())
async def proccessing_audio(
    callback: CallbackQuery, 
    callback_data: SoundMode,
    state: FSMContext, 
    bot: Bot
):
    """Proccessing user audio"""
    await callback.answer("Sound format successfully selected.")
    await state.set_state(botState.attach_proccessing)

    await callback.message.edit_text(
        "⏳ Attaching audio..."        
    )

    user_id = callback.from_user.id
    output_path = f"temp/result_{user_id}.mp4"

    data = await state.get_data()
    video_path = data.get("video_path")
    audio_path = data.get("audio_path")
    is_video_note = data.get("is_video_note", False)
    start_time = data.get("start_time", "00:00")

    preset = Sounds[callback_data.mode]

    if not video_path or not audio_path or not os.path.exists(video_path):
        await callback.message.answer(
            "⚠️ **Error**: The video or audio was not downloaded for an unknown reason. Please resend it.",
            parse_mode="Markdown"
        )
        await state.clear()
        return

    try:
        action = ChatAction.RECORD_VIDEO_NOTE if is_video_note else ChatAction.UPLOAD_VIDEO
        async with ChatActionSender(bot=bot, chat_id=callback.message.chat.id, action=action):
            success = await overdub(
                video_path,
                audio_path,
                output_path,
                start_time=start_time,
                mix_original=preset.mix_original,
                video_volume=preset.video_volume,
                music_volume=preset.music_volume,
            )

        if not success:
            await callback.message.answer(
                "⚠️ **Error**: Failed to merge video and audio. Try another track.",
                parse_mode="Markdown"
            )
            return

        result_media = FSInputFile(output_path)

        if is_video_note:
            await callback.message.answer_video_note(video_note=result_media)
        else:
            await callback.message.answer_video(video=result_media)

        await callback.message.delete()

    except TelegramBadRequest as e:
        await callback.message.answer(
            "⚠️ **Error**: Telegram API Error occured.",
            parse_mode="Markdown"
        )
        log.error(f"TelegramBadRequest: {str(e)}")
        return

    except Exception as e:
        await callback.message.answer(
            f"An unexpected error occured during attach proccessing: {str(e)}",
            parse_mode="Markdown"
        )
        log.exception(f"Unexpected error: {str(e)}")
        return

    finally:
        result: bool = clean(video_path, audio_path, output_path)
        if not result:
            log.error(f"❌ some of paths was not deleted because of unexpected error.")

        await state.clear()

@router.callback_query(botState.waiting_timings, F.data == "skip_timing")
async def process_skip_timing(callback: CallbackQuery, state: FSMContext):
    await callback.answer()

    await state.update_data(start_time="00:00")

    await callback.message.edit_text(
        "▶️ Track will play from **00:00**.\n\nNow select the sound format:",
        reply_markup=sound_format(),
        parse_mode="Markdown"
    )