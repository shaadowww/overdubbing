from aiogram.types import (
    ReplyKeyboardMarkup, 
    KeyboardButton,
    InlineKeyboardMarkup,
)

from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.filters.callback_data import CallbackData

from bot.presets import Sounds

class SoundMode(CallbackData, prefix="snd"):
    """Callback for choosing sound format"""
    mode: str # "replace", "moreOriginal", "moreMusic", "equal"


def cancel_operation() -> ReplyKeyboardMarkup:
    """Cancel keyboard"""
    
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="❌ Cancel")]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )

def skip_timing() -> InlineKeyboardMarkup:
    """Button for timing skip"""

    builder = InlineKeyboardBuilder()
    builder.button(text="⏩ Start from the beginning (00:00)", callback_data="skip_timing")
    return builder.as_markup()



def sound_format() -> InlineKeyboardMarkup:
    """Volume User Adjusting Keyboard"""

    builder = InlineKeyboardBuilder()

    for preset in Sounds:
        builder.button(
            text=preset.caption,
            callback_data=SoundMode(mode=preset.name)
        )

    # TODO: in future - make the button to custom adjust volume original sound and music

    builder.adjust(1)
    return builder.as_markup()
