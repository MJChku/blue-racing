"""Local RGB output and verification helpers."""
from pathlib import Path

import time
import imageio_ffmpeg as ffmpeg
import numpy as np
from PIL import Image


def save_frames(frames, directory, fps):
    """Stream RGB frames to H.264 and save the first frame losslessly."""
    begin = time.perf_counter()
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    frames = iter(frames)
    first = np.asarray(next(frames), dtype=np.uint8)
    height, width, channels = first.shape
    if channels != 3 or width % 2 or height % 2:
        raise ValueError("RGB frames must have even dimensions")
    Image.fromarray(first).save(directory / "image.png")
    video = directory / "video.mp4"
    writer = ffmpeg.write_frames(str(video), (width, height), fps=fps,
                                  codec="libx264", macro_block_size=1,
                                  output_params=["-preset", "veryfast", "-crf", "18", "-movflags", "+faststart"],
                                  quality=None)
    writer.send(None)
    try:
        writer.send(first.tobytes())
        count = 1
        for frame in frames:
            frame = np.asarray(frame, dtype=np.uint8)
            if frame.shape != first.shape:
                raise ValueError("Frame dimensions changed")
            writer.send(frame.tobytes())
            count += 1
    finally:
        writer.close()

    elapsed = time.perf_counter() - begin
    reader = ffmpeg.read_frames(str(video))
    metadata = next(reader)
    start = next(reader)
    decoded = 1
    changed = 0
    for data in reader:
        decoded += 1
        changed += data != start
    if decoded != count or metadata["size"] != (width, height) or (count > 1 and not changed):
        raise RuntimeError("Failed video verification")
    return dict(width=width, height=height, frames=count, fps=metadata["fps"],
                render_and_encode_seconds=round(elapsed, 3), changed_from_first=changed)
