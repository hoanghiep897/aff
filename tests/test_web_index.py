import unittest
from unittest.mock import patch
from web_index import normalize_index, indexed_search, CACHE
from app import search, SearchRequest

class IndexTests(unittest.TestCase):
    def test_real_url_patterns_and_unverified_notes(self):
        data=[
          {"url":"https://www.douyin.com/video/123456789","title":"Example"},
          {"url":"https://www.douyin.com/video/123456789?tracking=1","title":"Duplicate"},
          {"url":"https://www.douyin.com/search/abc","title":"Not a video"},
          {"url":"https://douyin.com.evil.example/video/123456789","title":"Wrong host"},
          {"url":"https://www.xiaohongshu.com/explore/abcdef123456abcdef123456","title":"Post"},
          {"url":"https://www.bilibili.com/video/BV11Y4111777/","title":"Video"},
          {"url":"https://www.tiktok.com/@user/video/123456789","title":"Video"},
          {"url":"https://www.kuaishou.com/short-video/abC1234","title":"Video"},
        ]
        got=normalize_index(data,["douyin","xhs","bilibili","tiktok","kuaishou"],5)
        self.assertEqual(len(got["douyin"]),1)
        self.assertEqual(got["xhs"][0]["kind"],"unverified_post")
        self.assertEqual(got["bilibili"][0]["kind"],"video")
        self.assertTrue(all(len(got[s]) for s in got))
        self.assertIsNone(got["douyin"][0]["likes"])

    def test_group_and_rate_limit_fallback(self):
        CACHE.clear()
        with patch("web_index.tavily",return_value=("restricted",[])) as provider:
            results=indexed_search(["douyin","xhs","tiktok"],{"zh":"灯串","en":"string lights"},5)
            self.assertEqual(provider.call_count,2)
            self.assertTrue(all(r["status"]=="restricted" and not r["items"] and r["index_url"].startswith("https://www.google.com/search?") for r in results))

    def test_serverless_route(self):
        def fake(sources, terms, limit):
            return [{"source":s,"status":"ok","items":[],"query":terms["zh"]} for s in sources]
        with patch("app.catbus_path",return_value=None),patch("app.indexed_search",side_effect=fake),patch("app.cached_search",return_value={"source":"youtube","status":"ok","items":[],"query":"Lunar New Year decorative LED string lights"}):
            result=search(SearchRequest(query="đèn nháy tết",sources=["youtube","douyin","xhs"]))
            self.assertEqual([r["source"] for r in result["results"]],["youtube","douyin","xhs"])
            self.assertEqual(result["keywords"]["zh"],"春节装饰彩灯串")
