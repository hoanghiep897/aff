"""Optional frontend smoke test; run the app on port 8117 first.

Uses browser fixtures and intercepts the external iframe. It doesn't play videos.
Requires Playwright and Chromium; the AFF server does not depend on them.
"""
import os
from playwright.sync_api import sync_playwright

BASE = os.getenv("AFF_TEST_URL", "http://127.0.0.1:8117")
BILI_URL = "https://www.bilibili.com/video/BV1rgcgzJEm7/"
YT_URL = "https://www.youtube.com/watch?v=abcdefghijk"


def fixture(source, url, title):
    return {"id": source + ":fixture", "source": source, "url": url, "title": title,
            "kind": "video", "author": "Test", "cover": None, "views": 100}


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH", "/usr/bin/chromium"),
                                    headless=True, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        errors, embeds = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("**/api/keywords?**", lambda route: route.fulfill(json={
            "zh": "春节灯串", "en": "string lights", "translated": True,
            "providers": {"zh": "dictionary", "en": "dictionary"}}))
        page.route("**/api/search", lambda route: route.fulfill(json={"results": [
            {"source": "bilibili", "status": "ok", "items": [fixture("bilibili", BILI_URL, "Bilibili fixture")], "search_url": "https://search.bilibili.com/all"},
            {"source": "youtube", "status": "ok", "items": [fixture("youtube", YT_URL, "YouTube fixture")], "search_url": "https://www.youtube.com/results"},
        ]}))
        def intercept(route):
            embeds.append(route.request.url)
            route.fulfill(status=200, content_type="text/html", body="<html><body>Player test fixture</body></html>")
        page.route("https://player.bilibili.com/**", intercept)
        page.route("https://www.youtube.com/embed/**", intercept)
        page.goto(BASE)
        page.locator("#query").fill("đèn nháy tết")
        page.locator("#zh").fill("春节灯串")
        page.locator("#en").fill("string lights")
        page.locator("#submit").click()
        page.locator(".thumb-play").first.wait_for()
        assert page.locator(".thumb-play").count() == 2
        assert page.locator("iframe").count() == 0, "No player should load before clicking"
        page.locator(".thumb-play").first.click()
        page.locator(".video.is-playing .inline-player-frame iframe").wait_for()
        assert page.locator(".video.is-playing .video-bottom a").get_attribute("href") == BILI_URL
        assert "autoplay=0" in page.locator(".inline-player-frame iframe").get_attribute("src")
        assert page.locator(".video.is-playing h3").inner_text() == "Bilibili fixture"
        assert page.locator("dialog").count() == 0
        assert not page.locator("body").evaluate("(body) => getComputedStyle(body).overflow === 'hidden'")
        assert page.locator(".video").count() == 2
        # Selecting another video tears down the previous iframe.
        page.locator(".thumb-play").last.click()
        page.locator(".video.is-playing iframe").wait_for()
        assert page.locator("iframe").count() == 1
        assert page.locator(".inline-player-frame iframe").get_attribute("src").startswith("https://www.youtube.com/embed/")
        assert page.locator(".video.is-playing h3").inner_text() == "YouTube fixture"
        page.locator(".inline-player-close").click()
        assert page.locator("iframe").count() == 0
        assert page.locator(".thumb-play").count() == 2
        page.set_viewport_size({"width": 390, "height": 844})
        page.locator(".thumb-play").first.click()
        box = page.locator(".video.is-playing").bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= 390
        page.locator(".inline-player-close").click()
        assert page.locator("iframe").count() == 0
        assert not errors, errors
        assert embeds, "The iframe navigated on demand"
        browser.close()
    print("Player UI desktop/mobile smoke tests passed.")


if __name__ == "__main__":
    run()
