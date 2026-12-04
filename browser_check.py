from pathlib import Path
import os
from playwright.sync_api import sync_playwright

import tempfile,threading
from werkzeug.serving import make_server
sandbox=tempfile.TemporaryDirectory()
os.environ.pop("DATABASE_URL",None)
os.environ.update(NESTLY_DATA_DIR=sandbox.name,NESTLY_DEMO="1",OPENAI_API_KEY="")
from app import app
server=make_server("127.0.0.1",0,app,threaded=True)
thread=threading.Thread(target=server.serve_forever,daemon=True)
thread.start()
root="http://127.0.0.1:"+str(server.server_port)
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", headless=True)
    for width, height in [(320,800),(360,800),(390,844),(768,1024),(1024,768),(1440,1000),(1920,1080)]:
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
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), (
                width,
                route,
                "overflow",
            )
            assert page.locator("img").evaluate_all(
                "(els)=>els.every(e=>!e.complete||e.naturalWidth>0)"
            ), (width, route, "broken image")
            if route == "/":
                for name in (
                    "Aster House",
                    "The Maple Residence",
                    "Olive Grove PG",
                    "Campus Corner",
                    "Cedar House",
                ):
                    assert page.get_by_role("heading", name=name, exact=True).is_visible(), (
                        width,
                        "missing homepage listing",
                        name,
                    )
        for route in ("/login", "/register"):
            page.goto(root + route)
            box = page.locator(".auth").bounding_box()
            offset = abs(box["x"] + box["width"] / 2 - width / 2)
            assert offset <= 1, (width, route, "not centered", box, offset)
            if width >= 768:
                assert 450 <= box["width"] <= 490, (width, route, "unexpected form width", box)
            email = page.locator(".auth input[type=email]").bounding_box()
            password = page.locator(".auth input[type=password]").bounding_box()
            button = page.locator(".auth button").bounding_box()
            assert abs(email["x"] - password["x"]) <= 1
            assert abs(email["x"] - button["x"]) <= 1
            assert abs(email["width"] - password["width"]) <= 1
            assert abs(email["width"] - button["width"]) <= 1
        page.goto(root + "/compare")
        with page.expect_navigation():
            page.locator("select[name=pg]").select_option("1")
        with page.expect_navigation():
            page.locator("select[name=pg]").select_option("2")
        with page.expect_navigation():
            page.locator("select[name=pg]").select_option("3")
        assert page.locator("select[name=pg]").count() == 0
        assert page.locator("#comparison-data table th[scope=col]").count() == 4
        with page.expect_navigation():
            page.locator("section.value-money select[name=preferred]").select_option("Peenya")
        assert "preferred=Peenya" in page.url
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(width,"populated comparison")
        if width==390:
            import sqlite3
            db = sqlite3.connect(Path(sandbox.name)/"nestly.sqlite3")
            try:
                db.execute("update pgs set rent=9901 where id=1")
                db.commit()
            finally:
                db.close()
            page.locator('#comparison-data').get_by_text("₹9,901",exact=True).wait_for(timeout=15000)
            page.locator('[data-home="Aster House"] button').click()
            assert not page.locator('#comparison-data [data-home="Aster House"]').count()
        page.goto(root)
        assert not page.locator("nav a[href='/trust']").count()
        page.get_by_role("button", name="Featured PGs").click()
        assert page.locator("#featured .pgcard:visible").count() == 2
        page.get_by_role("button", name="Recommended PGs").click()
        page.locator("form.mainsearch input[name=q]").fill("Peenya")
        page.get_by_role("button", name="Search PGs").click()
        assert page.locator(".pgcard").count() == 1
        page.goto(root + "/explore")
        page.locator(".filter-panel summary").click()
        page.locator("[data-locality=Peenya]").click()
        assert page.locator("[name=q]").input_value()=="Peenya"
        page.locator("[name=rent]").fill("7000")
        page.get_by_role("button",name="Apply filters").click()
        assert page.locator(".pgcard").count()==1
        assert "Peenya" in page.locator(".applied").inner_text()
        page.locator(".applied").get_by_role("link",name="Clear all").click()
        assert page.locator(".pgcard").count()==5
        page.get_by_role("button", name="Use my location").click()
        page.wait_for_url("**/explore?**lat=**")
        assert page.locator(".pgcard").first.locator("h3").inner_text() == "Aster House"
        for role in ["owner", "student", "admin"]:
            page.goto(root + "/login")
            page.get_by_label("Email", exact=True).fill(role + "@nestly.example")
            page.get_by_label("Password", exact=True).fill((Path(os.environ.get("NESTLY_DATA_DIR") or Path(__file__).parent/"instance")/"preview.key").read_text().strip())
            page.get_by_role("button", name="Log in", exact=True).click()
            assert page.url.endswith("/dashboard"), (width, role, page.url)
            page.wait_for_load_state("networkidle")
            page.evaluate("() => document.fonts.ready")
            page.evaluate(
                "() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"
            )
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), (
                width,
                role,
                "overflow",
                page.evaluate("""() => ({
                    viewport: innerWidth,
                    html: [document.documentElement.clientWidth, document.documentElement.scrollWidth],
                    body: [document.body.clientWidth, document.body.scrollWidth],
                    overflow: [...document.querySelectorAll("body *")]
                        .map(el => ({tag: el.tagName, className: String(el.className),
                            left: Math.round(el.getBoundingClientRect().left),
                            right: Math.round(el.getBoundingClientRect().right),
                            client: el.clientWidth, scroll: el.scrollWidth}))
                        .filter(el => el.right > innerWidth || el.left < 0 ||
                            el.scroll > el.client + 1)
                })"""),
            )
            page.locator(".account-menu summary").click()
            assert page.locator(".account-menu summary svg").is_visible()
            assert page.get_by_role("link",name="Edit profile",exact=True).is_visible()
            assert page.get_by_role("link",name="Edit name",exact=True).count() == 0
            page.keyboard.press("Escape")
            assert not page.locator(".account-menu[open]").count()
            page.locator(".account-menu summary").click()
            page.mouse.click(4, 340)
            assert not page.locator(".account-menu[open]").count()
            page.locator(".account-menu summary").click()
            if width == 390 and role == "student":
                page.get_by_role("link",name="Edit profile").click()
                assert page.get_by_role("heading",name="Edit profile").is_visible()
                updated_name = "Updated student"
                page.get_by_label("Display name").fill(updated_name)
                page.get_by_role("button",name="Save changes").click()
                assert page.get_by_role("heading",name="My profile").is_visible()
                page.locator(".account-menu summary").click()
                assert updated_name in page.locator(".account-menu").inner_text()
                page.goto(root + "/dashboard")
                assert "Welcome, Updated" in page.locator("h1").inner_text()
                page.locator(".account-menu summary").click()
            else:
                page.get_by_role("link",name="View profile").click()
                assert page.get_by_role("heading",name="My profile").is_visible()
                page.locator(".account-menu summary").click()
            page.get_by_role("button", name="Log out").click()
        assert not problems, problems
        print(width, "public routes, tabs, geolocation, all three role dashboards OK")
        ctx.close()
    nojs = browser.new_context(java_script_enabled=False, viewport={"width": 390, "height": 844})
    page = nojs.new_page()
    page.goto(root + "/compare")
    for pg_id in ("1", "2"):
        page.locator("select[name=pg]").select_option(pg_id)
        page.get_by_role("button", name="Add to comparison").click()
    page.locator("section.value-money select[name=preferred]").select_option("Whitefield")
    page.get_by_role("button", name="Apply preference").click()
    assert "preferred=Whitefield" in page.url
    assert "Preview listings have no resident score" in page.locator(".value-money").inner_text()
    print("No-JavaScript comparison and preferred-locality fallback OK")
    nojs.close()
    browser.close()

server.shutdown()
thread.join()
