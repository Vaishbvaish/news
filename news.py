"""Fetch the papers' feeds, group duplicate coverage, and choose what matters."""
import html
import math
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import feedparser
import requests

import config

IST = timezone(timedelta(hours=5, minutes=30))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"}
SAME_STORY = 0.24  # cosine similarity above which two articles are the same story
ALREADY_TOLD = 0.4  # stricter, so real developments in a running story still get through
STOP = set(
    "a an the and or but of to in on at by for from with as is are was were be been has have had it its this that "
    "these those he she they his her their will would could may can after over amid into more than new says said say "
    "also not no who which while about up out india indian how what why key day year years percent per".split()
)
NUMBER = r"\d[\d,]*(?:\.\d+)?"


def clean(text):
    text = html.unescape(html.unescape(text or ""))
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub("[\u200b-\u200f\u2060\ufeff]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def whole_sentences(text):
    """Feeds sometimes cut a summary mid-sentence; keep only the finished part."""
    text = re.sub(r"\s*(?:Read more|Read full|Also read).*$", "", text, flags=re.I)
    if text and text[-1] not in ".!?\"'”’":
        cut = max(text.rfind(". "), text.rfind("? "), text.rfind("! "))
        return text[: cut + 1] if cut > 0 else ""
    return "" if text.endswith(("...", "…")) else text


def parse_time(entry):
    raw = entry.get("published", "")
    try:  # Times of India uses ISO dates, sometimes
        when = datetime.fromisoformat(raw)
    except ValueError:
        try:
            when = datetime.strptime(raw, "%a, %d %b %Y %H:%M:%S %z")
        except ValueError:
            return None
    return when if when.tzinfo else when.replace(tzinfo=IST)


def photo(entry, link):
    """The paper's own picture for the story, at phone size, served from the paper's website."""
    files = entry.get("enclosures") or entry.get("media_content") or [{}]
    address = files[0].get("href") or files[0].get("url") or ""
    number = re.search(r"msid-(\d+)", address) or re.search(r"/(\d+)\.cms", link)
    if not number:
        return ""
    host = "img.etimg.com" if "economictimes" in link else "static.toiimg.com"
    return f"https://{host}/thumb/msid-{number.group(1)},width-640,height-360,resizemode-75/photo.jpg"


def fetch_feed(feed):
    paper, section, url = feed
    try:
        response = requests.get(url, headers=UA, timeout=25)
        response.raise_for_status()
        entries = feedparser.parse(response.content).entries
    except requests.RequestException as error:
        print(f"  feed failed: {url} ({error})")
        return []
    stories = []
    for rank, entry in enumerate(entries):
        when = parse_time(entry)
        title = clean(entry.get("title"))
        if not when or not title or not entry.get("link"):
            continue
        stories.append({
            "title": title,
            "summary": whole_sentences(clean(entry.get("summary"))),
            "link": entry.link.split("?")[0],
            "image": photo(entry, entry.link),
            "paper": paper,
            "feed_section": section,
            "time": when,
            "rank": rank,
        })
    return stories


def words(text):
    return [w for w in re.findall(r"[a-z0-9$]+", text.lower()) if len(w) > 1 and w not in STOP]


def add_vectors(stories):
    bags = [Counter(words(s["title"]) * 2 + words(s["summary"])) for s in stories]
    seen_in = Counter(w for bag in bags for w in bag)
    total = len(stories)
    for story, bag in zip(stories, bags):
        vector = {w: (1 + math.log(n)) * math.log(1 + total / seen_in[w]) for w, n in bag.items()}
        norm = math.sqrt(sum(v * v for v in vector.values())) or 1
        story["vector"] = {w: v / norm for w, v in vector.items()}


def similarity(a, b):
    a, b = a["vector"], b["vector"]
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b.get(w, 0) for w, v in a.items())


def believable(story):
    """Papers reuse links, so an old summary can sit under a new headline. Require some overlap."""
    body = {w[:5] for w in words(story["summary"])}
    return len({w[:5] for w in words(story["title"])} & body) >= 2


ABROAD = (r"\bUS\b|America|\bEU\b|\bUK\b|Canada|China|Russia|Japan|Qatar|UAE|Australia|France|Germany|Israel|"
          r"Bangladesh|Pakistan|Sri Lanka|Nepal|Korea|Brazil|New Zealand|Oman|Saudi")


def partner(story):
    found = re.search(ABROAD, story["title"])
    return {"America": "US"}.get(found.group(), found.group()) if found else None


def choose_section(story):
    title, text = story["title"], f"{story['title']} {story['summary']}"
    if re.search(r"Sensex|Nifty|Wall Street|\bstocks?\b|\bmarkets? today\b|\bshares\b", title, re.I):
        return "markets"
    if re.search(r"\bAI\b|artificial intelligence|OpenAI|Anthropic|Nvidia|data scien", title):
        return "ai"
    deal = r"\bdeals?\b|\bpacts?\b|\bFTA\b|\bCEPA\b|tariff|bilateral|agreement|\bties\b"
    if re.search(r"\bIndia|\bModi\b|Jaishankar|Goyal", text) and re.search(ABROAD, text) and re.search(deal, title):
        return "deals"
    if story["feed_section"] and story["feed_section"] != "deals":  # that feed carries plenty besides deals
        return story["feed_section"]
    matches = {key: len(re.findall(rule, text, re.I)) for key, rule in config.BOOST.items() if key != "deals"}
    best = max(matches, key=matches.get)
    return best if matches[best] else None


def score(story, now):
    text = f"{story['title']} {story['summary']}"
    hits = len(set(m.lower() for m in re.findall(config.BOOST[story["section"]], text, re.I)))
    age = max(0, (now - story["time"]).total_seconds() / 3600)
    value = 1.3 * min(hits, 4)
    value += 1.6 * math.log2(1 + min(story["coverage"], 8))   # how widely it is being reported
    value += 1.5 if story["both_papers"] else 0
    value += 2.0 * math.exp(-age / 12)
    value += max(0, 1 - story["rank"] / 25)
    if re.search(config.DEMOTE, story["title"], re.I):
        value -= 2.5
    if story["title"][0] in "'\"‘“":  # headlines that open with a quote are usually political back-and-forth
        value -= 2
    if story["section"] == "ai" and not re.search(r"\bAI\b|artificial intel|data|chip|software|tech|cloud|cyber", text):
        value -= 2
    return value


def gather(now, since, told):
    """Stories published after `since`, leaving out those told in earlier bulletins."""
    with ThreadPoolExecutor(8) as pool:
        batches = list(pool.map(fetch_feed, config.FEEDS))
    by_link = {}
    for story in (s for batch in batches for s in batch):
        if not since <= story["time"] <= now + timedelta(hours=1) or re.search(config.BLOCK, story["title"], re.I):
            continue
        article = re.search(r"/(\d+)\.cms", story["link"])
        key = article.group(1) if article else story["link"]
        old = by_link.get(key)
        if old is None:
            by_link[key] = story
        else:  # the same article in two feeds: keep the fuller copy
            old["summary"] = max(old["summary"], story["summary"], key=len)
            old["feed_section"] = old["feed_section"] or story["feed_section"]
            old["rank"] = min(old["rank"], story["rank"])
    stories = list(by_link.values())
    add_vectors(stories + told)
    told_links = {t["link"] for t in told}
    stories = [s for s in stories if s["link"] not in told_links
               and all(similarity(s, t) < ALREADY_TOLD for t in told)]
    for story in stories:
        alike = [o for o in stories if o is not story and similarity(story, o) > 0.2]
        story["coverage"] = 1 + len(alike)
        story["both_papers"] = any(o["paper"] != story["paper"] for o in alike)
        story["section"] = choose_section(story)
    stories = [s for s in stories if s["section"] and (
        s["section"] != "world" or re.search(config.BOOST["world"], s["title"], re.I))]
    for story in stories:
        story["score"] = score(story, now)
    return sorted(stories, key=lambda s: -s["score"])


def fill_summary(story):
    """Some feed entries have only a headline. Use the description the paper publishes for link previews."""
    try:
        page = requests.get(story["link"], headers=UA, timeout=20).text
    except requests.RequestException:
        return
    for tag in re.findall(r"<meta[^>]+>", page):
        if re.search(r"(?:property|name)=[\"'](?:og:)?description[\"']", tag):
            content = re.search(r"content=(\"|')(.*?)\1", tag, re.S)
            text = whole_sentences(clean(content.group(2))) if content else ""
            text = re.sub(r"^[A-Z][\w ]{2,25}(?: News)?: ", "", text)
            if len(text) > len(story["summary"]):
                story["summary"] = text


def pick(stories):
    """Choose the bulletin: best stories per section, never two versions of one event."""
    chosen, spare = [], []

    def too_many(story):  # one big deal should not fill the whole section
        same = [c for c in chosen if c["section"] == "deals" and partner(c) == partner(story)]
        return story["section"] == "deals" and len(same) >= 2

    for key, _, _, quota in config.SECTIONS:
        pool = [s for s in stories if s["section"] == key and s["score"] >= config.MIN_SCORE]
        taken = 0
        for story in pool:
            if any(similarity(story, c) > SAME_STORY for c in chosen) or too_many(story):
                continue
            if taken >= quota:
                spare.append(story)
                continue
            if len(story["summary"].split()) < 18:
                fill_summary(story)
            if len(story["summary"].split()) < 18 or not believable(story):
                continue
            chosen.append(story)
            taken += 1

    def length():
        return sum(len(f"{s['title']} {s['summary']}".split()) for s in chosen)

    extra = Counter()
    for story in sorted(spare, key=lambda s: -s["score"]):
        if length() >= config.TARGET_WORDS - 120:
            break
        fresh = all(similarity(story, c) <= SAME_STORY for c in chosen) and not too_many(story)
        if len(story["summary"].split()) >= 25 and believable(story) and fresh and extra[story["section"]] < 2:
            chosen.append(story)
            extra[story["section"]] += 1
    order = [key for key, *_ in config.SECTIONS]
    return sorted(chosen, key=lambda s: (order.index(s["section"]), -s["score"]))


def more_headlines(stories, chosen, per_section=8):
    """Extra links for reading, after the bulletin."""
    result = []
    shown = list(chosen)
    for key, *_ in config.SECTIONS:
        taken = 0
        for story in stories:
            if taken == per_section:
                break
            if story["section"] == key and all(similarity(story, c) <= 0.45 for c in shown):
                result.append(story)
                shown.append(story)
                taken += 1
    return result


def clock(when, day):
    """'9:05 am', with the weekday added when it isn't from the bulletin's own day."""
    when = when.astimezone(IST)
    text = f"{when.hour % 12 or 12}:{when:%M} {'am' if when.hour < 12 else 'pm'}"
    return text if when.date() == day.date() else f"{when:%a} {text}"


def speakable(text):
    """Rewrite newspaper shorthand so the voice reads it naturally."""
    unit = r"(lakh crore|crore|cr|lakh|million|mn|billion|bn|trillion)"
    long = {"cr": "crore", "mn": "million", "bn": "billion"}

    def rupees(m):
        size = m.group(2)
        return " ".join(x for x in (m.group(1), long.get(size, size) if size else "", "rupees") if x)

    text = re.sub(rf"(?:\bRs\.?|₹|\bINR)\s?({NUMBER})(?:[\s-]?{unit}\b)?", rupees, text)
    text = re.sub(rf"({NUMBER})\s?(cr|mn|bn)\b", lambda m: f"{m.group(1)} {long[m.group(2)]}", text)
    for short, full in {
        r"\bSC\b": "Supreme Court", r"\bHC\b": "High Court", r"\bFM\b": "Finance Minister",
        r"\bEAM\b": "Foreign Minister", r"\bCJI\b": "Chief Justice", r"\bgovt\b": "government",
        r"\bCos\b|\bcos\b": "companies", r"\bvs\.?\s": "versus ", r"\bQ([1-4])\b": r"quarter \1",
        r"\bYoY\b": "year on year", r"\bbps\b": "basis points",
    }.items():
        text = re.sub(short, full, text)
    return text


if __name__ == "__main__":  # python news.py: check that every feed is being read
    current = datetime.now(IST)
    print(f"Checked at {current:%d %b, %H:%M} India time")
    for feed in config.FEEDS:
        found = fetch_feed(feed)
        newest = f"newest {max(s['time'] for s in found).astimezone(IST):%d %b %H:%M}" if found else "NOTHING FOUND"
        print(f"{feed[0]:15} {feed[1] or 'top':9} {len(found):3} stories, {newest}")
