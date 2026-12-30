"""Account-free discovery of public, indexed original post links.
Does not log in to platforms, fetch their video content, or invent video metrics.
"""
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

from providers import SOURCES, safe_url, search_link

DOMAINS = {
    "douyin": "douyin.com",
    "xhs": "xiaohongshu.com",
    "kuaishou": "kuaishou.com",
    "bilibili": "bilibili.com",
    "tiktok": "tiktok.com",
}
POST_PATHS = {
    "douyin": re.compile(r"^/video/(\d+)/?$"),
    "xhs": re.compile(r"^/(?:explore|discovery/item)/([a-fA-F0-9]{24})/?$"),
    "kuaishou": re.compile(r"^/(?:short-video|fw/photo|photo)/([A-Za-z0-9_-]{5,})/?$"),
    "bilibili": re.compile(r"^/video/((?:BV[A-Za-z0-9]+|av\d+))/?$"),
    "tiktok": re.compile(r"^/@[^/]+/video/(\d+)/?$"),
}
INDEX_POOL = ThreadPoolExecutor(max_workers=2)
LOCK = Lock()
REQUEST_LOCK = Lock()
CACHE = {}
BLOCKED_UNTIL = 0.0

def google_link(source, query):
    return "https://www.google.com/search?q=" + quote(f"site:{DOMAINS[source]} {query} " + ("video" if source == "tiktok" else "视频"), safe="")

def report(source, query, status, message, items=None):
    return {"source":source,"query":query,"status":status,"message":message,"items":items or [],
            "search_url":search_link(source, query),"index_url":google_link(source, query),
            "retrieval":"web_index"}

def identify(raw_url, sources):
    for source in sources:
        url = safe_url(raw_url,(DOMAINS[source],))
        if not url:
            continue
        parsed = urlparse(url)
        match = POST_PATHS[source].fullmatch(parsed.path)
        if match:
            return source, match[1], url
    return None

def normalize_index(raw, sources, limit):
    grouped = {s: [] for s in sources}
    seen = set()
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        identity = identify(entry.get("url"), sources)
        if not identity:
            continue
        source, item_id, url = identity
        uid = f"{source}:{item_id}"
        if uid in seen or len(grouped[source]) >= limit:
            continue
        seen.add(uid)
        title = entry.get("title")
        title = title.strip()[:1000] if isinstance(title,str) and title.strip() else "Bài đăng trên " + SOURCES[source]["label"]
        # XHS note URLs do not establish whether the post is a video.
        kind = "unverified_post" if source == "xhs" else "video"
        date = entry.get("published_date")
        if not isinstance(date, str) or len(date) > 80:
            date = None
        grouped[source].append({"source":source,"id":uid,"url":url,"title":title,"cover":None,
            "author":"","created_at":date,"views":None,"likes":None,"comments":None,"shares":None,
            "duration":None,"retrieval":"web_index","kind":kind})
    return grouped

def tavily(query, sources, limit):
    """Return (status, items). Group sources using one bounded, basic search."""
    global BLOCKED_UNTIL
    if os.getenv("AFF_WEB_INDEX_DISABLED") == "1":
        return "setup", []
    key = os.getenv("AFF_TAVILY_API_KEY")
    # Serialize requests to avoid bursting against anonymous shared-IP limits.
    with REQUEST_LOCK:
        if monotonic() < BLOCKED_UNTIL:
            return "restricted", []
        domains = [DOMAINS[s] for s in sources]
        # Domains are restricted by Tavily and revalidated by our URL parser.
        search_query = query + (" video" if sources == ["tiktok"] else " 视频")
        body = {"query":search_query,"search_depth":"basic","max_results":min(20, max(5,limit*len(sources)+3)),
                "include_domains":domains,"include_answer":False,"include_raw_content":False,"include_images":False}
        headers = {"Content-Type":"application/json","Accept":"application/json"}
        if key:
            headers["Authorization"] = "Bearer " + key
        else:
            headers["X-Tavily-Access-Mode"] = "keyless"
        try:
            req = Request("https://api.tavily.com/search",data=json.dumps(body).encode("utf-8"),headers=headers,method="POST")
            with urlopen(req,timeout=12) as response:
                data = json.loads(response.read(800_000))
            items = data.get("results")
            if not isinstance(items,list):
                return "upstream",[]
            return "ok",items
        except HTTPError as exc:
            if exc.code in (429, 432):
                try:
                    seconds = int(exc.headers.get("Retry-After","60"))
                except (ValueError,AttributeError):
                    seconds=60
                BLOCKED_UNTIL=monotonic()+min(max(seconds,60),900)
                return "restricted",[]
            if exc.code in (401, 403):
                return "setup",[]
            return "upstream",[]
        except (URLError,OSError,ValueError,TypeError,AttributeError):
            return "network",[]

def group_search(query, sources, limit):
    key=(query.casefold(),tuple(sources),limit)
    with LOCK:
        found=CACHE.get(key)
        if found and found[0]>monotonic():
            return [{**r,"cached":True} for r in found[1]]
    state,raw=tavily(query,sources,limit)
    by_source=normalize_index(raw,sources,limit)
    results=[]
    for source in sources:
        items=by_source[source]
        if state=="ok":
            msg=("Kết quả từ chỉ mục web công khai; không phải danh sách đầy đủ của nền tảng. "
                 + ("Loại bài đăng cần kiểm tra." if source=="xhs" else "Số liệu tương tác chưa có."))
            if not items:
                msg="Chưa tìm thấy link bài đăng phù hợp trong chỉ mục. Thử chọn riêng nguồn này hoặc mở Google."
            results.append(report(source,query,"ok" if items else "empty",msg,items))
        else:
            message={
              "restricted":"Hạn mức tìm kiếm không tài khoản tạm hết. Chờ rồi thử lại, hoặc mở Google.",
              "setup":"Chỉ mục web chưa hoạt động; có thể cấu hình API key Tavily miễn phí.",
              "network":"Không kết nối được công cụ tìm kiếm web.",
            }.get(state,"Công cụ tìm kiếm web trả lỗi.")
            results.append(report(source,query,state,message))
    if state=="ok":
        with LOCK:
            CACHE[key]=(monotonic()+600,results)
            while len(CACHE)>128:
                del CACHE[next(iter(CACHE))]
    return results

def indexed_search(sources, terms, limit):
    # One request per language group; select an individual source for greater coverage.
    groups=[([s for s in sources if SOURCES[s]["lang"]==lang],terms[lang]) for lang in ("zh","en")]
    jobs=[INDEX_POOL.submit(group_search,q,group,limit) for group,q in groups if group]
    return [r for job in jobs for r in job.result()]
