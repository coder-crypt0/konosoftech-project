import json
import threading
from time import monotonic, sleep

import pytest
import requests
from fastapi.testclient import TestClient

from app.llm_graph import Extraction, Review
from app.main import app
from app.model_error import ModelError
from app.native import Native, runtime_status, server_url


def reply(payload, status=200):
    response = requests.Response()
    response.status_code = status
    response._content = json.dumps(payload).encode()
    return response


@pytest.mark.parametrize('value', ['https://127.0.0.1:8089', 'http://example.invalid', 'http://127.0.0.1:8089/path',
                                 'http://user:pass@127.0.0.1', 'http://[broken', 'http://127.0.0.1:99999',
                                 'http://localhost.evil.invalid', 'http://127.0.0.1#fragment'])
def test_native_rejects_nonlocal_or_malformed_origins(monkeypatch, value):
    monkeypatch.setenv('SPEECH_GRAPH_NATIVE_URL', value)
    with pytest.raises(ModelError):
        server_url()


def test_native_uses_schema_and_disables_reasoning(monkeypatch):
    def post(self, url, *, json, timeout, allow_redirects):
        assert url == 'http://127.0.0.1:8089/v1/chat/completions'
        assert json['model'] == 'gork-27b'
        assert json['chat_template_kwargs'] == {'enable_thinking': False}
        assert json['response_format']['json_schema']['schema'] == Extraction.model_json_schema()
        assert json['temperature'] == 0 and json['max_tokens'] == 2450
        assert not self.trust_env and not allow_redirects
        assert timeout[1] >= 600
        return reply({'choices': [{'finish_reason': 'stop', 'message': {'content': '{"entities":[],"relations":[]}'}}]})

    monkeypatch.delenv('SPEECH_GRAPH_NATIVE_URL', raising=False)
    monkeypatch.delenv('SPEECH_GRAPH_NATIVE_MODEL', raising=False)
    monkeypatch.setattr(requests.Session, 'post', post)
    with requests.Session() as session:
        result = Native(session).chat('Extract', {'transcript': 'A speech.'}, Extraction, 2450)
    assert not result.entities and not result.relations


@pytest.mark.parametrize(('payload', 'status', 'expected'), [
    ({}, 503, 503), ({}, 400, 502), ({}, 404, 503),
    ({'choices': [{'finish_reason': 'length'}]}, 200, 502),
    ({'choices': []}, 200, 502),
    ({'choices': [{'finish_reason': 'stop', 'message': {'content': '{}'}}]}, 200, 502),
])
def test_native_failures_are_not_silently_replaced(monkeypatch, payload, status, expected):
    monkeypatch.setattr(requests.Session, 'post', lambda *a, **kw: reply(payload, status))
    with requests.Session() as session, pytest.raises(ModelError) as failure:
        Native(session).chat('Review', {}, Review, 1100)
    assert failure.value.status_code == expected


def test_native_end_to_end_grounding_and_review(monkeypatch):
    quote = 'NASA may explore Venus.'
    calls = []

    def post(self, url, *, json, **kwargs):
        schema = json['response_format']['json_schema']['name']
        calls.append(schema)
        if schema == 'Extraction':
            output = {'entities': [{'label': label, 'mention': label, 'type': kind}
                                   for label, kind in [('NASA', 'Organization'), ('Venus', 'Object')]],
                      'relations': [{'source': 'NASA', 'target': 'Venus', 'relation': 'explore', 'category': 'action',
                                     'polarity': 'positive', 'modality': 'modal', 'quote': quote}]}
        else:
            output = {'supported': [{'id': 0, 'explanation': 'The wording may explore describes a possible NASA mission to Venus.'}]}
        return reply({'choices': [{'finish_reason': 'stop', 'message': {'content': __import__('json').dumps(output)}}]})

    monkeypatch.setattr(requests.Session, 'post', post)
    with TestClient(app) as client:
        response = client.post('/api/analyze', json={'mode': 'text', 'engine': 'native', 'text': quote})
    assert response.status_code == 200, response.text
    graph = response.json()
    assert calls == ['Extraction', 'Review']
    assert graph['method']['engine'] == 'Native llama.cpp / gork-27b'
    edge, = graph['edges']
    assert edge['modality'] == 'modal' and edge['evidence'][0]['text'] == quote


def test_job_progress_completion_and_duplicate_guard(monkeypatch):
    import app.main as api
    from app.graph import build_graph
    from app.transcripts import parse_text

    graph = build_graph(parse_text('NASA explores space.'))
    entered, release = threading.Event(), threading.Event()

    def run(source, max_nodes, provider, progress):
        progress({'stage': 'reviewing', 'chunk': 1, 'total_chunks': 1})
        entered.set()
        assert release.wait(timeout=5)
        return graph

    monkeypatch.setattr(api, 'build_llm_graph', run)
    api.JOBS.clear()
    with TestClient(app) as client:
        response = client.post('/api/jobs', json={'mode': 'text', 'engine': 'native', 'text': 'NASA explores space.'})
        assert response.status_code == 202
        identifier = response.json()['job_id']
        assert entered.wait(timeout=5)
        assert client.get('/api/jobs/'+identifier).json()['progress']['stage'] == 'reviewing'
        assert client.post('/api/jobs', json={'mode': 'demo'}).status_code == 409
        release.set()
        deadline = monotonic()+5
        while monotonic() < deadline:
            result = client.get('/api/jobs/'+identifier).json()
            if result['status'] != 'running':
                break
            sleep(0.01)
        assert result['status'] == 'complete'
        assert result['result']['nodes']
        assert client.get('/api/jobs/missing').status_code == 404
    api.JOBS.clear()


def test_job_reports_provider_error(monkeypatch):
    import app.main as api

    def fail(*args, **kwargs):
        raise ModelError('Native model not available.', 503)

    monkeypatch.setattr(api, 'build_llm_graph', fail)
    with TestClient(app) as client:
        identifier = client.post('/api/jobs', json={'mode': 'text', 'engine': 'native', 'text': 'NASA explores space.'}).json()['job_id']
        deadline = monotonic()+5
        while monotonic() < deadline:
            result = client.get('/api/jobs/'+identifier).json()
            if result['status'] != 'running':
                break
            sleep(0.01)
        assert result['status'] == 'failed' and result['status_code'] == 503
        assert result['error'] == 'Native model not available.'
    api.JOBS.clear()


def test_runtime_health_does_not_generate(monkeypatch):
    monkeypatch.setattr(requests.Session, 'get', lambda *a, **kw: reply({'status': 'ok'}))
    assert runtime_status()['ready']


def test_saved_native_demo_is_labelled_and_searchable():
    with TestClient(app) as client:
        response = client.get('/api/demo/native')
        assert response.status_code == 200
        graph = response.json()
        assert graph['method']['saved_result']
        assert graph['verification']['kind'] == 'real local inference'
        assert graph['stats']['llm_relations'] == 1
        found = client.post('/api/query', json={'analysis_id': graph['analysis_id'], 'query': 'Venus'})
        assert found.status_code == 200 and found.json()['results']
