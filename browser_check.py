from pathlib import Path
import os
from playwright.sync_api import sync_playwright

root = "http://127.0.0.1:" + os.getenv("PORT", "5128")
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", headless=True)
    for width, height in [(1440, 1000), (768, 1024), (390, 844), (320, 700)]:
        ctx = browser.new_context(
            viewport={"width": width, "height": height},
            permissions=["geolocation"],
            geolocation={"latitude": 12.9352, "longitude": 77.6245},
        )
        page = ctx.new_page()
        problems = []
        page.on("pageerror", lambda err: problems.append(str(err)))
        for route in [
            "/",
            "/explore",
            "/compare",
            "/pg/1",
            "/trust",
            "/login",
            "/register",
        ]:
            res = page.goto(root + route)
            assert res.status == 200, (route, res.status)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                width,
                route,
                "overflow",
            )
            assert page.locator("img").evaluate_all(
                "(els)=>els.every(e=>!e.complete||e.naturalWidth>0)"
            ), (width, route, "broken image")
        page.goto(root)
        page.get_by_role("button", name="Featured PGs").click()
        assert page.locator("#featured .pgcard:visible").count() == 2
        page.get_by_role("button", name="Top Trust Scores").click()
        page.get_by_role("textbox", name="City, locality or PG name").fill("Peenya")
        page.get_by_role("button", name="Search PGs").click()
        assert page.locator(".pgcard").count() == 1
        page.goto(root + "/explore")
        page.get_by_role("button", name="Use my location").click()
        page.wait_for_url("**/explore?**lat=**")
        assert page.locator(".pgcard").first.locator("h3").inner_text() == "Aster House"
        for role in ["owner", "student", "admin"]:
            page.goto(root + "/login")
            page.get_by_label("Email", exact=True).fill(role + "@nestly.example")
            page.get_by_label("Password", exact=True).fill((Path(os.environ.get("NESTLY_DATA_DIR") or Path(__file__).parent/"instance")/"preview.key").read_text().strip())
            page.get_by_role("button", name="Log in", exact=True).click()
            assert page.url.endswith("/dashboard"), (width, role, page.url)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                width,
                role,
                "overflow",
            )
            page.get_by_role("button", name="Log out").click()
        assert not problems, problems
        print(width, "public routes, tabs, geolocation, all three role dashboards OK")
        ctx.close()
    browser.close()
