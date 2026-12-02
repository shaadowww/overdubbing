import asyncio
import logging
import os

log = logging.getLogger(__name__)

async def overdub(
        video_path: str,
        audio_path: str,
        output_path: str,
        start_time: str = "00:00",
        mix_original: bool = False,
        video_volume: float = 0.5,
        music_volume: float = 0.5,
) -> bool:
    """
    Adds a track to the video.

    :param mix_original: False - completely replace the sound; True - mix the two tracks
    :param video_volume: Original Video Sound Volume
    :param music_volume: Incoming Music Volume

    :return: Attaching result
    :rtype: bool
    """
    if not mix_original:
        cmd = [
            "ffmpeg", "-y",
            "-i", video_path,
            "-ss", start_time,
            "-i", audio_path,
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac",
            "-shortest",
            output_path
        ]
    else:
        filter_complex = (
            f"[0:a]volume={video_volume}[a0];"
            f"[1:a]volume={music_volume}[a1];"
            f"[a0][a1]amix=inputs=2:duration=first:dropout_transition=0[aout]"
        )
        cmd = [
            "ffmpeg", "-y",
            "-i", video_path,
            "-ss", start_time,
            "-i", audio_path,
            "-filter_complex", filter_complex,
            "-map", "0:v:0",
            "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac",
            output_path
        ]

    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )

    _, stderr = await process.communicate()

    if process.returncode != 0:
        log.error(f"FFmpeg failed with code {process.returncode}:\n{stderr.decode()}")
        return False

    return True

async def trim_audio(
    input_path: str,
    output_path: str,
    start_time: str,
    end_time: str | None = None
) -> bool:
    """
    Cut the audio. If the end_time did not specified, the file is split until the end of the file.
    """
    cmd = [
        "ffmpeg", "-y",
        "-i", input_path,
        "-ss", start_time,
    ]

    if end_time:
        cmd.extend(["-to", end_time])

    cmd.extend([
        "-c:a", "libmp3lame",
        "-q:a", "2",
        output_path
    ])

    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )

    _, stderr = await process.communicate()

    if process.returncode != 0:
        log.error(f"FFmpeg trim error:\n{stderr.decode()}")
        return False
    return True

async def extract_audio_from_video(
        video_path: str,
        output_path: str,
) -> bool:
    """
    Extract audio disc from video and save as MP3.
    """
    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-vn",
        "-c:a", "libmp3lame",
        "-b:a", "192k",
        output_path
    ]

    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )

    _, stderr = await process.communicate()

    if process.returncode != 0:
        log.error(f"FFmpeg extract error:\n{stderr.decode()}")
        return False
    
    return True

async def convert_video_to_note(
        input_path: str,
        output_path: str,

) -> bool:
    """
    Converts default video to telegram video note
    1:1
    512x512 resolution  
    60 seconds maximum 
    """

    cmd = [
        "ffmpeg", "-y",
        "-i", input_path,
        "-vf", "crop='min(iw\,ih)':'min(iw\,ih)',scale=512:512",
        "-c:v", "libx264",
        "-preset", "fast",
        "-c:a", "aac",
        "-t", "60",
        output_path
    ]

    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )

    _, stderr = await process.communicate()

    if process.returncode != 0:
        log.error(f"FFmpeg convert to video_note error:\n{stderr.decode()}")
        return False

    return True


def parse_time_to_seconds(val: str) -> int | None:
    """
    Convert received timestamp by user to valid ffmpeg time format
    """
    
    val = val.strip()
    if val.isdigit():
        return int(val)
    parts = val.split(":")
    if len(parts) == 2 and all(p.isdigit() for p in parts):
        return int(parts[0]) * 60 + int(parts[1])
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    return None


def parse_cut_range(
        timestamp: str,
        max_duration: int | None = None,
    ) -> tuple[str, str | None] | None:
    """
    Parses the cutting times:
    - If range is passed ('0:15 - 0:45', '10 50') -> ('00:15', '00:45')
    - If only start is transferred ('0:30', '45') -> ('00:30', None)
    - If format is not recognized -> None
    """
    
    cleaned = timestamp.replace("-", " ").replace(",", " ").replace("/", " ")
    parts = [p.strip() for p in cleaned.split() if p.strip()]

    if len(parts) == 1:
        start_sec = parse_time_to_seconds(parts[0])
        if start_sec is None:
            return None

        if max_duration is not None and start_sec >= max_duration:
            return None
        
        start_str = f"{start_sec // 60:02d}:{start_sec % 60:02d}"
        return start_str, None

    if len(parts) == 2:
        start_sec = parse_time_to_seconds(parts[0])
        end_sec = parse_time_to_seconds(parts[1])

        if start_sec is None or end_sec is None or end_sec <= start_sec:
            return None

        if max_duration is not None and (start_sec >= max_duration or end_sec > max_duration):
            return None

        start_str = f"{start_sec // 60:02d}:{start_sec % 60:02d}"
        end_str = f"{end_sec // 60:02d}:{end_sec % 60:02d}"
        return start_str, end_str

    return None

def clean(*paths: str) -> bool:
    """
    Cleans temp directory

    :returns: Clean result
    :rtype: bool
    """

    for path in paths:

        try:

            if path and os.path.exists(path):
                os.remove(path)

        except OSError as e:
            log.error(f"{path} was not deleted because of {str(e)}")
            return False
        
        except Exception as e:
            log.exception(f"{path} was not deleted because of unexpected error. {str(e)}")
            return False

    return True