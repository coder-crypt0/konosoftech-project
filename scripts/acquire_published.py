"""Cache the published transcript for comparison; it has no video time alignment."""
import json
from pathlib import Path
from urllib.request import Request, urlopen
from acquire_demo import TextParser

url = "https://www.rice.edu/jfk-speech"
try:
    with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "text/html"}), timeout=20) as response:
        parser = TextParser()
        parser.feed(response.read().decode("utf-8"))
except Exception as error:
    cached = Path(__file__).resolve().parent.parent / "data" / "kennedy_published.json"
    if cached.exists():
        print(f"Published source unavailable ({type(error).__name__}); retained bundled excerpt.")
        raise SystemExit(0)
    raise
text = "".join(parser.parts)
start, end = text.index("President Pitzer,"), text.index("Thank you.") + len("Thank you.")
paragraphs = [" ".join(p.split()) for p in text[start:end].split("\n") if p.strip()]
source = {"title": "We choose to go to the Moon · published transcript", "url": url,
          "video_id": "QXqlziZV63k", "origin": "published_transcript", "language": "en",
          "speech_date": "1962-09-12", "auto_generated": False,
          "segments": [{"text": p, "start": None, "end": None} for p in paragraphs]}
path = Path(__file__).resolve().parent.parent / "data" / "kennedy_published.json"
path.write_text(json.dumps(source, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Published transcript: {len(paragraphs)} paragraphs.")
