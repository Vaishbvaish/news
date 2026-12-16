"""Build one edition: python build.py [morning|afternoon|evening]

Everything the website needs ends up in ./public. Earlier editions already there are kept
for KEEP_DAYS, unlisted once the day is over, and are used to avoid repeating stories.
"""
import json
import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import config
import media
import news

ROOT = Path(__file__).parent
PUBLIC = ROOT / "public"
EDITIONS = PUBLIC / "editions"


def edition_name(now):
    return "morning" if 4 <= now.hour < 11 else "afternoon" if 11 <= now.hour < 16 else "evening"


def write_script(chosen, edition, now):
    """A list of spoken segments. Each is one screen in the video."""
    names = {key: name for key, name, *_ in config.SECTIONS}
    intros = {key: intro for key, _, intro, _ in config.SECTIONS}
    voice_of = {key: config.VOICES[i % len(config.VOICES)] for i, (key, *_) in enumerate(config.SECTIONS)}
    day = f"{now:%A}, {now.day} {now:%B}"
    segments = [{
        "label": f"{edition.capitalize()} bulletin", "headline": day, "voice": config.VOICES[0], "story": None,
        "text": f"Good {edition}. It's {day}, and here are the {len(chosen)} stories that matter right now.",
    }]
    current = None
    for number, story in enumerate(chosen):
        title = news.speakable(story["title"]).rstrip(".")
        text = f"{title}{'' if title[-1] in '?!' else '.'} {news.speakable(story['summary'])}"
        if story["section"] != current:
            current = story["section"]
            opening = intros[current] if number or current == "ai" else f"First, {names[current]}."
            text = f"{opening} {text}"
        segments.append({"label": names[current], "headline": story["title"], "voice": voice_of[current],
                         "story": story, "text": text})
    segments.append({"label": config.APP_NAME, "headline": "That's the bulletin", "voice": config.VOICES[0],
                     "story": None, "text": "That's the bulletin. You're up to date."})
    return segments


def record(segments):
    """Speak every segment; note when each one and each sentence starts."""
    samples = media.silence(0.4)
    for number, segment in enumerate(segments, 1):
        print(f"  voice {number}/{len(segments)}")
        start = len(samples) / 2 / media.RATE
        speech, cues = media.say(segment["text"], segment["voice"])
        segment["start"] = round(start, 2)
        segment["cues"] = [[round(start + at, 2), text] for at, text in cues]
        samples += speech + media.silence(0.45)
    return samples, len(samples) / 2 / media.RATE


def skyline(segments, total):
    """One building per story: [first moment, last moment, height, roof], all but roof from 0 to 1."""
    city = []
    for number, (segment, following) in enumerate(zip(segments, segments[1:])):
        if segment["story"]:
            height = 0.45 + 0.55 * ((number * 0.618) % 1)
            city.append([round(segment["start"] / total, 4), round(following["start"] / total, 4),
                         round(height, 2), number * 7 % 5])
    return city


def film(segments, total, edition, city, day):
    frames = []
    for segment, following in zip(segments, segments[1:] + [None]):
        end = following["start"] if following else total
        starts = [segment["start"] if frames else 0] + [at for at, _ in segment["cues"][1:]]
        source = ""
        if segment["story"]:
            source = f"{segment['story']['paper']}, {news.clock(segment['story']['time'], day)}"
        for (_, caption), begin, finish in zip(segment["cues"], starts, starts[1:] + [end]):
            # The spoken headline is already on screen in large type.
            shown = "" if news.speakable(segment["headline"]).rstrip(".")[:40] in caption else caption
            frames.append((max(finish - begin, 0.1), media.draw_frame(
                edition, city, segment["label"], segment["headline"], shown, source, begin / total)))
    return frames


def for_web(story):
    return {"title": story["title"], "summary": story["summary"], "link": story["link"], "image": story["image"],
            "paper": story["paper"], "section": story["section"], "time": story["time"].isoformat()}


def load_editions():
    files = sorted(EDITIONS.glob("*/edition.json"), reverse=True)
    return [json.loads(f.read_text(encoding="utf-8")) for f in files]


def main():
    now = datetime.now(news.IST)
    edition = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in media.SKIES else edition_name(now)
    order = list(media.SKIES).index(edition) + 1
    day = now - timedelta(hours=4)  # just after midnight still counts as last night's edition
    edition_id = f"{day:%Y-%m-%d}-{order}-{edition}"
    shutil.copytree(ROOT / "web", PUBLIC, dirs_exist_ok=True)
    EDITIONS.mkdir(exist_ok=True)

    earlier = [e for e in load_editions() if e["id"] != edition_id]
    # A quiet edition today was probably not heard, so its stories are still news.
    heard = [e for e in earlier if e["edition"] in config.NOTIFY_AT or e["date"] != f"{day:%Y-%m-%d}"]
    told = [s["story"] for e in heard for s in e["segments"] if s["story"]]
    since = day.replace(hour=0, minute=0, second=0, microsecond=0)
    if edition == "morning":  # papers publish little overnight, so start after last night's bulletin
        since -= timedelta(hours=4)

    print("Collecting the news")
    stories = news.gather(now, since, told)
    chosen = news.pick(stories)
    print(f"  {len(stories)} candidates, {len(chosen)} chosen")
    if len(chosen) < 5:
        sys.exit("Too few stories were found. The feeds may be down; the previous edition stays live.")

    segments = write_script(chosen, edition, day)
    print("Recording")
    samples, total = record(segments)
    city = skyline(segments, total)
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        media.write_mp3(samples, temp / "bulletin.mp3", f"{edition.capitalize()} bulletin, {day.day} {day:%b %Y}")
        print("Making the video")
        media.write_video(film(segments, total, edition, city, day), temp / "bulletin.mp3",
                          temp / "bulletin.mp4", temp)
        folder = EDITIONS / edition_id
        folder.mkdir(exist_ok=True)
        for name in ("bulletin.mp3", "bulletin.mp4"):
            shutil.copy(temp / name, folder / name)

    data = {
        "id": edition_id, "edition": edition, "date": f"{day:%Y-%m-%d}", "built": now.isoformat(timespec="seconds"),
        "duration": round(total, 2), "skyline": city,
        "segments": [{"label": s["label"], "headline": s["headline"], "start": s["start"], "cues": s["cues"],
                      "story": for_web(s["story"]) if s["story"] else None} for s in segments],
        "more": [for_web(s) for s in news.more_headlines(stories, chosen)],
    }
    (folder / "edition.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    oldest = f"{now - timedelta(days=config.KEEP_DAYS - 1):%Y-%m-%d}"
    for old in EDITIONS.iterdir():
        if old.is_dir() and old.name < oldest:
            shutil.rmtree(old)
    index = [{k: e[k] for k in ("id", "edition", "date", "built", "duration")} for e in load_editions()]
    index = [e for e in index if e["date"] == index[0]["date"]]
    (PUBLIC / "editions.json").write_text(json.dumps({
        "editions": index, "sections": {key: name for key, name, *_ in config.SECTIONS}}), encoding="utf-8")
    print(f"Done: {edition_id}, {total / 60:.1f} minutes")


if __name__ == "__main__":
    main()
