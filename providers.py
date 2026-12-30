"""Public post metadata only. No media downloading or authentication bypass."""
import json
import os
import shutil
import subprocess
from pathlib import Path
from urllib.parse import quote, urlparse

ROOT = Path(__file__).resolve().parent
SOURCES = {
    "douyin": {"label": "Douyin", "lang": "zh", "hosts": ("douyin.com", "iesdouyin.com"), "video_filter": True},
    "xhs": {"label": "Xiaohongshu", "lang": "zh", "hosts": ("xiaohongshu.com", "xhslink.com"), "video_filter": True},
    "kuaishou": {"label": "Kuaishou", "lang": "zh", "hosts": ("kuaishou.com", "gifshow.com"), "video_filter": False},
    "bilibili": {"label": "Bilibili", "lang": "zh", "hosts": ("bilibili.com", "b23.tv"), "video_filter": True},
    "tiktok": {"label": "TikTok", "lang": "en", "hosts": ("tiktok.com",), "video_filter": False},
    "youtube": {"label": "YouTube", "lang": "en", "hosts": ("youtube.com", "youtu.be"), "video_filter": True},
}
DICTIONARY = {
    "đèn nháy tết": ("春节装饰彩灯串", "Lunar New Year decorative LED string lights"),
    "đèn nhấp nháy tết": ("春节装饰彩灯串", "Lunar New Year decorative LED string lights"),
    "đèn led trang trí tết": ("春节LED装饰灯串", "Lunar New Year decorative LED string lights"),
    "đèn nhấp nháy": ("闪烁灯", "flashing lights"),
    "đèn led nhấp nháy": ("LED闪灯", "flashing LED lights"),
    "dây đèn trang trí": ("装饰灯串", "decorative string lights"),
    "đèn dây led": ("LED灯串", "LED string lights"),
    "đồ gia dụng": ("家居好物", "home gadgets"),
    "đồ dùng nhà bếp": ("厨房好物", "kitchen gadgets"),
    "đồ thông minh": ("智能好物", "smart gadgets"),
    "kẹp giữ dây sạc": ("数据线收纳夹", "cable organizer clip"),
    "máy hút bụi mini": ("迷你吸尘器", "mini vacuum cleaner"),
    "đồ dọn nhà": ("清洁神器", "cleaning gadgets"),
    "dụng cụ dọn nhà": ("清洁神器", "cleaning gadgets"),
    "bình xịt dầu": ("喷油壶", "oil spray bottle"),
    "túi nén chân không": ("真空压缩袋", "vacuum storage bags"),
    "đồ trang trí tết": ("春节装饰", "Lunar New Year decorations"),
    "đồ chơi": ("创意玩具", "creative toys"),
    "đồ công nghệ": ("数码好物", "tech gadgets"),
    "phụ kiện điện thoại": ("手机配件", "phone accessories"),
    "đồ làm đẹp": ("美妆好物", "beauty products"),
    "đồ chăm sóc thú cưng": ("宠物用品", "pet supplies"),
    "đồ tiện ích": ("生活好物", "useful everyday gadgets"),
    "sản phẩm viral": ("爆款好物", "viral products"),
    "sản phẩm hot": ("爆款好物", "trending products"),
    "đồ văn phòng": ("办公好物", "office gadgets"),
    "đồ đi du lịch": ("旅行好物", "travel gadgets"),
}

def keywords(query):
    result = DICTIONARY.get(query.strip().casefold())
    return {"zh": result[0] if result else query, "en": result[1] if result else query,
            "translated": bool(result)}

def search_link(source, query):
    q = quote(query, safe="")
    return {
        "douyin": f"https://www.douyin.com/search/{q}",
        "xhs": f"https://www.xiaohongshu.com/search_result?keyword={q}",
        "kuaishou": f"https://www.kuaishou.com/search/video?searchKey={q}",
        "bilibili": f"https://search.bilibili.com/all?keyword={q}",
        "tiktok": f"https://www.tiktok.com/search?q={q}",
        "youtube": f"https://www.youtube.com/results?search_query={q}",
    }[source]

def catbus_path():
    custom = os.environ.get("AFF_CATBUS")
    if custom:
        return shutil.which(custom)
    local = ROOT / ".tools" / "node_modules" / ".bin" / "catbus"
    return str(local) if local.is_file() else shutil.which("catbus")

def safe_url(value, hosts=None):
    if not isinstance(value, str) or not value or any(ord(c) < 32 for c in value):
        return None
    try:
        u = urlparse(value)
        host = u.hostname
        if u.scheme != "https" or not host or u.username or u.password:
            return None
        if hosts and not any(host == h or host.endswith("." + h) for h in hosts):
            return None
        return value
    except ValueError:
        return None

def number(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x < 1e16 else None

def string(x, limit=1000):
    return x[:limit] if isinstance(x, str) else ""

def normalize(source, items):
    results, seen = [], set()
    for item in items:
        if not isinstance(item, dict):
            continue
        media = item.get("media")
        video_media = [m for m in media if isinstance(m, dict) and m.get("type") == "video"] if isinstance(media, list) else []
        if item.get("kind") != "video" and not video_media:
            continue
        url = safe_url(item.get("url"), SOURCES[source]["hosts"])
        if not url or url in seen:
            continue
        seen.add(url)
        stats = item.get("stats") or {}
        author = item.get("author") or {}
        if not isinstance(stats, dict): stats = {}
        if not isinstance(author, dict): author = {}
        title = string(item.get("title")) or string(item.get("text")) or "Video"
        results.append({
            "id": f"{source}:{item.get('id') or url}", "source": source, "url": url,
            "title": title, "author": string(author.get("name"), 200),
            "cover": safe_url(item.get("cover")), "created_at": item.get("created_at") if isinstance(item.get("created_at"), (int, str)) else None,
            "views": number(stats.get("views")), "likes": number(stats.get("likes")),
            "comments": number(stats.get("comments")), "shares": number(stats.get("shares")),
            "duration": number(video_media[0].get("duration")) if video_media else None
        })
    return results

ERRORS = {
    2: ("unsupported", "Tham số hoặc tính năng chưa được CLI hỗ trợ."),
    3: ("auth", "Nền tảng yêu cầu đăng nhập bằng phiên của bạn."),
    4: ("unsupported", "Nguồn hoặc tính năng này chưa được hỗ trợ."),
    5: ("restricted", "Nguồn đang giới hạn truy cập (CAPTCHA hoặc rate limit). Hãy thử mở trang gốc."),
    6: ("network", "Không kết nối được với nguồn."),
    7: ("upstream", "Nguồn trả lỗi. Hãy thử lại sau."),
}

def catbus_search(source, query, limit):
    executable = catbus_path()
    result = {"source": source, "query": query, "search_url": search_link(source, query), "items": []}
    if not executable:
        return dict(result, status="setup", message="Chưa cài Catbus. Xem hướng dẫn cài miễn phí.")
    # Prevent an option-like keyword from being interpreted by argument parser.
    if query.lstrip().startswith("-"):
        return dict(result, status="unsupported", message="Từ khóa không được bắt đầu bằng dấu gạch ngang.")
    args = [executable, source, "item", "search", query, "--limit", str(limit)]
    if SOURCES[source]["video_filter"]:
        args.extend(["--type", "video"])
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=32, check=False)
    except subprocess.TimeoutExpired:
        return dict(result, status="network", message="Nguồn phản hồi quá lâu.")
    except OSError:
        return dict(result, status="setup", message="Không khởi chạy được Catbus.")
    try:
        data = json.loads(proc.stdout)
        if not isinstance(data, dict):
            raise ValueError()
    except (ValueError, TypeError):
        status, message = ERRORS.get(proc.returncode, ("upstream", "CLI không trả JSON hợp lệ."))
        return dict(result, status=status, message=message)
    if proc.returncode or data.get("ok") is not True:
        if proc.returncode in ERRORS:
            status, message = ERRORS[proc.returncode]
        else:
            error = data.get("error") or {}
            code = str(error.get("code", "") if isinstance(error, dict) else error).lower()
            if any(k in code for k in ("auth", "login", "cookie")):
                status, message = ERRORS[3]
            elif any(k in code for k in ("captcha", "risk", "rate", "blocked")):
                status, message = ERRORS[5]
            else:
                status, message = ERRORS.get(proc.returncode, ("upstream", "Nguồn trả lỗi."))
        return dict(result, status=status, message=message)
    raw = data.get("data")
    if not isinstance(raw, list):
        return dict(result, status="upstream", message="Định dạng dữ liệu nguồn đã thay đổi.")
    items = normalize(source, raw)[:limit]
    return dict(result, status="ok" if items else "empty", message="" if items else "Không có video phù hợp.", items=items)
