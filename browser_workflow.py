import os, sys, tempfile, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
with tempfile.TemporaryDirectory() as tmp:
    os.environ.pop("DATABASE_URL",None)
    os.environ.update(NESTLY_DATA_DIR=tmp, NESTLY_DEMO="1", OPENAI_API_KEY="")
    from app import app
    from model import FOOD, SAFETY

    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = "http://127.0.0.1:" + str(server.server_port)
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")

        def new():
            return b.new_page(viewport={"width": 390, "height": 844})

        def fill(page, fields):
            for k, v in fields.items():
                page.locator('[name="' + k + '"]').fill(v)

        def login(page, role):
            page.goto(base + "/login")
            fill(page, {"email": role + "@nestly.example", "password": (Path(os.environ.get("NESTLY_DATA_DIR") or Path(__file__).parent/"instance")/"preview.key").read_text().strip()})
            page.get_by_role("button", name="Log in", exact=True).click()

        owner, admin, student = new(), new(), new()
        login(owner, "owner")
        login(admin, "admin")
        owner.get_by_role("link", name="Add PG", exact=True).click()
        fill(
            owner,
            dict(
                name="UI Home",
                city="Pune",
                locality="Viman Nagar",
                address="Test lane",
                contact="test@example.com",
                description="A test home",
                food="Daily meals",
                safety="Security desk",
                rent="8000",
                deposit="9000",
                rooms="2",
            ),
        )
        owner.locator("input[type=file]").set_input_files(
            root / "static/images/room1.jpg"
        )
        owner.get_by_role("button", name="Submit for verification").click()
        assert owner.url.endswith("/dashboard")
        admin.reload()
        entry = admin.locator("#listings .entry").filter(has_text="UI Home")
        entry.get_by_role("button", name="Verify & activate").click()
        student.goto(base + "/register")
        fill(
            student,
            dict(
                name="UI Resident", email="ui@example.com", password="ui-resident-123"
            ),
        )
        student.get_by_role("button", name="Create account").click()
        student.goto(base + "/explore?q=Pune")
        student.get_by_role("link", name="UI Home", exact=True).click()
        detail = student.url
        student.get_by_text("Verify your residency", exact=True).click()
        f = student.locator('form[action$="/verify"]')
        f.locator("textarea").fill("Redacted sample receipt")
        f.locator("input[type=file]").set_input_files(root / "static/images/room3.jpg")
        f.locator("button").click()
        admin.reload()
        admin.locator("#residency .entry").filter(has_text="UI Resident").get_by_role(
            "button", name="Approve residency"
        ).click()
        student.reload()
        student.get_by_text("Write a verified review", exact=True).click()
        f = student.locator('form[action$="/review"]')
        f.locator("[name=body]").fill("Shared kitchen is clean.")
        for k in ("overall", "cleanliness", "management", *FOOD, *SAFETY):
            f.locator("[name=" + k + "]").select_option("4")
        f.locator("[name=amount]").fill("9000")
        f.locator("[name=experience]").fill("Deposit receipt issued.")
        f.locator("button").click()
        admin.reload()
        admin.locator("#reviews .entry").filter(has_text="UI Resident").get_by_role(
            "button", name="Publish review"
        ).click()
        student.reload()
        assert student.get_by_text("Shared kitchen is clean.", exact=True).count() == 1
        student.get_by_text("Share a resident photograph").click()
        f = student.locator('form[action$="/photo"]')
        f.locator("input[type=file]").set_input_files(
            root / "static/images/update1.jpg"
        )
        f.locator("button").click()
        assert student.get_by_text("Resident photo published.").count() == 1
        student.get_by_text("Report a photograph or listing information").click()
        f = student.locator('form[action$="/report"]')
        f.locator("select").select_option(index=1)
        f.locator("textarea").fill("Sample report")
        f.locator("button").click()
        admin.reload()
        admin.locator("#reports .entry").filter(has_text="Sample report").get_by_role(
            "button", name="Hide photograph"
        ).click()
        student.reload()
        assert student.locator(".photogrid figure").count() == 1
        student.goto(base + "/explore")
        student.evaluate(
            "() => {navigator.geolocation.getCurrentPosition=(success,fail)=>fail({code:1});}"
        )
        student.get_by_role("button", name="Use my location").click()
        assert student.get_by_text("Location unavailable.", exact=False).is_visible()
        student.locator("[name=origin]").select_option("Peenya")
        student.locator("[name=distance]").fill("1")
        student.get_by_role("button", name="Apply filters").click()
        assert student.locator(".pgcard").count() == 1
        print(
            "Mobile owner, admin, resident, upload, report and manual-distance flows passed."
        )
        b.close()
    server.shutdown()
    thread.join()
