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

from providers import SOURCES, catbus_path, catbus_search, search_link
from translation import translate_keywords
from youtube import youtube_search
from web_index import indexed_search, google_link
from bilibili_guest import search_bilibili

ROOT = Path(__file__).resolve().parent
app = FastAPI(title="AFF Video Research", version="0.2.0")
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
    return {"catbus_installed": bool(catbus_path()), "youtube_available": bool(shutil.which("curl")), "web_index_available": True, "public_sources": ["youtube", "bilibili"], "sources": SOURCES}

@app.get("/api/keywords")
def expand(q: str = "", offline: bool = False, target: Literal["both", "zh", "en"] = "both"):
    return translate_keywords(q[:120], ("zh", "en") if target == "both" else (target,), offline=offline)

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
        if source == "youtube":
            result = youtube_search(query, limit)
        elif source == "bilibili":
            result = search_bilibili(query, limit)
        else:
            result = catbus_search(source, query, limit)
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
    selected = list(dict.fromkeys(request.sources))
    supplied = {"zh": request.zh, "en": request.en}
    missing = {SOURCES[source]["lang"] for source in selected if not supplied[SOURCES[source]["lang"]]}
    expanded = translate_keywords(request.query, missing) if missing else {}
    terms = {t: supplied[t] or expanded.get(t) or request.query for t in ("zh", "en")}
    direct = [s for s in selected if s in ("youtube", "bilibili") or catbus_path()]
    pending_index = [s for s in selected if s not in direct]
    jobs = [POOL.submit(cached_search, source, terms[SOURCES[source]["lang"]], request.limit) for source in direct]
    index_job = POOL.submit(indexed_search, pending_index, terms, request.limit) if pending_index else None
    direct_results = [job.result() for job in jobs]
    # A local Catbus install without an authenticated session can still use the web index.
    fallback = [r["source"] for r in direct_results if
                (r["source"] == "bilibili" and r["status"] != "ok") or
                (r["source"] not in ("youtube", "bilibili") and r["status"] in ("auth", "setup"))]
    index_results = index_job.result() if index_job else []
    if fallback:
        index_results.extend(indexed_search(fallback, terms, request.limit))
    lookup = {r["source"]: r for r in direct_results + index_results}
    # Preserve a direct public API failure if the web index has no real links.
    # This prevents a search quota failure from masking a platform restriction.
    bili_direct = next((r for r in direct_results if r["source"] == "bilibili"), None)
    if bili_direct and "bilibili" in fallback and not lookup["bilibili"].get("items"):
        lookup["bilibili"] = {**bili_direct, "index_url": google_link("bilibili", terms["zh"])}
    elif bili_direct and "bilibili" in fallback:
        lookup["bilibili"]["message"] = bili_direct["message"] + " " + lookup["bilibili"]["message"]
    results = [lookup[source] for source in selected]
    return {"query": request.query, "keywords": terms, "searched_at": datetime.now(timezone.utc).isoformat(), "results": results}
