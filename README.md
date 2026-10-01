# Speech Graph

A small industry-project proof of concept for semantic analysis of speech. It takes English YouTube captions or a transcript, builds an evidence-linked graph, and compares graph-assisted retrieval with a keyword baseline.

**This implements knowledge-graph construction and extractive graph retrieval. It is not a full Microsoft GraphRAG installation and does not use a generative model.**

## Run

Python 3.12 was used for the checked build. On Windows, from this directory:

```powershell
.\run.ps1
```

Open **http://127.0.0.1:8765** and click **Generate graph**. The sample speech is bundled, so the demo does not depend on YouTube being available. The first installation/model download needs internet access.

For a fresh environment, or on macOS/Linux:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements-lock.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8765
```

The lockfile records the packages verified on Python 3.12/Windows. For another Python version, use `requirements.txt` followed by `python -m spacy download en_core_web_sm`.

## What works

- Real English caption acquisition from a YouTube URL or video ID.
- A cached Kennedy speech acquired from Rice University's YouTube video, with original cue timestamps and automatic-caption provenance.
- A published excerpt of the same speech for inspecting the effect of punctuation; this comparison is untimed and covers less text.
- Paste/import TXT, SRT and VTT; untimed text remains untimed.
- spaCy named entities, noun phrases, small alias map, dependency relations, and explicitly labelled co-occurrence edges.
- Local graph communities, mention counts, connected entities and sentence evidence.
- An interactive graph, filters, entity/relation tables, transcript view and video timestamp links.
- Extractive graph-assisted retrieval beside a keyword baseline.
- JSON, evidence CSV and Mermaid graph exports.
- A browser-readable study with diagrams and a Markdown report.

## Demo sequence (3 minutes)

1. Generate the sample graph. Explain that solid links are grammatical relations; dashed links are shared sentence context.
2. Search for **Houston** in the entity filter. Select its row in the Entities tab and inspect source sentences.
3. Open a **Play** link to locate evidence in the video. Time bounds come from caption cues, not exact word alignment.
4. Search **space science** and compare the original sentences returned by the two retrieval methods.
5. Import the small transcript in `data/validation_speech.txt` to show parsed verb relations and negation handling.
6. Export JSON or CSV. Open **Project notes & diagrams** for the study and architecture.

## Verification

```bash
pip install -r requirements-dev.txt
python -m pytest -q
python scripts/export_demo.py
```

`scripts/acquire_demo.py` refreshes the cached source. It tries live YouTube captions and explicitly falls back to Rice's published transcript if captions cannot be acquired; the source origin is stored in JSON. `scripts/export_demo.py` regenerates the inspectable graph and retrieval artifacts in `data/`.

## Architecture

```mermaid
flowchart LR
    Y[YouTube English captions] --> T[Transcript and cue times]
    F[TXT / SRT / VTT] --> T
    D[Bundled speech] --> T
    T --> N[spaCy NER and noun phrases]
    N --> R[Dependency rules and co-occurrence]
    R --> G[NetworkX graph and evidence]
    G --> V[Cytoscape workbench]
    G --> Q[Lexical seeds and one-hop retrieval]
    Q --> E[Original source sentences]
    G --> X[JSON / CSV / Mermaid exports]
```

## Project files

| Location | Purpose |
| --- | --- |
| `app/transcripts.py` | Validated video IDs, captions, subtitle parsing |
| `app/graph.py` | Entity extraction, relations, communities, retrieval |
| `app/main.py` | FastAPI routes and bounded in-memory analysis cache |
| `static/` | Plain browser interface; vendored graph/diagram libraries |
| `data/` | Real cached source, generated demo results and a labelled validation fixture |
| `docs/STUDY.md` | Means, limitations, method selection and references |
| `docs/PROGRESS.md` | Review milestones, evidence and remaining work |
| `docs/DEMO.md` | Presentation script and viva notes |
| `tests/` | Pipeline and API regression checks |

## Boundaries

English only. No audio transcription, diarization, coreference resolution, RDF reasoning, vector index or generated answers. Automatic captions can lack punctuation and miss names. Extracted relations require review; a co-occurrence link never proves a fact. At most 100 entities and 50,000 transcript characters are supported. The graph display limit can omit useful entities.

Analyses are held in memory, up to 20 graphs. Restarting the server clears them. The app is intended for a local single-user demo and binds to loopback; it has no authentication or durable storage. Transcript text is processed locally after acquisition. Libraries are vendored for offline viewing. Use transcripts you are permitted to process; no video/audio download is performed.

Source speech: [Rice University video](https://www.youtube.com/watch?v=QXqlziZV63k) and [published transcript](https://www.rice.edu/jfk-speech). Third-party library license notices are in `static/vendor/`.
