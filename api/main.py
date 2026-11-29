"""
api/main.py - Main FastAPI Application for the MAS Reliability Framework.
Exposes RESTful APIs and real-time WebSocket streaming endpoints.
"""

from __future__ import annotations
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
import os
import sys

if os.name == "nt":
    for p in sys.path:
        torch_lib = os.path.join(p, "torch", "lib")
        if os.path.isdir(torch_lib):
            try:
                os.add_dll_directory(torch_lib)
            except Exception:
                pass

try:
    import torch  # Pre-load PyTorch DLLs on main thread for Windows stability
except Exception:
    torch = None
import json
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.routes import health, runs, faults, validation, judge, dataset, evaluation, architecture, gemini
from api.service import execute_pipeline_streaming, get_cached_dataset, get_cached_index

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("mas_api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Preload dataset and index into memory during startup for low latency
    logger.info("Pre-warming dataset and retrieval index cache...")
    try:
        get_cached_dataset()
        get_cached_index()
        logger.info("Dataset and retrieval index pre-warmed successfully.")
    except Exception as exc:
        logger.warning(f"Could not pre-warm index: {exc}")
    yield


app = FastAPI(
    title="MAS Reliability Observatory API",
    description=(
        "Research and engineering API for Multi-Agent System reliability, "
        "handoff validation, peer consistency checking, guarded recovery, "
        "runtime monitoring, failure attribution, and LLM-as-a-judge evaluation."
    ),
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    lifespan=lifespan,
)

# CORS configuration for development and local UI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount all feature routers under /api
app.include_router(health.router, prefix="/api", tags=["System & Health"])
app.include_router(runs.router, prefix="/api", tags=["Pipeline Runs"])
app.include_router(faults.router, prefix="/api", tags=["Fault Injection"])
app.include_router(validation.router, prefix="/api", tags=["Validation & Consistency"])
app.include_router(judge.router, prefix="/api", tags=["LLM Judge"])
app.include_router(dataset.router, prefix="/api", tags=["SciFact Dataset"])
app.include_router(evaluation.router, prefix="/api", tags=["Evaluation & Statistics"])
app.include_router(architecture.router, prefix="/api", tags=["Architecture & Testing"])
app.include_router(gemini.router, prefix="/api", tags=["Gemini Cloud Integration"])


import os
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

DIST_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend", "dist"))
if os.path.exists(DIST_DIR):
    assets_dir = os.path.join(DIST_DIR, "assets")
    if os.path.exists(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")


@app.get("/")
async def root():
    index_file = os.path.join(DIST_DIR, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {
        "system": "MAS Reliability Observatory",
        "status": "online",
        "docs": "/api/docs",
        "health": "/api/health",
        "models": "/api/models",
    }


@app.get("/favicon.svg")
async def serve_favicon():
    fav = os.path.join(DIST_DIR, "favicon.svg")
    if os.path.exists(fav):
        return FileResponse(fav)
    return JSONResponse(status_code=404, content={"detail": "Not found"})


@app.get("/icons.svg")
async def serve_icons():
    icons_file = os.path.join(DIST_DIR, "icons.svg")
    if os.path.exists(icons_file):
        return FileResponse(icons_file)
    return JSONResponse(status_code=404, content={"detail": "Not found"})


@app.get("/vite.svg")
async def serve_vite_icon():
    vsvg = os.path.join(DIST_DIR, "vite.svg")
    if os.path.exists(vsvg):
        return FileResponse(vsvg)
    return JSONResponse(status_code=404, content={"detail": "Not found"})


@app.websocket("/api/ws/run")
async def websocket_run_pipeline(websocket: WebSocket):
    """
    WebSocket endpoint for real-time live pipeline execution.
    Clients send a JSON payload with run parameters, and receive step-by-step
    progress events (planner, retrieval, evidence, critical, validation,
    peer consistency, guard decision, recovery, synthesis, judge, attribution).
    """
    await websocket.accept()
    logger.info("WebSocket client connected for live execution.")

    try:
        while True:
            raw_text = await websocket.receive_text()
            try:
                data = json.loads(raw_text)
            except Exception as e:
                await websocket.send_json({"event": "error", "message": f"Invalid JSON payload: {e}"})
                continue

            question = str(data.get("question") or "").strip()
            if not question:
                await websocket.send_json({"event": "error", "message": "Research question is required and cannot be empty."})
                continue
            condition = data.get("condition", "C_proposed")
            fault_type = data.get("fault_type")
            fault_location = data.get("fault_location", "evidence->validator")
            severity = data.get("severity", "medium")
            provider = data.get("provider", "mock")
            model = data.get("model")
            top_k = int(data.get("top_k", 5))
            seed = int(data.get("seed", 42))
            use_nli = bool(data.get("use_nli", False))
            disagreement_threshold = float(data.get("disagreement_threshold", 0.70))
            semantic_threshold = float(data.get("semantic_threshold", 0.25))
            grounding_threshold = float(data.get("grounding_threshold", 0.18))

            async def send_event(event_type: str, event_data: dict):
                try:
                    await websocket.send_json({
                        "event": event_type,
                        "data": event_data,
                    })
                except Exception:
                    pass

            try:
                await execute_pipeline_streaming(
                    question=question,
                    condition=condition,
                    fault_type=fault_type if fault_type != "none" else None,
                    fault_location=fault_location,
                    severity=severity,
                    provider=provider,
                    model=model,
                    top_k=top_k,
                    seed=seed,
                    use_nli=use_nli,
                    disagreement_threshold=disagreement_threshold,
                    semantic_threshold=semantic_threshold,
                    grounding_threshold=grounding_threshold,
                    event_callback=send_event,
                )
            except Exception as exc:
                logger.error(f"Error during streaming execution: {exc}", exc_info=True)
                await websocket.send_json({"event": "run_failed", "message": str(exc)})

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected.")
    except Exception as exc:
        logger.error(f"Unexpected WebSocket error: {exc}")


@app.get("/{full_path:path}")
async def serve_spa_fallback(full_path: str):
    if full_path.startswith("api"):
        return JSONResponse(status_code=404, content={"detail": "Not found"})
    file_path = os.path.join(DIST_DIR, full_path)
    if os.path.exists(file_path) and os.path.isfile(file_path):
        return FileResponse(file_path)
    index_file = os.path.join(DIST_DIR, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return JSONResponse(status_code=404, content={"detail": "Not found"})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)
