from aiogram import Router
from .sound_attach import router as sound_attach_router
from .sound_cut import router as sound_cut_router
from .sound_extract import router as sound_extract_router
from .convert_note import router as convert_video_router


router = Router()

router.include_router(sound_attach_router)
router.include_router(sound_cut_router)
router.include_router(sound_extract_router)
router.include_router(convert_video_router)