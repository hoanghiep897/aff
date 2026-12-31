import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from bilibili_guest import mixin_key, signed_params, normalize, search_bilibili
from app import cached_search, search, SearchRequest, CACHE, COOLDOWNS

class BilibiliGuestTests(unittest.TestCase):
    def test_public_signing(self):
        key = mixin_key("https://i0.hdslb.com/bfs/abc/" + "a"*32 + ".png",
                        "https://i0.hdslb.com/bfs/abc/" + "b"*32 + ".png")
        signed = signed_params({"keyword":"灯 串","page":1},key,1798680000)
        self.assertEqual(len(key),32)
        self.assertEqual(len(signed["w_rid"]),32)
        self.assertEqual(signed["wts"],"1798680000")
        self.assertEqual(signed["keyword"],"灯 串")

    def test_video_metadata(self):
        row = {"bvid":"BV18g5v6WEdD","title":"<em>灯串</em> &amp; 装饰",
               "pic":"//i0.hdslb.com/photo.jpg","play":125,"video_review":55,
               "review":6,"pubdate":1700000000,"duration":"01:34","author":"Creator"}
        items = normalize([row,row,{"bvid":"invalid"}], 8)
        self.assertEqual(len(items),1)
        self.assertEqual(items[0]["title"],"灯串 & 装饰")
        self.assertEqual(items[0]["comments"],6)
        self.assertEqual(items[0]["duration"],94)
        self.assertIsNone(normalize([dict(row,review=None)],1)[0]["comments"])
        self.assertEqual(items[0]["cover"],"https://i0.hdslb.com/photo.jpg")

    def test_voucher_is_restricted_without_retry(self):
        with patch("bilibili_guest.public_key",return_value="a"*32), patch("bilibili_guest.get_json",return_value={"code":0,"data":{"v_voucher":"challenge"}}) as request:
            report=search_bilibili("灯串",8)
            self.assertEqual(report["status"],"restricted")
            self.assertEqual(request.call_count,1)
            self.assertEqual(report["items"],[])

    def test_http_412(self):
        with patch("bilibili_guest.public_key",side_effect=HTTPError("https://api.bilibili.com",412,"",{},None)):
            self.assertEqual(search_bilibili("灯串",8)["status"],"restricted")

    def test_public_route_without_catbus(self):
        CACHE.clear()
        COOLDOWNS.clear()
        with patch("app.catbus_path",return_value=None), patch("app.search_bilibili",return_value={"source":"bilibili","status":"ok","items":[{"id":"demo"}]}) as req, patch("app.indexed_search") as index:
            result=search(SearchRequest(query="đèn nháy tết",sources=["bilibili"],zh="春节灯串"))
            self.assertEqual(result["results"][0]["status"],"ok")
            req.assert_called_once_with("春节灯串",8)
            index.assert_not_called()
        CACHE.clear()

    def test_fallback_preserves_error(self):
        CACHE.clear()
        COOLDOWNS.clear()
        with patch("app.catbus_path",return_value=None), patch("app.search_bilibili",return_value={"source":"bilibili","status":"restricted","items":[],"message":"Bilibili limited"}), patch("app.indexed_search",return_value=[{"source":"bilibili","status":"restricted","items":[],"message":"Index limited"}]):
            result=search(SearchRequest(query="đèn nháy tết",sources=["bilibili"],zh="春节灯串"))
            self.assertEqual(result["results"][0]["message"],"Bilibili limited")
            self.assertIn("index_url",result["results"][0])
        COOLDOWNS.clear()

if __name__=="__main__":
    unittest.main()
