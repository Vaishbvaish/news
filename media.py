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
                            input=data if data is not None else b"", capture_output=True, timeout=900)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace")[-1500:])
    return result.stdout


# ---------- speech ----------

async def _edge(text, voice):
    audio, cues = b"", []
    talk = edge_tts.Communicate(text, voice, rate=config.VOICE_RATE, boundary="SentenceBoundary")
    async with asyncio.timeout(90):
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


SCENE = (400, 190)  # the same drawing units as the scene in web/app.js
BIRDS = [(92, 52, 8), (112, 42, 6), (300, 64, 7)]
KITES = [(84, 62, "#E5482F"), (322, 48, "#10324A")]
STARS = [(38, 40, 1.4), (70, 88, 1), (104, 24, 1.2), (150, 56, .9), (186, 16, 1.4), (232, 70, 1), (262, 30, 1.3),
         (300, 82, 1), (330, 22, 1.1), (366, 60, 1.4)]


def sun_at(progress):
    return 20 + 360 * progress, 165 - 135 * math.sin(math.pi * progress)


def draw_scene(edition, city, progress):
    """The sun crosses a city in which every story is a building; heard stories have lit windows."""
    sky, zoom = SKIES[edition], 2 * W / SCENE[0]  # drawn at double size, then halved for smooth edges
    image = Image.new("RGB", (2 * W, round(SCENE[1] * zoom)), sky["sky"])
    draw = ImageDraw.Draw(image)

    def at(*numbers):
        return [n * zoom for n in numbers]

    if edition == "evening":
        for x, y, r in STARS:
            draw.ellipse(at(x - r, y - r, x + r, y + r), fill=sky["ink"])
    elif edition == "morning":
        for x, y, r in BIRDS:
            for side in (x - r, x + r):
                draw.arc(at(side - r, y - r / 2, side + r, y + r), 200, 340, fill=sky["ink"], width=round(1.3 * zoom))
    else:
        for x, y, colour in KITES:
            draw.line(at(x, y + 11, x + 5, y + 22, x - 1, y + 32, x + 4, y + 42), fill=sky["ink"], width=round(.8 * zoom))
            draw.polygon(at(x, y - 12, x + 10, y, x, y + 12, x - 10, y), fill=colour)
    x, y = sun_at(progress)
    draw.ellipse(at(x - 17, y - 17, x + 17, y + 17), fill=sky["sun"])

    for start, end, height, roof in city:
        left, right = 20 + 360 * start + 1, 20 + 360 * end - 1
        top, middle, width = 190 - 88 * height, (left + right) / 2, right - left
        now = start <= progress < end
        wall = sky["ink"] if now else sky["line"]
        draw.rectangle(at(left, top, right, 190), fill=wall)
        if roof == 1:
            draw.pieslice(at(left, top - width / 2, right, top + width / 2), 180, 360, fill=wall)
        elif roof == 2:
            for step in (1, 2, 3):
                inset = width * step / 8
                draw.rectangle(at(left + inset, top - 4 * step, right - inset, top), fill=wall)
        elif roof == 3:
            draw.line(at(middle, top - 16, middle, top), fill=wall, width=round(1.5 * zoom))
        elif roof == 4:
            draw.polygon(at(left, top, right, top - 9, right, top), fill=wall)
        pane = sky["sun"] if progress >= start else sky["sky"]
        columns = max(1, int((width - 3) // 6))
        edge = middle - (columns * 6 - 3) / 2
        for row in range(int((190 - top - 8) // 9)):
            for column in range(columns):
                px, py = edge + column * 6, top + 6 + row * 9
                draw.rectangle(at(px, py, px + 3, py + 4), fill=pane)
    return image.resize((W, image.height // 2), Image.LANCZOS)


def draw_frame(edition, city, label, headline, caption, source, progress):
    sky = SKIES[edition]
    image = Image.new("RGB", (W, H), sky["sky"])
    draw = ImageDraw.Draw(image)
    scene = draw_scene(edition, city, progress)
    image.paste(scene, (0, 0))
    draw.rectangle((0, scene.height, W, scene.height + 5), fill=sky["ink"])

    draw.text((56, 478), label, font=font(32, 600), fill=sky["ink"], anchor="ls")
    face, lines, size = fit(headline, (72, 64, 56, 48, 42), 750, 88, W - 112, 4)
    y = 506 + size * 0.72
    for line in lines:
        draw.text((56, round(y)), line, font=face, fill=sky["ink"], anchor="ls")
        y += size * 1.08
    if caption:
        face, lines, size = fit(caption, (40, 36, 32, 28, 25), 450, 100, W - 112, 5)
        y = H - 96 - (len(lines) - 1) * size * 1.28
        for line in lines:
            draw.text((56, round(y)), line, font=face, fill=sky["ink"], anchor="ls")
            y += size * 1.28
    if source:
        draw.text((56, H - 38), source, font=font(26, 600), fill=sky["ink"], anchor="ls")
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
