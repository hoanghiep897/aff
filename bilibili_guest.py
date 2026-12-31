"""Read Bilibili public search metadata using its WBI query format.

Search protocol and field mapping adapted from MyDouyin's internal/bili/client.go
and wbi.go (Apache-2.0; Copyright 2026 margbug01). No login, device emulation, cookies, or challenge solving.
"""
from hashlib import md5
from html import unescape
from pathlib import PurePosixPath
import json
import re
from threading import Lock
from time import monotonic, time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

from providers import safe_url, search_link, number

BASE = "https://api.bilibili.com"
PERMUTATION = (46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35,
               27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13)
KEY_LOCK = Lock()
KEY_CACHE = ("", 0.0)


def get_json(path, params=None):
    url = BASE + path + ("?" + urlencode(params, quote_via=quote) if params else "")
    req = Request(url, headers={
        "Accept": "application/json",
        "User-Agent": "AFF Video Research/1.0",
        "Referer": "https://search.bilibili.com/",
    })
    with urlopen(req, timeout=8) as response:
        value = json.loads(response.read(1_000_000))
    if not isinstance(value, dict):
        raise ValueError("Invalid API response")
    return value


def mixin_key(img_url, sub_url):
    stems = []
    for url in (img_url, sub_url):
        if not isinstance(url, str):
            raise ValueError("Missing WBI public key")
        stem = PurePosixPath(urlparse(url).path).stem
        if not re.fullmatch(r"[A-Za-z0-9]{32}", stem):
            raise ValueError("Invalid WBI public key")
        stems.append(stem)
    original = "".join(stems)
    return "".join(original[i] for i in PERMUTATION)


def public_key():
    global KEY_CACHE
    with KEY_LOCK:
        if KEY_CACHE[1] > monotonic():
            return KEY_CACHE[0]
        nav = get_json("/x/web-interface/nav")
        if nav.get("code") not in (0, -101):
            return None, nav.get("code")
        keys = (nav.get("data") or {}).get("wbi_img") or {}
        key = mixin_key(keys.get("img_url"), keys.get("sub_url"))
        KEY_CACHE = (key, monotonic() + 3600)
        return key


def signed_params(params, key, timestamp):
    clean = {k: str(v).translate(str.maketrans("", "", "!'()*")) for k, v in params.items()}
    clean["wts"] = str(timestamp)
    ordered = dict(sorted(clean.items()))
    query = urlencode(ordered, quote_via=quote)
    ordered["w_rid"] = md5((query + key).encode("utf-8"), usedforsecurity=False).hexdigest()
    return ordered


def metric(value):
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 15:
        value = int(value)
    return number(value)


def duration(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{1,4}(?::\d{1,2}){1,2}", value):
        return None
    total = 0
    for n in value.split(":"):
        total = total * 60 + int(n)
    return total


def normalize(rows, limit):
    items, seen = [], set()
    for item in rows:
        if not isinstance(item, dict):
            continue
        bvid = item.get("bvid")
        if not isinstance(bvid, str) or not re.fullmatch(r"BV[A-Za-z0-9]{10}", bvid) or bvid in seen:
            continue
        seen.add(bvid)
        pic = item.get("pic")
        if isinstance(pic, str) and pic.startswith("//"):
            pic = "https:" + pic
        title = item.get("title")
        title = unescape(re.sub(r"<[^>]*>", "", title))[:1000] if isinstance(title, str) else ""
        author = item.get("author")
        items.append({"id": "bilibili:" + bvid, "source": "bilibili", "kind": "video",
                      "url": "https://www.bilibili.com/video/" + bvid + "/",
                      "title": title or "Video Bilibili",
                      "author": author[:200] if isinstance(author, str) else "",
                      "cover": safe_url(pic, ("hdslb.com", "biliimg.com")),
                      "created_at": metric(item.get("pubdate")),
                      "views": metric(item.get("play")), "likes": metric(item.get("like")),
                      # video_review is danmaku count, NOT comment count.
                      "comments": metric(item.get("review")), "shares": None,
                      "duration": duration(item.get("duration")),
                      "retrieval": "public_api"})
        if len(items) >= limit:
            break
    return items


def search_bilibili(query, limit):
    report = {"source": "bilibili", "query": query, "search_url": search_link("bilibili", query),
              "retrieval": "public_api", "items": []}

    def error(code):
        if code in (-101, -104, 401):
            return dict(report, status="auth", message="Bilibili yêu cầu đăng nhập.")
        if code in (-412, -352, -403, -509, 403, 412, 429):
            return dict(report, status="restricted", message="Bilibili giới hạn truy cập khách hoặc yêu cầu xác minh. Không tự thử lại.")
        return dict(report, status="upstream", message="API công khai Bilibili trả lỗi.")

    try:
        key = public_key()
        if isinstance(key, tuple):
            return error(key[1])
        result = get_json("/x/web-interface/wbi/search/type",
                          signed_params({"search_type": "video", "order": "totalrank",
                                         "keyword": query, "page": 1}, key, int(time())))
        if result.get("code") != 0:
            return error(result.get("code"))
        data = result.get("data")
        if isinstance(data, dict) and data.get("v_voucher"):
            return error(-352)
        if not isinstance(data, dict) or not isinstance(data.get("result"), list):
            return dict(report, status="upstream", message="Định dạng dữ liệu Bilibili chưa được hỗ trợ.")
        items = normalize(data["result"], limit)
        return dict(report, status="ok" if items else "empty", items=items,
                    message="Bilibili · API công khai, không cần đăng nhập." if items else "Không có video phù hợp.")
    except HTTPError as exc:
        return error(exc.code)
    except (URLError, OSError):
        return dict(report, status="network", message="Không kết nối được API Bilibili.")
    except (ValueError, TypeError, AttributeError):
        return dict(report, status="upstream", message="Không đọc được dữ liệu API công khai Bilibili.")
