import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from companion import create_companion, ORIGINS

class CompanionTests(unittest.TestCase):
    def setUp(self):
        self.token = "test-random-token-1234567890"
        self.client = TestClient(create_companion(self.token),base_url="http://127.0.0.1:8766")
        self.headers = {"Origin": ORIGINS[0], "Authorization": "Bearer "+self.token}

    def test_status_and_auth(self):
        with patch("companion.catbus_path", return_value="/catbus"):
            r=self.client.get("/v1/status", headers=self.headers)
        self.assertEqual(r.status_code,200)
        self.assertTrue(r.json()["catbus_installed"])
        self.assertEqual(r.headers["access-control-allow-origin"],ORIGINS[0])
        self.assertEqual(self.client.get("/v1/status",headers={"Origin":ORIGINS[0]}).status_code,401)
        self.assertEqual(self.client.get("/v1/status",headers={**self.headers,"Origin":"https://evil.example"}).status_code,403)
        self.assertEqual(self.client.get("/v1/status",headers={**self.headers,"Host":"evil.example"}).status_code,400)

    def test_search_validated_routing(self):
        def fake(source,query,limit):
            return {"source":source,"query":query,"items":[],"status":"auth"}
        body={"query":"đèn nháy tết","zh":"春节装饰彩灯串","en":"Lunar New Year decorative LED string lights","sources":["douyin","xhs","tiktok"],"limit":5}
        with patch("companion.cached_search", side_effect=fake):
            r=self.client.post("/v1/search",headers=self.headers,json=body)
        self.assertEqual(r.status_code,200)
        self.assertEqual([x["query"] for x in r.json()["results"]],[body["zh"],body["zh"],body["en"]])
        self.assertEqual(self.client.post("/v1/search",headers=self.headers,json={**body,"sources":["youtube"]}).status_code,400)
        self.assertEqual(self.client.post("/v1/search",headers=self.headers,json={**body,"zh":" --all"}).status_code,422)

    def test_cors_preflight(self):
        headers={"Origin":ORIGINS[0],"Access-Control-Request-Method":"POST","Access-Control-Request-Headers":"authorization,content-type"}
        self.assertEqual(self.client.options("/v1/search",headers=headers).status_code,200)
        self.assertEqual(self.client.options("/v1/search",headers={**headers,"Origin":"https://evil.example"}).status_code,400)

if __name__=="__main__":
    unittest.main()
