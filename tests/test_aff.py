import json
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from providers import keywords, normalize, catbus_search, search_link
from youtube import parse_search, views
from app import SearchRequest, search
from translation import translate_keywords, memory_translate, CACHE, clean
from pydantic import ValidationError

class Tests(unittest.TestCase):
    def test_keywords(self):
        self.assertEqual(keywords("Đồ gia dụng")["zh"], "家居好物")
        self.assertFalse(keywords("unknown phrase")["translated"])
    def test_online_translation(self):
        CACHE.clear()
        with patch("translation.azure_translate",return_value={}), patch("translation.memory_translate",side_effect=lambda q,t: ("收纳篮" if t=="zh" else "storage basket","mymemory")) as mocked:
            result=translate_keywords("giỏ xếp đồ thử nghiệm")
            self.assertEqual(result["zh"],"收纳篮")
            self.assertEqual(result["en"],"storage basket")
            self.assertTrue(result["translated"])
            self.assertEqual(mocked.call_count,2)
            self.assertEqual(translate_keywords("giỏ xếp đồ thử nghiệm",offline=True)["en"],"storage basket")
            self.assertEqual(mocked.call_count,2)
        CACHE.clear()

    def test_failed_translation_and_dictionary(self):
        with patch("translation.azure_translate",return_value={}), patch("translation.memory_translate",return_value=("","quota")):
            self.assertFalse(translate_keywords("thử từ khóa khác")["translated"])
            self.assertEqual(translate_keywords("thử từ khóa khác")["zh"],"")
        result=translate_keywords("đèn nhấp nháy",offline=True)
        self.assertEqual(result["zh"],"闪烁灯")
        self.assertEqual(result["en"],"flashing lights")
        self.assertFalse(clean("MYMEMORY WARNING: QUOTA EXCEEDED","en","đèn"))

    def test_normalization(self):
        entry = {"id":"1", "kind":"video","title":"Example","url":"https://www.douyin.com/video/1","stats":{"likes":0}}
        found = normalize("douyin", [entry,entry,{"kind":"image","url":"https://www.douyin.com/note/2"},dict(entry,url="https://evil.example/video/1")])
        self.assertEqual(len(found),1)
        self.assertEqual(found[0]["likes"],0)
        self.assertIsNone(found[0]["views"])
    def test_auth_and_links(self):
        with patch("providers.catbus_path",return_value="catbus"), patch("providers.subprocess.run",return_value=SimpleNamespace(returncode=3,stdout='{"ok":false,"error":{"code":"AUTH_REQUIRED"}}')):
            r=catbus_search("douyin","厨房好物",4)
            self.assertEqual(r["status"],"auth")
            self.assertEqual(r["items"],[])
            self.assertTrue(r["search_url"].startswith("https://www.douyin.com/search/"))
    def test_no_option_injection(self):
        with self.assertRaises(ValidationError):
            SearchRequest(query=" --all ",sources=["douyin"])
    def test_video_html(self):
        mock = {"contents":{"results":[{"videoRenderer":{"videoId":"abcdefghijk","title":{"runs":[{"text":"Example"}]},"viewCountText":{"simpleText":"1,234 views"}}},{"shortsLockupViewModel":{"onTap":{"innertubeCommand":{"reelWatchEndpoint":{"videoId":"12345678901"}}},"overlayMetadata":{"primaryText":{"content":"Short"},"secondRow":{"metadataParts":[{"text":{"content":"1.2M views · 1 month ago"}}]}}}}]}}
        items = parse_search("var ytInitialData = "+json.dumps(mock)+";",5)
        self.assertEqual(len(items),2)
        self.assertEqual(items[0]["views"],1234)
        self.assertEqual(items[1]["views"],1200000)
        self.assertTrue(items[1]["views_estimated"])
        self.assertEqual(items[1]["date_label"],"1 month ago")
        self.assertEqual(views("13 Tr lượt xem"),(13000000,True))
    def test_search_routing(self):
        def fake(source, query, limit):
            return {"source":source,"query":query,"items":[],"status":"empty","search_url":search_link(source,query)}
        with patch("app.catbus_path",return_value="/catbus"), patch("app.cached_search",side_effect=fake):
            result=search(SearchRequest(query="đồ gia dụng",sources=["douyin","youtube","douyin"]))
            self.assertEqual([x["query"] for x in result["results"]],["家居好物","home gadgets"])

if __name__=="__main__":
    unittest.main()
