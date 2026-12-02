from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.types import Message, FSInputFile, ReplyKeyboardRemove, VideoNote
from aiogram.fsm.context import FSMContext
from aiogram.exceptions import TelegramBadRequest
from aiogram.enums import ChatAction
from aiogram.utils.chat_action import ChatActionSender


from bot.keyboards import cancel_operation
from bot.bot_states import botState
from bot.services import extract_audio_from_video, clean

import logging
import os

log = logging.getLogger(__name__)

router = Router()

MAX_DOWNLOAD_SIZE = 20 * 1024 * 1024

@router.message(Command("sound_extract"))
async def extract_cmd(msg: Message, state: FSMContext):
    await msg.answer(
        "Waiting the video to extract the sound...",
        reply_markup=cancel_operation()
    )

    await state.set_state(botState.waiting_extract_video)

@router.message(botState.waiting_extract_video, F.video | F.video_note)
async def waiting_video(msg: Message, state: FSMContext, bot: Bot):
    is_note = msg.video_note is not None
    media = msg.video_note if is_note else msg.video

    if media.file_size and media.file_size > MAX_DOWNLOAD_SIZE:
        size_mb = round(media.file_size / (1024 * 1024), 1)
        await msg.answer(
            f"⚠️ **Error**: The file size is too large - **{size_mb} MB**. Please try sending an audio with a smaller file size.",
            parse_mode="Markdown"
        )
        return

    await state.set_state(botState.extracting_process)

    status_msg = await msg.answer("⏳ Extracting the audio track...")

    user_id = msg.from_user.id

    os.makedirs("temp", exist_ok=True)

    video_path = f"temp/extract_vid_{user_id}.mp4"
    audio_path = f"temp/extracted_{user_id}.mp3"

    try:
        await bot.download(media, destination=video_path)
        action = ChatAction.UPLOAD_VOICE
        async with ChatActionSender(bot=bot, chat_id=msg.chat.id, action=action):
            success = await extract_audio_from_video(
                video_path,
                audio_path
            )

        if not success:
            await msg.answer(
                "⚠️ **Error**: Failed to extract the audio from video.",
                parse_mode="Markdown"
            )
            return

        file_title = getattr(media, "title", "your_video")
        file_name = (
            "extracted_track"
            if isinstance(media, VideoNote)
            else f"{file_title}_audio"
        )


        result_audio = FSInputFile(
            audio_path, 
            filename=f"{file_name}.mp3"
        )

        await msg.answer_audio(audio=result_audio)

        await msg.answer(
            "🎧 The audio successfully extracted from the video!",
            reply_markup=ReplyKeyboardRemove()
        )

        await status_msg.delete()

    except TelegramBadRequest as e:
        if "file is too big" in str(e).lower():
            await status_msg.edit_text(
                "⚠️ **Error**: Telegram declined downloading - the file size limit exceeded",
                parse_mode="Markdown"
            )
            return
        
    except Exception as e:
        await status_msg.edit_text("An unexpected error occured while extracting sound from the video.")
        log.exception(f"Extract error: {e}")

    finally:
        result: bool = clean(video_path, audio_path)

        if not result:
            log.error(f"❌ some of paths was not deleted because of unexpected error.")

        await state.clear()