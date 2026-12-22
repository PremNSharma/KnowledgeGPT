import logging
from functools import lru_cache
from pathlib import Path
from threading import RLock

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator

from catalog import LIMIT
from rag import Assistant

app = FastAPI(title="KnowledgeGPT")
lock = RLock()


@lru_cache(maxsize=1)
def engine():
    return Assistant("data/library")


@app.exception_handler(Exception)
async def failure(request, exc):
    logging.exception("KnowledgeGPT request failed")
    return JSONResponse(status_code=500, content={"detail":
        "Check the terminal and model downloads. If indexing failed, retry or rebuild."})


class Query(BaseModel):
    question: str = Field(min_length=1, max_length=400)
    k: int = Field(default=3, ge=1, le=8)

    @field_validator("question")
    @classmethod
    def validate_text(cls, value):
        if not value.strip():
            raise ValueError("Enter a question.")
        return value.strip()


@app.get("/")
def home():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.get("/documents")
def documents():
    with lock:
        return engine().db.documents()


@app.post("/documents")
def upload(file: UploadFile):
    name = Path(file.filename or "").name
    raw = file.file.read(LIMIT + 1)
    with lock:
        try:
            return engine().ingest(name, raw)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc


@app.delete("/documents/{doc}")
def delete(doc: str):
    with lock:
        if not engine().remove(doc):
            raise HTTPException(404, "Document not found.")
        return {"removed": doc}


@app.post("/index")
def rebuild():
    with lock:
        return engine().rebuild()


@app.post("/search")
def search(q: Query):
    with lock:
        return engine().search(q.question, q.k)


@app.post("/ask")
def ask(q: Query):
    with lock:
        return engine().ask(q.question, q.k)
