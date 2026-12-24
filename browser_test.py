import sys, threading, os

sys.path.insert(0, ".")
from app import app
from werkzeug.serving import make_server

server = make_server("127.0.0.1", 5050, app)
threading.Thread(target=server.serve_forever, daemon=True).start()
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch(
        headless=True, executable_path=os.getenv("BROWSER_PATH"), args=["--disable-gpu"]
    )
    for width in [1360, 360]:
        page = b.new_page(viewport={"width": width, "height": 900})
        for path in [
            "/demo",
            "/search",
            "/reformulation",
            "/compression",
            "/",
            "/evaluation",
            "/index",
            "/?q=covid&mode=Boolean",
            "/evaluation?topic=39",
            "/evaluation?group=extra&topic=7",
            "/evaluation?version=v2",
            "/?q=coronavirus+transmission&expand=on&method=v3",
            "/index?phrase=covid+vaccine",
            "/index?phrase=the",
            "/evaluation?topic=38",
        ]:
            assert page.goto("http://127.0.0.1:5050" + path).ok, path
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                width,
                path,
            )
            if "group=extra" in path or "method=v3" in path:
                label = "extra" if "group=extra" in path else "results"
                page.screenshot(path=f"evidence/{label}-{width}.png", full_page=True)
            if path in ("/demo", "/evaluation", "/index", "/compression", "/search", "/reformulation"):
                page.screenshot(path=f"evidence/{path[1:]}-{width}.png", full_page=True)
            if path == "/":
                page.screenshot(path=f"evidence/test-{width}.png")
        page.goto("http://127.0.0.1:5050/")
        assert page.locator(".launch a").count() == 5
        page.click('.launch a[href="/compression"]')
        assert "Restored index matches" in page.inner_text("body")
        page.click('.tabs a[href="/reformulation"]')
        assert "cells, igg" in page.inner_text("body")
        assert page.locator(".run .hit").count() == 10
        page.select_option('select[name="method"]', "v2")
        page.fill("#rq", "coronavirus transmission")
        page.click("button")
        assert "Added terms · spread" in page.inner_text("body")
        page.click('.tabs a[href="/search"]')
        for mode, q, expected in [
            ("Exact phrase", '"immune response"', "29 results"),
            ("Proximity", "covid NEAR/3 vaccine", "2 results"),
            ("Boolean", "covid AND vaccine", "21 results"),
            ("Ranked", "coronavirus transmission", "Added terms"),
            ("Exact phrase", '"bad', "double quotes"),
            ("Keyword", "zzunseen", "No matches"),
            ("Keyword", "", "Enter a search query"),
        ]:
            page.select_option("#mode", label=mode)
            page.fill("#q", q)
            if mode == "Ranked":
                page.check("[name=expand]")
            page.click("button")
            page.wait_for_load_state()
            assert expected in page.inner_text("body"), page.inner_text("body")[:450]
        page.goto("http://127.0.0.1:5050/index")
        page.fill("#phrase", "covid vaccine")
        page.click("text=Trace phrase")
        page.wait_for_selector("text=0 matches · identical after reload")
        page.fill("[name=terms]", "the")
        page.click("text=Compare tokens")
        page.wait_for_selector("text=No searchable terms")
        page.goto("http://127.0.0.1:5050/demo")
        page.locator(".roster a").first.click()
        page.wait_for_selector("#speaker:visible")
        page.goto("http://127.0.0.1:5050/evaluation?group=extra&topic=7")
        page.select_option("[name=topic]", "26")
        page.click(".topicpicker button")
        page.wait_for_selector("h3:has-text('initial symptoms')", timeout=5000)
        assert "محمد بهجت" in page.inner_text("#speaker")
        assert "2 → 3" in page.inner_text("body")
        page.click("#speaker a")
        page.click("text=Exit presentation mode")
        assert not page.is_visible("#speaker")
        print(width, "PASS")
