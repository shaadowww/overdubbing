from aiogram.fsm.state import StatesGroup, State

class botState(StatesGroup):
    # sound attach
    waiting_video = State()
    waiting_audio = State()
    waiting_timings = State()
    attach_proccessing = State()

    # sound cut
    wait_audio_cut = State()
    timing_sound_cut = State()
    proccessing_cut = State()

    # sound extract
    waiting_extract_video = State()
    extracting_process = State()
    
    # convert to video note
    waiting_convert_video = State()
    converting_process = State()
    