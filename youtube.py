"""Read video result metadata from YouTube's public search HTML, never media."""
import json
import re
import shutil
import subprocess
from providers import search_link

ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
def label(obj):
    if not isinstance(obj, dict):
        return ""
    return obj.get("simpleText") or obj.get("content") or "".join(
        r.get("text", "") for r in obj.get("runs", []) if isinstance(r, dict))

def views(text):
    # Public search labels can be rounded; mark approximations explicitly.
    match = re.search(r"([\d.,]+)\s*(billion|million|thousand|triệu|nghìn|ngàn|tr|tỷ|[kmbn])?\s*(?:views?|lượt xem)", text.lower().replace("\xa0", " "))
    if not match:
        return None, False
    raw, unit = match.groups()
    try:
        if unit:
            factor = {"k": 1000, "n": 1000, "nghìn": 1000, "ngàn": 1000, "thousand":1000,
                      "m": 1000000, "tr": 1000000, "triệu": 1000000, "million": 1000000,
                      "b": 1000000000, "tỷ": 1000000000, "billion": 1000000000}[unit]
            return round(float(raw.replace(",", ".")) * factor), True
        return int(raw.replace(",", "").replace(".", "")), False
    except ValueError:
        return None, False

def walk(obj):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in ("videoRenderer", "shortsLockupViewModel", "reelItemRenderer") and isinstance(value, dict):
                yield key, value
                continue
            yield from walk(value)
    elif isinstance(obj, list):
        for entry in obj:
            yield from walk(entry)

def parse_search(html, limit):
    m = re.search(r'(?:var\s+ytInitialData|window\["ytInitialData"\])\s*=\s*', html)
    if not m:
        raise ValueError("Search data not present")
    initial = json.JSONDecoder().raw_decode(html[m.end():])[0]
    if not isinstance(initial, dict) or not initial.get("contents"):
        raise ValueError("Invalid search data")
    results, seen = [], set()
    for key, item in walk(initial["contents"]):
        short = key != "videoRenderer"
        if key == "shortsLockupViewModel":
            ep = item.get("onTap", {}).get("innertubeCommand", {}).get("reelWatchEndpoint", {})
            vid = ep.get("videoId")
            title = label(item.get("overlayMetadata", {}).get("primaryText"))
            parts = item.get("overlayMetadata", {}).get("secondRow", {}).get("metadataParts", [])
            info = " ".join(label(p.get("text")) for p in parts if isinstance(p, dict))
            count, approx = views(info)
            age = info.split(" · ", 1)[1] if " · " in info else ""
            author = ""
        else:
            vid = item.get("videoId")
            title = label(item.get("title") or item.get("headline"))
            count, approx = views(label(item.get("viewCountText") or item.get("shortViewCountText")))
            author = label(item.get("ownerText") or item.get("shortBylineText"))
            age = label(item.get("publishedTimeText"))
        if not isinstance(vid, str) or not ID.fullmatch(vid) or vid in seen or not title:
            continue
        seen.add(vid)
        results.append({"id": "youtube:" + vid, "source":"youtube",
                        "url": "https://www.youtube.com/" + ("shorts/" + vid if short else "watch?v=" + vid),
                        "cover": "https://i.ytimg.com/vi/" + vid + "/hqdefault.jpg",
                        "title": title[:1000], "author": author[:200],
                        "created_at": None, "date_label": age[:100],
                        "views": count, "views_estimated": approx, "likes": None, "comments": None,
                        "shares": None, "duration": None})
        if len(results) >= limit:
            break
    return results

def youtube_search(query, limit):
    result = {"source": "youtube", "query": query, "search_url": search_link("youtube", query), "items": []}
    curl = shutil.which("curl")
    if not curl:
        return dict(result, status="setup", message="Cần cài curl để đọc trang tìm kiếm công khai YouTube.")
    try:
        proc = subprocess.run([curl, "-fsSL", "--proto", "=https", "--proto-redir", "=https",
            "--max-time", "20", "--max-filesize", "8388608",
            result["search_url"] + "&hl=en"], capture_output=True, text=True, timeout=24)
        if proc.returncode:
            return dict(result, status="network", message="Không đọc được trang kết quả YouTube. Mở trang gốc để tìm.")
        items = parse_search(proc.stdout, limit)
        if not items:
            return dict(result, status="empty", message="Không tìm thấy video hoặc định dạng trang đã đổi.")
        return dict(result, status="ok", message="", items=items)
    except (subprocess.TimeoutExpired, OSError):
        return dict(result, status="network", message="YouTube không phản hồi.")
    except (ValueError, TypeError, KeyError, AttributeError):
        return dict(result, status="upstream", message="YouTube yêu cầu xác minh hoặc đã đổi định dạng trang.")
