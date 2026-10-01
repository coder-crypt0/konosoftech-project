"""Fetch a real caption track; fall back to the published speech transcript."""
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.transcripts import fetch_youtube


class TextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = False

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.skip = True
        if tag in {"p", "br", "div", "h1", "h2"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.skip = False

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def main():
    url = "https://www.rice.edu/jfk-speech"
    try:
        source = fetch_youtube("QXqlziZV63k")
        source["title"] = "We choose to go to the Moon · John F. Kennedy"
        source["reference_url"] = url
    except Exception as error:
        print(f"Caption acquisition unavailable ({type(error).__name__}); using published transcript.")
        request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "text/html"})
        with urlopen(request, timeout=20) as response:
            parser = TextParser()
            parser.feed(response.read().decode("utf-8"))
        text = "".join(parser.parts)
        start, end = text.index("President Pitzer,"), text.index("Thank you.") + len("Thank you.")
        paragraphs = [" ".join(p.split()) for p in text[start:end].split("\n") if p.strip()]
        source = {"title": "We choose to go to the Moon · John F. Kennedy", "url": url,
                  "reference_url": url, "video_id": "QXqlziZV63k", "video_url": "https://www.youtube.com/watch?v=QXqlziZV63k",
                  "origin": "published_transcript", "language": "en", "auto_generated": False,
                  "segments": [{"text": p, "start": None, "end": None} for p in paragraphs]}
    source["speech_date"] = "1962-09-12"
    path = Path(__file__).resolve().parent.parent / "data" / "kennedy_speech.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(source, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {len(source['segments'])} segments; origin={source['origin']}.")


if __name__ == "__main__":
    main()
