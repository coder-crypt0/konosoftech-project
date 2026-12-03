import json

import pytest
import requests
from fastapi.testclient import TestClient

from app.llm_graph import build_llm_graph
from app.main import app
from app.transcripts import parse_text

client = TestClient(app)


def reply(payload, status=200):
    response = requests.Response()
    response.status_code = status
    response._content = json.dumps(payload).encode()
    return response


def structured(payload):
    return reply({"message": {"content": json.dumps(payload)}, "done_reason": "stop"})


def proposal(source, relation, target, quote, polarity="positive", modality="asserted"):
    return {"source": source, "target": target, "relation": relation, "category": "action",
            "polarity": polarity, "modality": modality, "quote": quote}


def entity(label, entity_type):
    return {"label": label, "mention": label, "type": entity_type}


def test_llm_graph_requires_grounded_quotes_and_semantic_review(monkeypatch):
    quote = "NASA may explore Venus."
    extraction = {
        "entities": [entity("NASA", "Organization"), entity("Venus", "Object"),
                     entity("Earth", "Object"), entity("Unmentioned", "Person")],
        "relations": [
            proposal("NASA", "explore", "Venus", quote, modality="modal"),
            proposal("NASA", "explore", "Earth", "NASA explores Earth."),
            proposal("NASA", "related to", "Venus", quote),
            proposal("Venus", "explore", "NASA", quote),
            proposal("NASA", "explore", "Earth", quote),
        ],
    }
    explanation = "The speech names Venus as a possible destination for NASA's exploration."
    calls = []

    def post(self, url, *, json, timeout, allow_redirects):
        assert url == "http://127.0.0.1:11434/api/chat"
        assert json["format"]["type"] == "object"
        assert timeout and not allow_redirects and not self.trust_env
        calls.append(json["messages"][1]["content"])
        if len(calls) == 1:
            return structured(extraction)
        return structured({"supported": [{"id": 0, "explanation": explanation},
                                        {"id": 1, "explanation": "An unknown review ID is ignored."}]})

    monkeypatch.setattr(requests.Session, "post", post)
    response = client.post("/api/analyze", json={"mode": "text", "engine": "llm", "text": (
        "1\n00:00:03,500 --> 00:00:06,000\nNASA may explore\n\n"
        "2\n00:00:07,000 --> 00:00:09,000\nVenus. Earth is also mentioned."
    )})
    assert response.status_code == 200, response.json()
    graph = response.json()
    assert graph["method"]["generative_model"]
    assert graph["stats"]["rejected_entity_proposals"] == 1
    assert graph["stats"]["rejected_relation_proposals"] == 4
    assert {node["label"] for node in graph["nodes"]} == {"NASA", "Venus", "Earth"}
    assert graph["stats"]["cooccurrences"] == 0
    assert len(calls) == 2
    assert [item["id"] for item in json.loads(calls[1])["proposals"]] == [0, 3]
    edge, = graph["edges"]
    assert (edge["source"], edge["relation"], edge["target"]) == ("nasa", "explore", "venus")
    assert (edge["category"], edge["polarity"], edge["modality"]) == ("action", "positive", "modal")
    assert edge["evidence"] == [{"text": quote, "start": 3.5, "end": 9.0, "segment_ids": [0, 1],
                                 "sentence_id": 0, "explanation": explanation}]
    result = client.post("/api/query", json={"analysis_id": graph["analysis_id"], "query": "Venus"})
    assert result.status_code == 200
    assert result.json()["seeds"] == ["venus"]
    assert result.json()["results"]


def test_overlapping_chunks_deduplicate_edges_and_mentions(monkeypatch):
    import app.llm_graph as pipeline

    quote = "NASA did not fund Apollo."
    chunks = ["Opening passage.", "Second passage.", "Third passage.", quote, "Closing passage."]
    text = " ".join(chunks)
    ranges = [(text.index(part), text.index(part) + len(part)) for part in chunks]
    monkeypatch.setattr(pipeline, "_passage_ranges", lambda text: ranges)

    def post(self, url, *, json, **kwargs):
        if json["format"]["title"] == "Extraction":
            assert quote in json["messages"][1]["content"]
            return structured({
                "entities": [entity("NASA", "Organization"), entity("Apollo", "Event")],
                "relations": [proposal("NASA", "fund", "Apollo", quote, polarity="negative")],
            })
        return structured({"supported": [{"id": 0, "explanation": "The speaker denies NASA funding Apollo."}]})

    monkeypatch.setattr(requests.Session, "post", post)
    graph = build_llm_graph(parse_text(text))
    assert graph["stats"]["chunks"] == 2
    assert all(node["mentions"] == 1 for node in graph["nodes"])
    edge, = graph["edges"]
    assert edge["polarity"] == "negative"
    assert edge["weight"] == 1 and edge["evidence"][0]["start"] is None


@pytest.mark.parametrize(("status", "payload", "expected"), [
    (404, {}, 503),
    (200, {"message": {"content": "{}"}}, 502),
    (200, {"done_reason": "length"}, 502),
])
def test_llm_errors_are_visible_without_baseline_fallback(monkeypatch, status, payload, expected):
    monkeypatch.setattr(requests.Session, "post", lambda *args, **kwargs: reply(payload, status))
    response = client.post("/api/analyze", json={"mode": "text", "engine": "llm", "text": "NASA explores space."})
    assert response.status_code == expected
    assert "detail" in response.json()


def test_gemini_uses_the_same_grounding_and_review_pipeline(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "models/gemini-test")
    monkeypatch.setattr("app.gemini.sleep", lambda seconds: None)
    quote = "NASA may explore Venus."
    explanation = "The phrase 'may explore' identifies a possibility for NASA."
    calls = []

    def post(self, url, *, headers, timeout, allow_redirects, **kwargs):
        assert url == "https://generativelanguage.googleapis.com/v1beta/models/gemini-test:generateContent"
        assert headers["x-goog-api-key"] == "test-server-key"
        assert timeout and not allow_redirects
        body = kwargs["json"]
        assert body["generationConfig"]["responseMimeType"] == "application/json"
        schema = body["generationConfig"]["responseJsonSchema"]
        data = body["contents"][0]["parts"][0]["text"]
        calls.append(schema["title"])
        assert quote in data
        if len(calls) == 1:
            return reply({"error": {"status": "UNAVAILABLE"}}, status=503)
        if schema["title"] == "Extraction":
            result = {
                "entities": [entity("NASA", "Organization"), entity("Venus", "Object")],
                "relations": [proposal("NASA", "explore", "Venus", quote, modality="modal"),
                              proposal("NASA", "orbit", "Venus", "NASA orbits Venus.")],
            }
        else:
            assert "NASA orbits Venus" not in data
            result = {"supported": [{"id": 0, "explanation": explanation}]}
        return reply({"candidates": [{"finishReason": "STOP", "content": {"parts": [
            {"thought": True, "text": "An internal thought."},
            {"text": json.dumps(result)},
        ]}}]})

    monkeypatch.setattr(requests.Session, "post", post)
    response = client.post("/api/analyze", headers={"X-Gemini-API-Key": "test-server-key"},
                           json={"mode": "text", "engine": "gemini", "text": quote})
    assert response.status_code == 200, response.json()
    graph = response.json()
    assert calls == ["Extraction", "Extraction", "Review"]
    assert graph["method"]["engine"] == "Gemini / gemini-test"
    assert "test-server-key" not in response.text
    edge, = graph["edges"]
    assert edge["modality"] == "modal"
    assert edge["evidence"][0]["text"] == quote
    assert edge["evidence"][0]["explanation"] == explanation


def test_gemini_reports_missing_key_without_contacting_the_provider(monkeypatch):
    def post(*args, **kwargs):
        pytest.fail("Gemini was contacted without an API key")

    monkeypatch.setattr(requests.Session, "post", post)
    response = client.post("/api/analyze", json={"mode": "text", "engine": "gemini", "text": "NASA explores space."})
    assert response.status_code == 400
    assert "Enter a Gemini API key" in response.json()["detail"]
