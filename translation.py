"""Keyword translation with a free, documented API and optional Azure Translator.
No paid service is enabled by default; never expose credentials to the client.
"""
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from threading import Lock
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import json
import os
import re

from providers import DICTIONARY

TARGETS = ("zh", "en")
LANGUAGES = {"zh": "zh-CN", "en": "en"}
AZURE_LANGUAGES = {"zh": "zh-Hans", "en": "en"}
CACHE: dict = {}
LOCK = Lock()
POOL = ThreadPoolExecutor(max_workers=4)
QUOTA_UNTIL = 0.0

def clean(text, target, original):
    if not isinstance(text, str):
        return ""
    text = " ".join(unescape(text).split()).strip()
    if not text or len(text) > 120 or text.startswith("-"):
        return ""
    if re.search(r"MYMEMORY WARNING|INVALID LANGUAGE|NO QUERY SPECIFIED|QUOTA EXCEEDED", text, re.I):
        return ""
    if target == "zh" and not re.search(r"[\u3400-\u9fff]", text):
        return ""
    if target == "en" and text.casefold() == original.casefold() and not original.isascii():
        return ""
    return text

def read_json(request, timeout=5):
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read(256_000))

def memory_translate(query, target):
    global QUOTA_UNTIL
    with LOCK:
        if monotonic() < QUOTA_UNTIL:
            return "", "quota"
    params = {"q": query, "langpair": "vi|" + LANGUAGES[target], "mt": "1"}
    # Optional contact email is set privately in the deployment environment.
    if os.getenv("AFF_MYMEMORY_EMAIL"):
        params["de"] = os.environ["AFF_MYMEMORY_EMAIL"]
    url = "https://api.mymemory.translated.net/get?" + urlencode(params)
    try:
        data = read_json(Request(url, headers={"Accept":"application/json","User-Agent":"AFF-Video-Research/0.2"}))
        if str(data.get("responseStatus")) == "429" or data.get("quotaFinished") is True:
            with LOCK:
                QUOTA_UNTIL = monotonic() + 900
            return "", "quota"
        if str(data.get("responseStatus")) != "200":
            return "", "unavailable"
        text = clean(data.get("responseData", {}).get("translatedText"), target, query)
        return (text, "mymemory") if text else ("", "unavailable")
    except HTTPError as exc:
        if exc.code == 429:
            with LOCK:
                QUOTA_UNTIL = monotonic() + 900
            return "", "quota"
        return "", "unavailable"
    except (URLError, OSError, ValueError, TypeError, AttributeError):
        return "", "unavailable"

def azure_translate(query, targets):
    key = os.getenv("AFF_AZURE_TRANSLATOR_KEY")
    if not key or not targets:
        return {}
    params = [("api-version","3.0"),("from","vi")] + [("to", AZURE_LANGUAGES[t]) for t in targets]
    headers = {"Content-Type":"application/json", "Ocp-Apim-Subscription-Key": key}
    region = os.getenv("AFF_AZURE_TRANSLATOR_REGION")
    if region:
        headers["Ocp-Apim-Subscription-Region"] = region
    try:
        data = read_json(Request("https://api.cognitive.microsofttranslator.com/translate?" + urlencode(params),
                                data=json.dumps([{"Text": query}]).encode(), headers=headers, method="POST"), timeout=6)
        lookup = {v["to"]:v["text"] for v in data[0]["translations"]}
        return {target: clean(lookup.get(AZURE_LANGUAGES[target]), target, query) for target in targets}
    except (URLError, OSError, ValueError, TypeError, KeyError, IndexError, AttributeError):
        return {}

def translate_keywords(query, targets=TARGETS, offline=False):
    query = " ".join(query.strip().split())[:120]
    wanted = tuple(t for t in TARGETS if t in targets)
    result = {"zh":"", "en":"", "providers":{}, "translated":False}
    if not query or query.startswith("-"):
        return result
    entry = DICTIONARY.get(query.casefold())
    if entry:
        for target in wanted:
            result[target] = entry[TARGETS.index(target)]
            result["providers"][target] = "dictionary"
    pending = [target for target in wanted if not result[target]]
    now = monotonic()
    with LOCK:
        for target in pending[:]:
            cached = CACHE.get((query.casefold(), target))
            if cached and cached[0] > now:
                result[target], result["providers"][target] = cached[1:]
                pending.remove(target)
    if pending and not offline:
        azure = azure_translate(query, pending)
        for target in pending[:]:
            if azure.get(target):
                result[target] = azure[target]
                result["providers"][target] = "azure"
                pending.remove(target)
        futures = {target: POOL.submit(memory_translate, query, target) for target in pending}
        for target, future in futures.items():
            result[target], result["providers"][target] = future.result()
        with LOCK:
            for target in wanted:
                if result[target] and result["providers"].get(target) != "dictionary":
                    CACHE[(query.casefold(), target)] = (monotonic() + 86400, result[target], result["providers"][target])
            while len(CACHE) > 1024:
                del CACHE[next(iter(CACHE))]
    result["translated"] = bool(wanted) and all(result[t] for t in wanted)
    return result
