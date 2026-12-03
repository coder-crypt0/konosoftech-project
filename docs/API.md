# Speech Graph API

The local API runs at `http://127.0.0.1:8765`. Send JSON requests with `Content-Type: application/json`.

## Analyze a transcript

`POST /api/analyze` builds the knowledge graph and returns an `analysis_id`, source information, entities, edges, transcript passages, extraction details, and statistics. Edges include source evidence and timestamps when the transcript supplies them.

| Field | Values |
| --- | --- |
| `mode` | `demo` (default), `published`, `youtube`, or `text` |
| `engine` | `baseline` (API default), `native` for llama.cpp, `llm` for Ollama, or `gemini` |
| `text` | Pasted TXT, SRT, or VTT in text mode, up to 50,000 characters |
| `url` | YouTube URL or 11-character video ID in YouTube mode |
| `title` | Optional title for imported text |
| `max_nodes` | Maximum entities to display, from 10 to 100. Defaults to 55. |

For Gemini, pass the API key in the `X-Gemini-API-Key` header.

~~~json
{
  "mode": "text",
  "engine": "gemini",
  "text": "NASA may explore Venus."
}
~~~

## Search the graph

`POST /api/query` takes an `analysis_id` from the analysis response and a `query` of 2 to 300 characters. It returns matching entity IDs and original transcript excerpts ranked by graph-assisted and keyword retrieval.

~~~json
{
  "analysis_id": "id_from_the_analysis_response",
  "query": "Venus"
}
~~~

Analyses are held in memory, up to 20 graphs. Generate a fresh graph if the search API returns `404` for an expired result.

## API status

`GET /api/health` reports the running app version and status. `GET /openapi.json` returns the machine-readable schema.

`GET /api/runtime` checks native model readiness without generating text. `GET /api/demo/native` loads an explicitly saved real native test result and returns a usable analysis ID for search/export.

For longer LLM runs, `POST /api/jobs` accepts the same request and key header as analysis, returns `202` with a `job_id`, and runs extraction in the background. Poll `GET /api/jobs/{job_id}` for `running`, `complete` (with `result`), or `failed` (with `error` and `status_code`). Progress includes stage, excerpt number and total excerpts. One background analysis runs at a time; a second submission returns `409`. Jobs and analyses are bounded in-memory caches and are lost on restart. The synchronous analysis route remains compatible.
