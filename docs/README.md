# Speech Graph

Speech Graph builds an evidence-linked knowledge graph from English YouTube captions or an imported transcript. The workbench lets you inspect which entities are connected, how they are connected, and which words in the speech support each relationship.

## Run from source

Install Python 3.12 and open a terminal in the project root, the folder containing `app/` and `run.ps1`.

### Windows (PowerShell)

If `.venv` is already set up, start the server directly. This command also works when PowerShell scripts are disabled.

~~~powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8765
~~~

On a fresh checkout, use the Windows Python launcher to create the environment and install the locked packages before starting the server.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8765
~~~

If `pydantic_core._pydantic_core` fails to import, check `.\.venv\Scripts\python.exe --version`. If the environment uses another Python version or has mismatched packages, rename `.venv` and rerun the three setup commands above. When PowerShell scripts are enabled, `.\run.ps1` can also set up the environment and start the app.

### macOS and Linux

~~~bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m spacy download en_core_web_sm
python -m uvicorn app.main:app --host 127.0.0.1 --port 8765
~~~

Keep the terminal open and go to [the workbench](http://127.0.0.1:8765). To try the code with the bundled transcript and no model setup, select **spaCy baseline** and click **Generate graph**.

To use your own video, select **YouTube link** under **Transcript source**, paste the link or video ID, and click **Generate graph**. The video needs accessible English captions.

### Gemini API

Create a key in [Google AI Studio](https://aistudio.google.com/apikey). In the workbench, select **Gemini API**, paste your key into the masked field, and click **Generate graph**.

Gemini analyzes transcript excerpts on Google's servers. The key stays in the field while the page is open. The default model is Gemini 3.5 Flash-Lite. If calling the Speech Graph API directly, supply the key in the `X-Gemini-API-Key` request header. [Gemini model documentation](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite)

### Native local model (configured on this machine)

The existing `gork-27b` folder contains a Qwen-based 27B GGUF and its verified llama.cpp Vulkan runtime. Speech Graph uses its OpenAI-compatible loopback endpoint directly; it does not import or copy the 19 GB weights into Ollama.

~~~powershell
.\run.ps1 -Engine native
~~~

This starts/reuses the native model on `127.0.0.1:8089` with 32 GPU layers and 4096 context tokens, waits for readiness, then serves the app on `127.0.0.1:8765`. The previous 48-layer launch failed GPU allocation; 32 layers loaded successfully. The model directory defaults to the sibling `gork-27b` folder. Override it with `-ModelDirectory` if needed.

For an immediate presentation, select **Local model · native** and **Load verified native demo**. This is explicitly a saved result from a real local run on the synthetic sentence “NASA may explore Venus.” It contains two entities and one reviewed modal relation, not a graph of the full speech. Fresh extraction plus review took **138.639 seconds** on this machine; longer transcripts can take much longer. **Generate graph** always performs fresh inference. Model runs show extraction/review stages and excerpt counts.

The native chat is also available at `http://127.0.0.1:8089`. The native process remains available when the app stops; stop it with `Stop-Gork.ps1` from the model folder. Run `run.ps1 -Engine baseline` to start without loading a local LLM. To use another loopback llama.cpp server, set `SPEECH_GRAPH_NATIVE_URL` and `SPEECH_GRAPH_NATIVE_MODEL` before launch.

### Local Ollama (alternate)

Install and start [Ollama](https://ollama.com/download), then download the default model once.

~~~shell
ollama pull qwen3:4b-instruct
~~~

Select **Local LLM · Ollama** in the workbench and generate a graph. Import [the short validation transcript](../data/validation_speech.txt) for a quick first run. The bundled Kennedy captions are available for a longer, timestamped demonstration.

The app connects to Ollama at `127.0.0.1:11434`. Set `SPEECH_GRAPH_MODEL` before launching the app to select another locally installed instruction model with JSON-schema output support.

## Extraction workflow

~~~mermaid
flowchart LR
    S[YouTube captions or imported transcript] --> P[Overlapping excerpts with source offsets]
    P --> X[LLM extracts entity and relationship proposals]
    X --> G[Check labels, endpoint mentions and exact quotes]
    G --> R[LLM reviews direction, category and claim scope]
    R --> V[Graph with explanations and cue times]
    V --> I[Inspect, search and export]
~~~

- The LLM extracts typed entities and directed relationships with specific labels and categories. Its proposals record negation and whether claims are asserted, modal, conditional, or reported.
- The app checks that accepted entity mentions and quotes occur in the source after whitespace normalization. A second model call reviews the grounded proposals and writes a short explanation for each accepted quote.
- JSON and CSV exports include the explanations and provenance. Mermaid exports the graph structure and edge labels. The workbench also supports graph-assisted and keyword retrieval over original transcript passages.
- The spaCy baseline provides the original dependency relations and co-occurrence graph for comparison on the same transcript. Existing API clients that omit `engine` retain that behavior. Send `"engine": "llm"` to `POST /api/analyze` for Ollama or `"engine": "gemini"` for Gemini.
- Python coordinates the provider calls, grounds the evidence and merges the results. NetworkX computes neighbor counts and graph communities.

## Verification

~~~bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
node --check static/app.js
~~~

On Windows, use `.venv\Scripts\python.exe` for the Python commands after running `.\run.ps1`. The model regression checks simulate provider responses to verify validation and API behavior. See the [review changes and verification results](PROGRESS.md) and the [mentor demo steps](DEMO.md). `scripts/export_demo.py` regenerates the checked-in **baseline** graph, CSV and retrieval snapshots.

## Project files

| Location | Purpose |
| --- | --- |
| `app/transcripts.py` | YouTube caption acquisition and TXT, SRT and VTT import |
| `app/llm_graph.py` | Contextual extraction, grounding, semantic review and graph merging |
| `app/ollama.py` | Local model requests and structured response validation |
| `app/gemini.py` | Gemini API requests and structured response validation |
| `app/graph.py` | spaCy baseline, graph assembly and extractive retrieval |
| `app/main.py` | FastAPI routes and in-memory analysis cache |
| `static/` | Graph workbench |
| `docs/` | [Technical study](STUDY.md), [printable report](report.html) and [API reference](API.md) |

## Limits

The prototype accepts English transcripts up to 50,000 characters and displays up to 100 entities. YouTube mode requires accessible English captions. Caption timestamps cover the cues containing the quote. TXT inputs remain untimed. The model proposes up to 14 entities and eight relations per excerpt. It can miss or misinterpret relationships, especially with noisy captions or long-distance references. Model review checks support within the speech, and extraction accuracy still needs a labelled benchmark.

The app runs on loopback for a single user and keeps up to 20 analyses in memory. Audio transcription, generated answers, persistence and shared deployment are future work. The original speech is available from [Rice University's video](https://www.youtube.com/watch?v=QXqlziZV63k) and [published transcript](https://www.rice.edu/jfk-speech).
