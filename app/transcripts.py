"""Caption acquisition and transcript parsing. No synthetic time alignment."""
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests
from youtube_transcript_api import YouTubeTranscriptApi

DATA = Path(__file__).resolve().parent.parent / "data"


def video_id(value: str) -> str:
    value = value.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", value):
        return value
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Enter a YouTube URL or an 11-character video ID.")
    if host in {"youtu.be", "www.youtu.be"}:
        candidate = parsed.path.strip("/")
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        candidate = parse_qs(parsed.query).get("v", [""])[0]
        if parsed.path.startswith(("/shorts/", "/embed/", "/live/")):
            candidate = parsed.path.split("/")[2]
    else:
        raise ValueError("Only YouTube URLs are accepted.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", candidate):
        raise ValueError("The URL does not contain a valid YouTube video ID.")
    return candidate


class TimeoutSession(requests.Session):
    def request(self, *args, **kwargs):
        kwargs.setdefault("timeout", 15)
        return super().request(*args, **kwargs)


def fetch_youtube(value: str) -> dict:
    identifier = video_id(value)
    with TimeoutSession() as session:
        fetched = YouTubeTranscriptApi(http_client=session).fetch(identifier, languages=["en", "en-US", "en-GB"])
    segments = [{"text": s.text, "start": round(s.start, 3), "end": round(s.start + s.duration, 3)} for s in fetched]
    if not segments:
        raise ValueError("The caption track is empty.")
    return {"title": f"YouTube speech · {identifier}", "url": f"https://www.youtube.com/watch?v={identifier}",
            "video_id": identifier, "origin": "youtube_captions", "language": fetched.language_code,
            "auto_generated": fetched.is_generated, "segments": segments}


def _seconds(time: str) -> float:
    fields = time.replace(",", ".").split(":")
    return sum(float(value) * 60 ** index for index, value in enumerate(reversed(fields)))


def parse_text(text: str, title: str = "Imported transcript") -> dict:
    pattern = re.compile(r"(?:(\d{2}:)?\d{2}:\d{2}[,.]\d{3})\s*-->\s*(?:(\d{2}:)?\d{2}:\d{2}[,.]\d{3})")
    segments = []
    if pattern.search(text):
        for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
            lines = block.splitlines()
            for index, line in enumerate(lines):
                if "-->" in line and pattern.search(line):
                    left, right = line.split("-->", 1)
                    content = re.sub(r"<[^>]+>", "", " ".join(lines[index + 1:])).strip()
                    if content:
                        start, end = _seconds(left.strip()), _seconds(right.strip().split()[0])
                        if end < start:
                            raise ValueError("A subtitle ends before it starts.")
                        segments.append({"text": content, "start": start, "end": end})
        if not segments:
            raise ValueError("No valid subtitle cues found.")
    else:
        segments = [{"text": line.strip(), "start": None, "end": None}
                    for line in text.splitlines() if line.strip()]
    if not segments:
        raise ValueError("Enter a non-empty transcript.")
    return {"title": title, "url": None, "video_id": None, "origin": "user_transcript",
            "language": "en", "auto_generated": None, "segments": segments}


def demo_source(published: bool = False) -> dict:
    name = "kennedy_published.json" if published else "kennedy_speech.json"
    return json.loads((DATA / name).read_text(encoding="utf-8"))
