from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import shutil
from threading import Lock
from time import monotonic
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from providers import SOURCES, catbus_path, catbus_search, keywords, search_link
from youtube import youtube_search

ROOT = Path(__file__).resolve().parent
app = FastAPI(title="AFF Video Research", version="0.1.0")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
POOL = ThreadPoolExecutor(max_workers=3)
CACHE = {}
LOCK = Lock()
SOURCE_LOCKS = {source: Lock() for source in SOURCES}
COOLDOWNS = {}

Source = Literal["douyin", "xhs", "kuaishou", "bilibili", "tiktok", "youtube"]

class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=120)
    zh: str = Field(default="", max_length=120)
    en: str = Field(default="", max_length=120)
    sources: list[Source] = Field(min_length=1, max_length=6)
    limit: int = Field(default=8, ge=1, le=20)

    @field_validator("query", "zh", "en")
    @classmethod
    def validate_query(cls, value):
        value = value.strip()
        if value.startswith("-") or any(ord(c) < 32 for c in value):
            raise ValueError("Invalid keyword")
        return value

    @field_validator("query")
    @classmethod
    def require_query(cls, value):
        if not value:
            raise ValueError("Enter a keyword")
        return value

@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")

@app.get("/api/health")
def health():
    return {"catbus_installed": bool(catbus_path()), "youtube_available": bool(shutil.which("curl")), "sources": SOURCES}

@app.get("/api/keywords")
def expand(q: str = ""):
    return keywords(q[:120])

def cached_search(source, query, limit):
    key = (source, query, limit)
    with SOURCE_LOCKS[source]:
        now = monotonic()
        with LOCK:
            cached = CACHE.get(key)
            if cached and cached[0] > now:
                return {**cached[1], "cached": True}
            if COOLDOWNS.get(source, 0) > now:
                return {"source": source, "query": query, "search_url": search_link(source, query), "items": [], "status": "restricted", "message": "Tạm dừng nguồn 2 phút sau khi bị giới hạn."}
        result = youtube_search(query, limit) if source == "youtube" else catbus_search(source, query, limit)
        with LOCK:
            if result["status"] == "restricted":
                COOLDOWNS[source] = monotonic() + 120
            if result["status"] in ("ok", "empty"):
                for k in list(CACHE):
                    if CACHE[k][0] < now:
                        del CACHE[k]
                if len(CACHE) >= 256:
                    del CACHE[next(iter(CACHE))]
                CACHE[key] = (monotonic() + 300, result)
        return result

@app.post("/api/search")
def search(request: SearchRequest):
    expanded = keywords(request.query)
    terms = {"zh": request.zh or expanded["zh"], "en": request.en or expanded["en"]}
    selected = list(dict.fromkeys(request.sources))
    jobs = [POOL.submit(cached_search, source, terms[SOURCES[source]["lang"]], request.limit) for source in selected]
    results = [job.result() for job in jobs]
    return {"query": request.query, "keywords": terms, "searched_at": datetime.now(timezone.utc).isoformat(), "results": results}
