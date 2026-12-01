from collections import OrderedDict
from functools import partial
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .gemini import Gemini
from .graph import build_graph, retrieve
from .llm_graph import build_llm_graph
from .model_error import ModelError
from .ollama import Ollama
from .transcripts import demo_source, fetch_youtube, parse_text

app = FastAPI(
    title="Speech Graph",
    version="0.2.0",
    description="Evidence-linked speech knowledge graph PoC",
    docs_url=None,
    redoc_url=None,
)
STATIC = Path(__file__).resolve().parent.parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")
CACHE: OrderedDict[str, dict] = OrderedDict()


class AnalysisRequest(BaseModel):
    mode: str = "demo"
    engine: Literal["llm", "gemini", "baseline"] = "baseline"
    text: str = Field(default="", max_length=50000)
    url: str = Field(default="", max_length=500)
    title: str = Field(default="Imported transcript", max_length=120)
    max_nodes: int = Field(default=55, ge=10, le=100)


class QueryRequest(BaseModel):
    analysis_id: str
    query: str = Field(min_length=2, max_length=300)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "version": app.version}


@app.post("/api/analyze")
async def analyze(request: AnalysisRequest, gemini_api_key: str = Header(default="", alias="X-Gemini-API-Key")):
    try:
        if request.mode in {"demo", "published"}:
            source = demo_source(published=request.mode == "published")
        elif request.mode == "youtube":
            try:
                source = await run_in_threadpool(fetch_youtube, request.url)
            except ValueError:
                raise
            except Exception as error:
                raise HTTPException(502, "YouTube captions could not be retrieved. The video may lack English captions or YouTube may block access. Paste a transcript or upload TXT/SRT/VTT instead.") from error
        elif request.mode == "text":
            source = parse_text(request.text, request.title)
        else:
            raise ValueError("Choose demo, published, youtube, or text mode.")
        if request.engine == "baseline":
            result = await run_in_threadpool(build_graph, source, request.max_nodes)
        else:
            provider = partial(Gemini, api_key=gemini_api_key) if request.engine == "gemini" else Ollama
            result = await run_in_threadpool(build_llm_graph, source, request.max_nodes, provider)
    except ModelError as error:
        raise HTTPException(error.status_code, str(error)) from error
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except OSError as error:
        raise HTTPException(503, "The NLP model is missing. Run: python -m spacy download en_core_web_sm") from error
    analysis_id = uuid4().hex
    result["analysis_id"] = analysis_id
    CACHE[analysis_id] = result
    while len(CACHE) > 20:
        CACHE.popitem(last=False)
    return result


@app.post("/api/query")
async def query(request: QueryRequest):
    graph = CACHE.get(request.analysis_id)
    if graph is None:
        raise HTTPException(404, "This analysis has expired. Generate the graph again.")
    return await run_in_threadpool(retrieve, graph, request.query)
