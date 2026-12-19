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
        admin.on("dialog",lambda d: d.accept())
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
        owner.locator("[name=proof]").set_input_files(root / "static/images/room2.jpg")
        owner.locator("[name=images]").set_input_files(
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
        request_row=admin.locator("#residency .entry").filter(has_text="UI Resident")
        assert "Pending" in request_row.inner_text() and "UI Home" in request_row.inner_text()
        request_row.get_by_role("button",name="Reject residency").click()
        student.goto(base+"/dashboard")
        assert "Rejected" in student.locator(".state").inner_text()
        student.get_by_role("link",name="Resubmit evidence").click()
        student.get_by_text("Resubmit residency evidence",exact=True).click()
        f=student.locator('form[action$="/verify"]')
        f.locator("textarea").fill("Updated redacted receipt")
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
            f.locator('[name="' + k + '"][value="4"]').locator("xpath=..").click()
        f.locator("[name=amount]").fill("9000")
        f.locator("[name=experience]").fill("Deposit receipt issued.")
        f.locator("[name=residency_status]").select_option("currently")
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
        assert student.locator(".cover").count() == 1
        assert student.locator(".photogrid figure").count() == 0

        practice = new()
        practice.goto(base + "/login")
        fill(practice, {"email": "student", "password": "student"})
        practice.get_by_role("button", name="Log in", exact=True).click()
        assert practice.get_by_role("heading", name="Previous stays").is_visible()
        assert practice.get_by_role("heading", name="Current stay").is_visible()
        assert practice.get_by_role("heading", name="Review history").is_visible()
        practice.locator('a[href*="#practice-review-form"]').click()
        practice_detail = practice.url.split("#")[0]
        practice.get_by_text("Rate your stay and write a review", exact=True).click()
        f = practice.locator('form[action$="/practice-review"]')
        f.locator("[name=body]").fill(
            "The desk space worked well during a busy project week."
        )
        for k in ("overall", "cleanliness", "management", *FOOD, *SAFETY):
            f.locator('[name="' + k + '"][value="4"]').locator("xpath=..").click()
        f.locator("[name=amount]").fill("24000")
        f.locator("[name=experience]").fill("The deposit terms were explained.")
        f.locator("[name=caption]").fill("Practice room update")
        f.locator("[name=image]").set_input_files(root / "static/images/room3.jpg")
        f.get_by_role("button", name="Submit feedback").click()
        assert practice.get_by_text(
            "Your feedback appears on this listing.",
            exact=True,
        ).is_visible()
        assert practice.locator(".sample-review").get_by_text(
            "The desk space worked well during a busy project week.", exact=True
        ).count() == 1
        assert practice.get_by_text("Photo contribution", exact=True).count() == 1
        assert "Your feedback has been submitted." in practice.goto(
            base + "/dashboard"
        ).text()
        practice.goto(practice_detail)
        practice.get_by_text("Add a gallery photograph", exact=True).click()
        f = practice.locator('form[action$="/practice-photo"]')
        f.locator("[name=image]").set_input_files(root / "static/images/update2.jpg")
        f.locator("[name=caption]").fill("Practice common-area update")
        f.get_by_role("button", name="Upload photograph").click()
        assert "Practice common-area update" in practice.locator(".gallery-records").inner_text()

        practice_owner = new()
        practice_owner.goto(base + "/login")
        fill(practice_owner, {"email": "pgowner", "password": "pgowner"})
        practice_owner.get_by_role("button", name="Log in", exact=True).click()
        workspace=practice_owner.locator(".owner-listing").first
        feedback=workspace.locator(".owner-feedback .entry p").first.inner_text()
        workspace.locator("h3 a").first.click()
        assert practice_owner.get_by_text(feedback,exact=True).is_visible()
        assert practice_owner.locator(".photogrid img").count()>=2
        assert practice_owner.locator(".cover").get_attribute("src") not in practice_owner.locator(".photogrid img").evaluate_all("(imgs)=>imgs.map(i=>i.getAttribute('src'))")
        practice_owner.goto(base+"/dashboard")
        practice_owner.get_by_role("link", name="Manage photographs").first.click()
        gallery = practice_owner.locator(".owner-gallery")
        existing = gallery.locator("figure").count()
        add = practice_owner.locator("form.gallery-add")
        add.locator("[name=images]").set_input_files(
            [
                root / "static/images/room1.jpg",
                root / "static/images/update2.jpg",
            ]
        )
        add.locator("[name=photo_caption]").fill("Browser-tested gallery image")
        add.get_by_role("button", name="Add to gallery").click()
        assert gallery.locator("figure").count() == existing + 2
        practice_owner.get_by_role("button", name="Set as cover").first.click()
        assert practice_owner.get_by_text("Current cover", exact=True).count() == 1
        practice_owner.on("dialog", lambda dialog: dialog.accept())
        before_remove = gallery.locator("figure").count()
        practice_owner.get_by_role("button", name="Remove").first.click()
        assert gallery.locator("figure").count() == before_remove - 1

        student.goto(base + "/explore")
        student.evaluate(
            "() => {navigator.geolocation.getCurrentPosition=(success,fail)=>fail({code:1});}"
        )
        student.locator(".filter-panel summary").click()
        student.get_by_role("button", name="Use my location").click()
        assert student.get_by_text("Location unavailable.", exact=False).is_visible()
        student.locator("[name=origin]").select_option("Peenya")
        student.locator("[name=distance]").fill("1")
        student.get_by_role("button", name="Apply filters").click()
        assert student.locator(".pgcard").count() == 1
        print(
            "Mobile genuine and practice review/photo, owner gallery, moderation, report and discovery flows passed."
        )
        b.close()
    server.shutdown()
    thread.join()
