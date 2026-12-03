from collections import OrderedDict
import asyncio
import json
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
from .native import Native, runtime_status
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
JOBS: OrderedDict[str, dict] = OrderedDict()
TASKS: set[asyncio.Task] = set()


class AnalysisRequest(BaseModel):
    mode: str = "demo"
    engine: Literal["native", "llm", "gemini", "baseline"] = "baseline"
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


@app.get("/api/runtime")
async def runtime():
    return await run_in_threadpool(runtime_status)


@app.get("/api/demo/native")
def native_demo():
    result = json.loads((STATIC.parent / "data" / "native_verified_demo.json").read_text(encoding="utf-8"))
    result["analysis_id"] = uuid4().hex
    result["method"]["saved_result"] = True
    CACHE[result["analysis_id"]] = result
    while len(CACHE) > 20:
        CACHE.popitem(last=False)
    return result


async def _analyze(request: AnalysisRequest, gemini_api_key: str, progress=None):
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
            provider = {"gemini": partial(Gemini, api_key=gemini_api_key), "native": Native, "llm": Ollama}[request.engine]
            if progress:
                result = await run_in_threadpool(build_llm_graph, source, request.max_nodes, provider, progress)
            else:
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


@app.post("/api/analyze")
async def analyze(request: AnalysisRequest, gemini_api_key: str = Header(default="", alias="X-Gemini-API-Key")):
    return await _analyze(request, gemini_api_key)


@app.post("/api/jobs", status_code=202)
async def start_job(request: AnalysisRequest, gemini_api_key: str = Header(default="", alias="X-Gemini-API-Key")):
    if any(job["status"] == "running" for job in JOBS.values()):
        raise HTTPException(409, "An analysis is already running. Wait for it to finish before starting another.")
    identifier = uuid4().hex
    job = {"job_id": identifier, "status": "running", "progress": {"stage": "reading", "chunk": 0, "total_chunks": 0}}
    JOBS[identifier] = job
    while len(JOBS) > 20:
        JOBS.popitem(last=False)

    def update(value):
        job["progress"] = value

    async def run():
        try:
            result = await _analyze(request, gemini_api_key, update)
            job.update(status="complete", result=result)
        except HTTPException as error:
            job.update(status="failed", error=error.detail, status_code=error.status_code)
        except Exception:
            import logging
            logging.getLogger(__name__).exception("Background graph analysis failed")
            job.update(status="failed", error="Analysis failed. Check the app log for details.", status_code=500)

    task = asyncio.create_task(run())
    TASKS.add(task)
    task.add_done_callback(TASKS.discard)
    return {"job_id": identifier, "status": "running"}


@app.get("/api/jobs/{identifier}")
def job_status(identifier: str):
    job = JOBS.get(identifier)
    if job is None:
        raise HTTPException(404, "This job has expired. Generate the graph again.")
    return job


@app.post("/api/query")
async def query(request: QueryRequest):
    graph = CACHE.get(request.analysis_id)
    if graph is None:
        raise HTTPException(404, "This analysis has expired. Generate the graph again.")
    return await run_in_threadpool(retrieve, graph, request.query)
