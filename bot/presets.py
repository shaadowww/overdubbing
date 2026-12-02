from enum import Enum

class Sounds(Enum):
    """
    ## SOUND PRESETS 

    :param mix_original: False - completely replace the sound; True - mix the two tracks
    :type mix_original: bool

    :param video_volume: Original Video Sound Volume
    :type video_volume: float

    :param music_volume: Incoming Music Volume
    :type music_volume: float

    :param label: Inline Button Text
    :type label: str
    """

    Replace = (False, 0.0, 1.0, "🔇 Replace the original sound completely")
    moreOriginal = (True, 0.7, 0.3, "🗣 Original sound 70% : Music 30%")
    musicBackground = (True, 0.9, 0.1, "🗣 Original sound 90% : Music 10%")
    moreMusic = (True, 0.3, 0.7, "🗣 Original sound 30% : Music 70%")
    Equal = (True, 0.5, 0.5, "🔉 50:50")

    # TODO: in future - make the button to custom adjust volume original sound and music


    def __init__(
            self, 
            mix_original: bool, 
            video_volume: float, 
            music_volume: float, 
            caption: str
        ):
        self.mix_original = mix_original
        self.video_volume = video_volume
        self.music_volume = music_volume
        self.caption = caption
