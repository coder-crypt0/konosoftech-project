import pytest
from fastapi.testclient import TestClient

from app.graph import build_graph, retrieve
from app.main import app
from app.transcripts import parse_text, video_id, demo_source

client = TestClient(app)


@pytest.mark.parametrize("url", ["QXqlziZV63k", "https://youtu.be/QXqlziZV63k", "https://www.youtube.com/watch?v=QXqlziZV63k&t=5", "https://www.youtube.com/embed/QXqlziZV63k"])
def test_video_id(url):
    assert video_id(url) == "QXqlziZV63k"


@pytest.mark.parametrize("url", ["https://youtube.com.evil.invalid/watch?v=QXqlziZV63k", "file:///video", "https://youtube.com/watch?v=wrong"])
def test_reject_untrusted_urls(url):
    with pytest.raises(ValueError):
        video_id(url)


def test_subtitle_timestamps_are_preserved():
    source = parse_text("1\n00:00:03,500 --> 00:00:06,000\nNASA explores space.\n\n2\n00:00:07,000 --> 00:00:09,000\nHouston supports NASA.")
    graph = build_graph(source)
    assert graph["sentences"][0]["start"] == 3.5
    assert graph["sentences"][0]["end"] == 6.0
    assert all(e["evidence"] for e in graph["edges"])


def test_typed_relation_and_cooccurrence_are_distinct():
    graph = build_graph(parse_text("NASA explores space. Houston supports NASA."))
    assert any(e["kind"] == "dependency" and e["relation"] == "explore" for e in graph["edges"])
    assert any(e["kind"] == "cooccurrence" for e in graph["edges"])
    assert all(s["start"] is None for s in graph["sentences"])


def test_negation_and_modality_do_not_become_positive_facts():
    graph = build_graph(parse_text("NASA does not fund weapons. NASA may explore Venus."))
    relations = [e for e in graph["edges"] if e["kind"] == "dependency"]
    assert any(e["relation"] == "fund" and e["polarity"] == "negative" for e in relations)
    assert any(e["relation"] == "explore" and e["modality"] == "modal" for e in relations)


def test_retrieval_returns_original_evidence():
    graph = build_graph(parse_text("NASA explores space. Houston supports NASA. Newton studied gravity."))
    found = retrieve(graph, "NASA")
    assert found["seeds"]
    assert found["results"]
    assert all(item["text"] in [s["text"] for s in graph["sentences"]] for item in found["results"])
    assert "answer" not in found


def test_api_validation_and_expiry():
    assert client.post("/api/analyze", json={"mode": "text", "text": ""}).status_code == 400
    assert client.post("/api/analyze", json={"mode": "text", "text": "x" * 50001}).status_code == 422
    assert client.post("/api/query", json={"analysis_id": "missing", "query": "moon"}).status_code == 404


def test_demo_end_to_end():
    response = client.post("/api/analyze", json={"mode": "demo", "max_nodes": 35})
    assert response.status_code == 200
    graph = response.json()
    ids = {node["id"] for node in graph["nodes"]}
    assert 0 < len(ids) <= 35
    assert graph["edges"]
    assert all(e["source"] in ids and e["target"] in ids and e["evidence"] for e in graph["edges"])
    response = client.post("/api/query", json={"analysis_id": graph["analysis_id"], "query": "space"})
    assert response.status_code == 200
    assert response.json()["results"]


def test_vtt_cue_settings():
    source = parse_text("WEBVTT\n\n00:03.500 --> 00:06.000 align:start\nNASA explores space.")
    assert source["segments"][0]["start"] == 3.5


def test_published_comparison_is_untimed():
    source = demo_source(published=True)
    graph = build_graph(source)
    assert source["origin"] == "published_transcript"
    assert all(s["start"] is None for s in graph["sentences"])
    assert graph["stats"]["dependency_relations"] > 0
