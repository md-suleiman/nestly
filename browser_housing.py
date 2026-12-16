"""Chrome interaction checks on an isolated Nestly database. No external requests."""

import logging
import os
from pathlib import Path
import secrets
import tempfile
import threading
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from inventory import today

ROOT = Path(__file__).resolve().parent
WIDTHS = (320, 360, 390, 768, 1024, 1440, 1920)


def exercise(app, admin_email, admin_password, artifacts=None):
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    errors = []

    def layout(page, tag):
        for width in WIDTHS:
            page.set_viewport_size({"width": width, "height": 850})
            page.evaluate("document.fonts.ready")
            overflow = page.evaluate("document.documentElement.scrollWidth-innerWidth")
            assert overflow <= 1, (
                tag,
                width,
                overflow,
                page.evaluate(
                    """Array.from(document.querySelectorAll('*')).filter(n=>n.getBoundingClientRect().right>innerWidth+2).map(n=>n.tagName+'.'+n.className).slice(0,10)"""
                ),
            )
            if artifacts and width in (360, 1440):
                page.screenshot(path=Path(artifacts) / f"{tag}-{width}.png")
        page.set_viewport_size({"width": 390, "height": 844})

    def fill(page, **values):
        for name, value in values.items():
            page.locator(f'[name="{name}"]').fill(value)

    def click(page, name):
        page.get_by_role("button", name=name, exact=True).click()

    def open_page(page, path):
        assert page.goto(base + path).status == 200, path

    def register(page, role):
        open_page(page, "/register?role=" + role)
        fill(
            page,
            name=role.title() + " Journey",
            email=role + "-journey@qa.invalid",
            password=secrets.token_urlsafe(18),
        )
        click(page, "Create account")
        assert page.url.endswith("/dashboard")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        owner, student, admin = [
            browser.new_page(viewport={"width": 390, "height": 844}) for _ in range(3)
        ]
        for page in (owner, student, admin):
            page.on("dialog", lambda d: d.accept())
            page.set_default_timeout(10000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
            page.on(
                "response",
                lambda r: errors.append((r.status, r.url)) if r.status >= 400 else None,
            )
        register(owner, "owner")
        register(student, "student")
        open_page(admin, "/login")
        fill(admin, email=admin_email, password=admin_password)
        click(admin, "Log in")
        owner.get_by_text("Add PG", exact=True).click()
        fill(
            owner,
            name="Garden Lodge",
            city="Bangalore",
            locality="Whitefield",
            address="42 Park Lane",
            description="A quiet courtyard near the college.",
            food="Two meals a day",
            safety="Staffed entrance",
            contact="office-journey@qa.invalid",
            rent="9900",
            deposit="10000",
        )
        owner.locator("[name=publish]").check()
        owner.locator("[name=images]").set_input_files(ROOT / "static/images/room3.jpg")
        click(owner, "Submit for verification")
        admin.reload()
        admin.locator("#listings summary").filter(has_text="Owner and contact").click()
        click(admin, "Confirm owner and email")
        click(admin, "Verify & activate")
        owner.get_by_text("Manage rooms & beds", exact=True).click()
        fill(
            owner,
            number="204",
            category="Garden twin",
            rent="8500",
            deposit="5000",
            fees="200",
            terms="Refundable after inspection. Linen charge included.",
            cancellation="Full refund until arrival.",
        )
        owner.locator("[name=images]").set_input_files(ROOT / "static/images/room1.jpg")
        layout(owner, "room-form")
        click(owner, "Create room and beds")
        assert "2 of 2 beds open" in owner.locator(".unit").inner_text()
        layout(owner, "inventory")
        open_page(student, "/explore?q=Garden&bookable=1&move_in=" + today())
        student.get_by_role("link", name="Garden Lodge", exact=True).click()
        assert student.locator("a[href^='mailto:']").count() == 1
        detail = student.url
        click(student, "Compare PG")
        student.locator("html.js #comparison-view select[name=pg]").wait_for()
        with student.expect_response(
            lambda r: r.request.method == "POST" and r.url.endswith("/compare")
        ):
            student.locator("select[name=pg]").select_option(index=1)
        student.locator(".match-panel h3").first.wait_for()
        assert "13,700" in student.locator("table").inner_text()
        student.get_by_text("Check availability", exact=True).click()
        url = student.url
        student.wait_for_function(
            "() => document.querySelector('.unit-photos img')?.naturalWidth > 0"
        )
        assert not errors, errors
        fill(student, question="May I come by this afternoon?", visit=today())
        click(student, "Send to owner")
        open_page(owner, "/enquiries")
        fill(owner, reply="Please come at 3 pm.")
        click(owner, "Accept visit")
        student.reload()
        assert "Please come at 3 pm." in student.locator("main").inner_text()
        layout(student, "visits")
        student.goto(url)
        f=student.locator("form.choose-bed").first
        f.locator("input[name=bed]").first.check()
        fill(f,move_in=today())
        layout(student, "select-bed")
        click(f, "Review booking")
        assert "13,700" in student.locator(".charges").last.inner_text()
        student.locator("[name=terms]").check()
        click(student, "Send booking request")
        booking = student.url
        assert "/bookings/" in booking
        open_page(owner, "/dashboard")
        layout(owner, "owner-home")
        owner.get_by_text("Respond to request", exact=True).click()
        click(owner, "Accept request")
        student.reload()
        click(student, "Confirm booking")
        owner.reload()
        click(owner, "Record check-in")
        owner.get_by_text("Record an offline transaction", exact=True).click()
        owner.locator("[name=kind]").select_option("deposit")
        fill(owner, amount="5000", reference="QA-PAPER-1")
        owner.locator("[name=attest]").check()
        layout(owner, "payment")
        click(owner, "Save record")
        student.reload()
        assert "QA-PAPER-1" in student.locator("#payments").inner_text()
        with student.expect_download() as download:
            student.get_by_text("Download statement", exact=True).click()
        assert "QA-PAPER-1" in download.value.path().read_text(encoding="utf8")
        open_page(student, "/notifications")
        layout(student, "notifications")
        click(student, "Mark all as read")
        open_page(student, "/dashboard")
        layout(student, "student-home")
        student.goto(detail)
        assert not student.locator('form[action$="/review"]').count()
        student.get_by_text("Verify your residency", exact=True).click()
        f = student.locator('form[action$="/verify"]')
        fill(f, note="Isolated evidence")
        f.locator("[type=file]").set_input_files(ROOT / "static/images/room3.jpg")
        click(f, "Request verification")
        open_page(admin, "/dashboard")
        click(admin, "Approve residency")
        student.reload()
        student.get_by_text("Write a verified review", exact=True).click()
        f = student.locator('form[action$="/review"]')
        fill(
            f,
            body="The courtyard room was quiet.",
            amount="5000",
            experience="Receipt issued at check-in.",
        )
        for field in f.locator(".star-picker").all():
            field.locator("label").nth(3).click()
        f.locator("[name=residency_status]").select_option("currently")
        click(f, "Submit review")
        admin.reload()
        click(admin, "Publish review")
        student.reload()
        assert (
            student.get_by_text("The courtyard room was quiet.", exact=True).count()
            == 1
        )
        student.goto(booking)
        student.get_by_text("Report a dispute", exact=True).click()
        fill(student, reason="Review receipt please.")
        click(student, "Request admin review")
        admin.reload()
        layout(admin, "admin-home")
        admin.locator("#disputes a[href$='#disputes']").click()
        fill(admin, resolution="Matched receipt and amount.")
        click(admin, "Resolve dispute")
        student.reload()
        assert "Matched receipt" in student.locator("main").inner_text()
        layout(student, "booking")
        owner.reload()
        click(owner, "Check out")
        student.goto(url)
        assert "2 of 2 beds open" in student.locator(".unit").inner_text()
        assert not errors, errors
        browser.close()
    server.shutdown()
    server.server_close()
    print(
        "Three-role booking, contact check, visits, payments, residency, moderation, dispute and checkout passed at",
        WIDTHS,
    )


if __name__ == "__main__":
    import sys

    with tempfile.TemporaryDirectory() as tmp:
        os.environ.pop("DATABASE_URL", None)
        os.environ.update(NESTLY_DATA_DIR=tmp, NESTLY_DEMO="1", OPENAI_API_KEY="")
        from app import app

        exercise(
            app,
            "admin@nestly.example",
            (Path(tmp) / "preview.key").read_text().strip(),
            sys.argv[1] if len(sys.argv) > 1 else None,
        )
