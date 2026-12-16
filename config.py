"""Everything you are likely to want to change lives in this file."""

APP_NAME = "News"

# About 115 words of news = 1 minute, once pauses and numbers are counted.
# 950 is roughly 7-8 minutes.
TARGET_WORDS = 950

# Voices: any name from `edge-tts --list-voices`. Two anchors alternate by section.
VOICES = ["en-IN-NeerjaExpressiveNeural", "en-IN-PrabhatNeural"]
VOICE_RATE = "+8%"

# When your phone is notified, in India time. Builds start about 50 minutes earlier; if you
# change these by much, change the build times in .github/workflows/bulletin.yml too.
# An edition that isn't listed is made quietly, and the next one may repeat its stories.
NOTIFY_AT = {"afternoon": "13:00", "evening": "21:00"}

# The app lists only the latest day. Yesterday is kept so its stories are not repeated.
KEEP_DAYS = 2

ET = "https://economictimes.indiatimes.com"
TOI = "https://timesofindia.indiatimes.com"

# (paper, default section, url). A default of None means "decide from the words".
FEEDS = [
    ("Economic Times", "ai", f"{ET}/tech/artificial-intelligence/rssfeeds/110870909.cms"),
    ("Economic Times", "ai", f"{ET}/ai/rssfeeds/119215726.cms"),
    ("Economic Times", "ai", f"{ET}/tech/rssfeeds/13357270.cms"),
    ("Economic Times", "deals", f"{ET}/news/economy/foreign-trade/rssfeeds/1200949414.cms"),
    ("Economic Times", "markets", f"{ET}/markets/rssfeeds/1977021501.cms"),
    ("Economic Times", "markets", f"{ET}/news/economy/rssfeeds/1373380680.cms"),
    ("Economic Times", "politics", f"{ET}/news/politics-and-nation/rssfeeds/1052732854.cms"),
    ("Economic Times", "politics", f"{ET}/news/defence/rssfeeds/46687796.cms"),
    ("Economic Times", None, f"{ET}/rssfeedstopstories.cms"),
    ("Times of India", None, f"{TOI}/rssfeedstopstories.cms"),
    ("Times of India", "politics", f"{TOI}/rssfeeds/-2128936835.cms"),
    ("Times of India", "markets", f"{TOI}/rssfeeds/1898055.cms"),
    ("Times of India", "world", f"{TOI}/rssfeeds/296589292.cms"),
]

# key, on-screen name, spoken introduction, stories per bulletin
SECTIONS = [
    ("ai", "AI and tech", "We begin with artificial intelligence and technology.", 4),
    ("deals", "India and its partners", "Next, India's deals with the world.", 3),
    ("markets", "Markets and economy", "Now to markets and the economy.", 3),
    ("politics", "Politics and nation", "In politics and national news.", 3),
    ("world", "World", "And from around the world.", 2),
]

# Words that make a story matter more to you, per section. Matching is case-insensitive.
BOOST = {
    "ai": r"\bAI\b|artificial intelligence|data scien|machine learning|LLM|OpenAI|Anthropic|Claude|Gemini|"
          r"Nvidia|chip|semiconductor|data cent(?:re|er)|startup|hiring|placement|campus|engineer|layoff|"
          r"Google|Microsoft|Meta\b|Infosys|TCS|Wipro",
    "deals": r"trade deal|trade pact|trade agreement|\bFTA\b|\bCEPA\b|tariff|bilateral|investment pact|"
             r"export|MoU|\bUS\b|\bEU\b|China|Russia|Japan|\bUK\b|Canada",
    "markets": r"Sensex|Nifty|\bRBI\b|Sebi|rupee|inflation|\bGDP\b|repo|Budget|\bFed\b|\bGST\b|unemployment|"
               r"jobless|labour force|crude|oil price|Wall Street|US stocks|\bFII|FPI|bond yield",
    "politics": r"Supreme Court|Parliament|Lok Sabha|Rajya Sabha|Modi|cabinet|election|poll|\bBill\b|"
                r"Election Commission|Congress|\bBJP\b|defence|missile|\bISRO\b|\bDRDO\b|policy|minister",
    "world": r"Trump|Putin|Ukraine|Russia|China|Israel|Gaza|Iran|\bUN\b|\bNATO\b|\bEU\b|\bG20\b|war\b|"
             r"ceasefire|sanction|election|summit|president|prime minister|nuclear|White House",
}

# Never used: live blogs, video clips, stock tips, quizzes, sport, celebrity filler.
BLOCK = (
    r"\bLIVE\b|live updates|\bWATCH\b|watch video|- watch|; watch|horoscope|panchang|\bphotos?\b|pictor?ial|pictoral|"
    r"multibagger|stock picks|stocks? to (?:buy|watch|track|bet)|stocks? that|stocks,? see|do you own|see full list|"
    r"key holdings|should you buy|in your portfolio|price target|share price|your portfolio|top picks|"
    r"gold price outlook|quote of the day|optical illusion|lottery|social security|"
    r"cricket|\bIPL\b|football|hockey|world cup|bollywood|box office|actor|actress|celebrity|Netflix|"
    r"court (?:upholds|backs|awards|restores|rejects|rules)[^.]*(?:\bman\b|woman|farm|pension|will\b)|"
    r"\bRSI\b|\bDMAs?\b|breakout|\baffairs? with|iron rod|techie|murder|stabbed|\brape|divorce|widow|"
    r"\bITAT\b|angry bird|love story|viral|netizens|"
    r"news wrap|selfie|Stock Market Highlights|outside \w+ Kapoor|newsletter|web stories|who is |morning brief"
)
# Stories scoring below this are left out, even if a section ends up short.
MIN_SCORE = 4.5

# Allowed, but ranked lower: explainers, opinion, questions.
DEMOTE = r"\?|explained|explainer|key (?:points|things|facts|milestones)|FAQ|\bguide\b|opinion|here's|here are|how \w+ |^\d+ "
