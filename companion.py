"""Local, authenticated companion for the AFF web app.
Only reads public post metadata using the user's own Catbus session.
Run with python -m companion; listens solely on loopback.
"""
from threading import Lock
from secrets import token_urlsafe, compare_digest

from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import SearchRequest, POOL, cached_search
from providers import SOURCES, catbus_path

ORIGINS = (
    "https://aff-eta-cyan.vercel.app",
    "https://aff-hoanghiep0809-4303.vercel.app",
)
SUPPORTED = tuple(source for source in SOURCES if source != "youtube")
PORT = 8766

def create_companion(token: str):
    if not token or len(token) < 24:
        raise ValueError("Use a random pairing token, at least 24 characters.")
    api = FastAPI(title="AFF local companion", docs_url=None, redoc_url=None, openapi_url=None)
    api.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    api.add_middleware(CORSMiddleware, allow_origins=list(ORIGINS),
                       allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])
    busy = Lock()

    def authenticate(request: Request):
        # Browser requests must come from the explicit app origins, even if they
        # would otherwise pass CORS. No cookie, redirect, or query-string tokens.
        origin = request.headers.get("origin")
        if origin not in ORIGINS:
            raise HTTPException(status_code=403, detail="Origin not allowed")
        supplied = request.headers.get("authorization", "")
        if not compare_digest(supplied.encode(), ("Bearer " + token).encode()):
            raise HTTPException(status_code=401, detail="Pairing code invalid")

    @api.get("/v1/status", dependencies=[Depends(authenticate)])
    def status():
        return {"connected": True, "catbus_installed": bool(catbus_path()), "sources": SUPPORTED, "version": 1}

    @api.post("/v1/search", dependencies=[Depends(authenticate)])
    def search(request: SearchRequest):
        selected = list(dict.fromkeys(request.sources))
        if any(source not in SUPPORTED for source in selected):
            raise HTTPException(status_code=400, detail="Unsupported local source")
        if not busy.acquire(blocking=False):
            raise HTTPException(status_code=429, detail="A search is in progress")
        try:
            terms = {"zh": request.zh or request.query, "en": request.en or request.query}
            jobs = [POOL.submit(cached_search, source, terms[SOURCES[source]["lang"]], request.limit)
                    for source in selected]
            return {"results": [job.result() for job in jobs]}
        finally:
            busy.release()

    return api

def main():
    import uvicorn
    token = token_urlsafe(24)
    print("\nAFF companion — chỉ chạy trên máy này")
    print("1. Mở https://aff-eta-cyan.vercel.app")
    print("2. Bấm Kết nối nguồn khác và nhập mã sau:")
    print(f"   {token}\n")
    print("Giữ terminal này mở. Mã đổi mỗi lần khởi động; không gửi mã cho người khác.", flush=True)
    uvicorn.run(create_companion(token), host="127.0.0.1", port=PORT, access_log=False)

if __name__ == "__main__":
    main()
