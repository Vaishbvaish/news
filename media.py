"""Turn a script into speech, and speech into a captioned video."""
import asyncio
import io
import math
import re
import subprocess
import time
from pathlib import Path

import edge_tts
import imageio_ffmpeg
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont

import config

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
RATE = 24000
FONT = Path(__file__).parent / "web" / "fonts" / "AnekLatin.ttf"
W, H = 864, 1080

# The same three skies are defined in web/style.css.
SKIES = {
    "morning": {"sky": "#BFE0EA", "ink": "#10324A", "sun": "#F2603C", "line": "#8DBFCE"},
    "afternoon": {"sky": "#FFC533", "ink": "#3A1F04", "sun": "#FFFFFF", "line": "#DE9E0B"},
    "evening": {"sky": "#2B1E4F", "ink": "#F6E9F0", "sun": "#FF8A5C", "line": "#5B4A8A"},
}


def run_ffmpeg(args, data=None):
    result = subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *args],
                            input=data, capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace")[-1500:])
    return result.stdout


# ---------- speech ----------

async def _edge(text, voice):
    audio, cues = b"", []
    talk = edge_tts.Communicate(text, voice, rate=config.VOICE_RATE, boundary="SentenceBoundary")
    async for chunk in talk.stream():
        if chunk["type"] == "audio":
            audio += chunk["data"]
        elif chunk["type"] == "SentenceBoundary":
            cues.append([chunk["offset"] / 1e7, chunk["text"]])
    if not audio or not cues:
        raise RuntimeError("the voice service returned nothing")
    return audio, cues


def say(text, voice):
    """Return (raw 24 kHz mono samples, [[start second, sentence], ...])."""
    for attempt in range(3):
        try:
            audio, cues = asyncio.run(_edge(text, voice))
            return decode(audio), cues
        except Exception as error:  # network or service trouble: wait, then use the backup voice
            print(f"  voice attempt {attempt + 1} failed: {error}")
            time.sleep(3 * (attempt + 1))
    buffer = io.BytesIO()
    gTTS(text, lang="en", tld="co.in").write_to_fp(buffer)
    samples = decode(buffer.getvalue())
    seconds = len(samples) / 2 / RATE
    sentences = re.split(r"(?<=[.!?])\s+", text)
    cues, at = [], 0
    for sentence in sentences:  # no timings from this voice, so share time out by length
        cues.append([seconds * at / len(text), sentence])
        at += len(sentence) + 1
    return samples, cues


def decode(audio):
    return run_ffmpeg(["-i", "pipe:0", "-f", "s16le", "-ac", "1", "-ar", str(RATE), "pipe:1"], audio)


def silence(seconds):
    return b"\0\0" * int(RATE * seconds)


def write_mp3(samples, path, title):
    run_ffmpeg(["-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "pipe:0",
                "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", str(RATE),
                "-c:a", "libmp3lame", "-b:a", "64k", "-metadata", f"title={title}",
                "-metadata", f"artist={config.APP_NAME}", str(path)], samples)


# ---------- video ----------

def font(size, weight, width=100):
    face = ImageFont.truetype(str(FONT), size)
    face.set_variation_by_axes([weight, width])
    return face


def wrap(text, face, limit):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and face.getlength(trial) > limit:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


def fit(text, sizes, weight, width, limit, max_lines):
    for size in sizes:
        face = font(size, weight, width)
        lines = wrap(text, face, limit)
        if len(lines) <= max_lines:
            break
    return face, lines, size


def arc_point(progress):
    """The sun's path: left horizon to right horizon, peaking in the middle."""
    angle = math.pi * (1 - progress)
    return W / 2 + 372 * math.cos(angle), 282 - 190 * math.sin(angle)


def draw_frame(sky, label, headline, caption, source, progress):
    image = Image.new("RGB", (W, H), sky["sky"])
    draw = ImageDraw.Draw(image)
    path = [arc_point(i / 120) for i in range(121)]
    draw.line(path, fill=sky["line"], width=5, joint="curve")
    done = [p for i, p in enumerate(path) if i / 120 <= progress] + [arc_point(progress)]
    if len(done) > 1:
        draw.line(done, fill=sky["ink"], width=5, joint="curve")
    x, y = arc_point(progress)
    # Draw the sun at 4x and shrink it, for a smooth edge.
    sun = Image.new("L", (256, 256), 0)
    ImageDraw.Draw(sun).ellipse((4, 4, 251, 251), fill=255)
    sun = sun.resize((64, 64), Image.LANCZOS)
    image.paste(sky["sun"], (int(x - 32), int(y - 32)), sun)

    draw.text((W / 2, 262), label, font=font(34, 600), fill=sky["ink"], anchor="ms")
    face, lines, size = fit(headline, (78, 70, 62, 54, 47), 750, 88, W - 112, 5)
    y = 350 + size * 0.72
    for line in lines:
        draw.text((56, round(y)), line, font=face, fill=sky["ink"], anchor="ls")
        y += size * 1.08
    if caption:
        face, lines, size = fit(caption, (42, 38, 34, 30, 27), 450, 100, W - 112, 6)
        y = H - 100 - (len(lines) - 1) * size * 1.28
        for line in lines:
            draw.text((56, round(y)), line, font=face, fill=sky["ink"], anchor="ls")
            y += size * 1.28
    if source:
        draw.text((56, H - 40), source, font=font(26, 600), fill=sky["ink"], anchor="ls")
    return image


def write_video(frames, mp3, path, workdir):
    """frames: [(seconds on screen, PIL image)]"""
    listing = []
    for number, (seconds, image) in enumerate(frames):
        image.save(workdir / f"{number:04}.png")
        listing += [f"file '{number:04}.png'", f"duration {seconds:.3f}"]
    listing.append(f"file '{len(frames) - 1:04}.png'")
    (workdir / "frames.txt").write_text("\n".join(listing))
    run_ffmpeg(["-f", "concat", "-i", str(workdir / "frames.txt"), "-i", str(mp3),
                "-vf", "fps=10,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-c:v", "libx264", "-preset", "veryfast",
                "-tune", "stillimage", "-crf", "24", "-g", "50", "-c:a", "aac", "-b:a", "64k",
                "-shortest", "-movflags", "+faststart", str(path)])
