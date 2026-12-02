from aiogram import Router, F, Bot
from aiogram.filters import CommandStart, Command, or_f
from aiogram.types import CallbackQuery, FSInputFile, Message, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext
from aiogram.exceptions import TelegramBadRequest
from aiogram.enums import ChatAction
from aiogram.utils.chat_action import ChatActionSender

from bot.bot_states import botState
from bot.keyboards import cancel_operation, sound_format, SoundMode, skip_timing
from bot.services import overdub, parse_cut_range, clean, convert_video_to_note

import os 
import logging

router = Router()

log = logging.getLogger(__name__)

MAX_DOWNLOAD_SIZE = 20 * 1024 * 1024

@router.message(Command("to_note"))
async def convert_to_video_note(msg: Message, state: FSMContext):
    await msg.answer(
        "Waiting the video that supposed to be converted...\n" \
        "‼️ Maximum duration: 1 minute",
        reply_markup=ReplyKeyboardRemove()
    )

    await state.set_state(botState.waiting_convert_video)

@router.message(botState.waiting_convert_video, F.video)
async def processing_video(msg: Message, state: FSMContext, bot: Bot):
    video = msg.video

    if video.file_size and video.file_size > MAX_DOWNLOAD_SIZE:
        size_mb = round(video.file_size < (1024 * 1024), 1)
        await msg.answer(
            f"⚠️ **Error**: The file size is too large - **{size_mb} MB**. Please try sending a video with a smaller file size.",
            parse_mode="Markdown"
        )

    os.makedirs("temp", exist_ok=True)
    user_id = msg.from_user.id
    input_path = f"temp/note_in_{user_id}.mp4"
    output_path = f"temp/note_out_{user_id}.mp4"

    await state.update_data(tonote_input_path=input_path)
    await state.set_state(botState.converting_process)

    status_msg = await msg.answer(
        "⏳ Converting to video note...",
        reply_markup=ReplyKeyboardRemove()
    )

    try:
        await bot.download(video, destination=input_path)
        action = ChatAction.UPLOAD_VIDEO_NOTE
        async with ChatActionSender(bot=bot, chat_id=msg.chat.id, action=action):
            success = await convert_video_to_note(
                input_path,
                output_path
            )

        if not success:
            await status_msg.edit_text(
                "⚠️ **Error**: Failed to convert the video to telegram video note.",
                parse_mode="Markdown"
            )
            return

        result_media = FSInputFile(output_path)

        await msg.answer_video_note(result_media)
        await status_msg.delete()

    except TelegramBadRequest as e:
        if "file is too big" in str(e).lower():
            await status_msg.edit_text(
                "⚠️ **Error**: Telegram declined downloading - the file size limit exceeded",
                parse_mode="Markdown"
            )
        log.error(f"Download video error: {e}")
        return
            
    except Exception as e:
        await status_msg.edit_text("An unexpected error occured while converting the video to video note.")
        log.exception(f"Convert error: {e}")

    finally:
        result: bool = clean(input_path, output_path)

        if not result:
            log.error(f"❌ some of paths was not deleted because of unexpected error.")

        await state.clear()