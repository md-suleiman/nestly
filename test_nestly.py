"""Integration tests run against an isolated, freshly seeded temporary directory."""

import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image

sandbox = tempfile.TemporaryDirectory()
os.environ.pop("DATABASE_URL",None)
os.environ.update(NESTLY_DATA_DIR=sandbox.name, NESTLY_DEMO="1", OPENAI_API_KEY="")
from app import app, DATA
from model import connect, details, FOOD, SAFETY
from summaries import summary, generate


from test_fixtures import add_evidence
with connect(DATA/"nestly.sqlite3") as setup_db:
    add_evidence(setup_db)
setup_db.close()

def picture():
    f = io.BytesIO()
    Image.new("RGB", (32, 32), "green").save(f, "PNG")
    f.seek(0)
    return f, "proof.png"


class Workflows(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()
        self.db = connect(DATA / "nestly.sqlite3")
        self.addCleanup(self.db.close)

    def post(self, client, url, code=302, **fields):
        client.get("/")
        with client.session_transaction() as sess:
            fields["csrf"] = sess["csrf"]
        response = client.post(url, data=fields)
        self.assertEqual(response.status_code, code, (url, response.data[:350]))
        return response

    def login(self, role):
        c = app.test_client()
        self.post(c, "/login", email=role + "@nestly.example", password=(Path(os.environ.get("NESTLY_DATA_DIR") or Path(__file__).parent/"instance")/"preview.key").read_text().strip())
        self.assertEqual(c.get("/dashboard").status_code, 200)
        return c

    def test_discovery(self):
        c = self.client
        for route in [
            "/",
            "/explore",
            "/pg/1",
            "/trust",
            "/compare",
            "/register",
            "/login",
        ]:
            self.assertEqual(c.get(route).status_code, 200)
        for query, text in [
            ("area=Peenya", "Campus Corner"),
            ("q=Electronic+City", "Olive Grove"),
            ("q=missing", "0 homes"),
            ("rent=7000", "1 home"),
            ("facility=Gym", "0 homes"),
            ("score=100", "0 homes"),
            ("origin=Peenya&distance=1", "Campus Corner"),
            ("lat=12.9352&lon=77.6245&distance=1", "Aster House"),
        ]:
            self.assertIn(text, c.get("/explore?" + query).get_data(as_text=True))
        html = c.get("/explore?sort=price").text
        self.assertLess(html.index('aria-label="View Campus Corner"'), html.index('aria-label="View Aster House"'))
        for i in (1, 2):
            self.post(c, "/compare", pg=i)
        compared=c.get("/compare").text
        self.assertIn("Available rooms",compared)
        self.assertIn('data-home="Aster House"',compared)
        self.assertNotIn("Value for money",compared)
        self.post(c,"/compare",pg=2,action="remove")
        self.assertNotIn('data-home="The Maple Residence"',c.get("/compare").text)

    def test_listing_evidence_and_personal_activity(self):
        homes = [details(self.db, record) for record in self.db.execute("select * from pgs")]
        seen_reviews, seen_photos = set(), set()
        for home in homes:
            for review in home["reviews"]:
                self.assertEqual(review["pg"], home["id"])
                self.assertNotIn(review["id"], seen_reviews)
                seen_reviews.add(review["id"])
            for photo in home["photos"]:
                self.assertEqual(photo["pg"], home["id"])
                self.assertNotIn(photo["id"], seen_photos)
                seen_photos.add(photo["id"])
        self.post(self.client, "/register", name="New Resident", role="student",
                  email="new-resident@qa.invalid", password="local-test-only")
        self.assertIn("haven’t submitted a review", self.client.get("/dashboard").text)
        self.post(self.client, "/pg/2/save")
        page=self.client.get("/dashboard").text.split("Your reviews")[0]
        self.assertIn('aria-label="View The Maple Residence"',page)
        self.assertNotIn('aria-label="View Aster House"',page)
        self.post(self.client, "/pg/2/save", remove="1")
        self.assertIn("Save a home from its listing",self.client.get("/dashboard").text)

    def test_roles_and_moderation(self):
        stu = self.client
        adm = self.login("admin")
        self.post(
            stu,
            "/register",
            name="Student Test",
            role="student",
            email="s@example.com",
            password="example-password",
        )
        self.post(stu, "/profile", name="Test Resident")
        self.assertIn("Test Resident", stu.get("/dashboard").text)
        self.post(stu, "/owner/new", 403)
        self.post(stu, "/admin/listing/1", 403, action="inactive")
        self.post(stu, "/pg/1/review", 403)
        self.post(stu, "/pg/1/photo", 403, image=picture())
        self.post(
            stu,
            "/pg/1/verify",
            400,
            note="test",
            image=(io.BytesIO(b"bad"), "fake.jpg"),
        )
        self.post(stu, "/pg/1/verify", note="Redacted receipt", image=picture())
        vid = self.db.execute("select max(id) from verifications").fetchone()[0]
        self.assertEqual(stu.get("/evidence/" + str(vid)).status_code, 403)
        with adm.get("/evidence/" + str(vid)) as res:
            self.assertEqual(res.mimetype, "image/jpeg")
        self.post(adm, "/admin/verification/" + str(vid), action="rejected")
        self.post(stu, "/pg/1/verify", note="Revised evidence", image=picture())
        self.post(adm, "/admin/verification/" + str(vid), action="approved")
        ratings = {
            k: 3 for k in ("overall", "cleanliness", "management", *FOOD, *SAFETY)
        }
        self.post(
            stu,
            "/pg/1/review",
            **ratings,
            body="The deposit refund was delayed.",
            amount=17000,
            experience="Two weeks late",
            refund="Delayed",
            dispute="on"
        )
        self.assertNotIn("Two weeks late", stu.get("/pg/1").text)
        rid = self.db.execute("select max(id) from reviews").fetchone()[0]
        self.post(adm, "/admin/review/" + str(rid), action="approved")
        self.assertIn("Two weeks late", stu.get("/pg/1").text)

        def pg():
            return details(
                self.db, self.db.execute("select * from pgs where id=1").fetchone()
            )

        p = pg()
        self.assertEqual(p["parts"]["Deposit transparency"], 66.7)
        self.assertEqual(p["score"], round(sum(p["parts"].values()) / 5))
        self.assertEqual(p["reviews"][0]["curfew"], 3)
        self.assertEqual(p["reviews"][0]["hygiene"], 3)
        self.post(adm, "/admin/feature/1", action="0")
        self.assertEqual(p["score"], pg()["score"])
        self.post(stu, "/pg/1/photo", image=picture())
        ph = pg()["photos"][0]
        self.assertEqual(ph["source"], "resident")
        with stu.get(ph["path"]) as res:
            self.assertEqual(res.status_code, 200)
        self.post(stu, "/pg/1/report", photo=ph["id"], reason="Incorrect subject")
        report = self.db.execute("select max(id) from reports").fetchone()[0]
        self.post(adm, "/admin/report/" + str(report), action="hide photo")
        self.assertEqual(stu.get(ph["path"]).status_code, 404)
        self.post(adm, "/admin/verification/" + str(vid), action="rejected")
        self.assertNotIn("Two weeks late", stu.get("/pg/1").text)
        self.post(stu, "/logout")
        self.assertEqual(stu.get("/dashboard").status_code, 302)
        self.post(stu, "/login", email="s@example.com", password="example-password")
        uid = self.db.execute(
            "select id from users where email='s@example.com'"
        ).fetchone()[0]
        self.post(adm, "/admin/user/" + str(uid), action="0")
        self.assertEqual(stu.get("/dashboard").status_code, 302)
        self.assertEqual(
            adm.post("/admin/listing/1", data={"action": "inactive"}).status_code, 400
        )

    def test_owner_lifecycle(self):
        c = self.client
        self.post(
            c,
            "/register",
            name="Test Owner",
            email="o@example.com",
            role="owner",
            password="example-password",
        )
        self.assertEqual(c.get("/owner/1/edit").status_code, 404)
        self.assertEqual(c.get("/owner/new").status_code, 200)
        data = dict(
            name="Test Pune Home",
            city="Pune",
            locality="Viman Nagar",
            address="10 Test Road",
            description="Student residence",
            food="Meals",
            safety="Secure entry",
            contact="o@example.com",
            rent=7800,
            deposit=9000,
            rooms=3,
            facility=["Laundry"],
            lat=18.56,
            lon=73.91,
        )
        self.post(c, "/owner/new", **data, image=picture())
        pid = self.db.execute("select max(id) from pgs").fetchone()[0]
        path = "/pg/" + str(pid)
        self.assertEqual(c.get(path).status_code, 404)
        adm = self.login("admin")
        self.post(adm, "/admin/listing/" + str(pid), action="approved")
        self.assertIn("Not enough verified data", c.get(path).text)
        self.assertIn("Test Pune Home", c.get("/explore?q=Pune").text)
        data["rooms"] = 1
        self.post(c, "/owner/" + str(pid) + "/edit", **data)
        self.assertEqual(c.get(path).status_code, 404)
        self.post(adm, "/admin/listing/" + str(pid), action="approved")
        self.assertIn("1 room available", c.get(path).text)
        self.post(c, path + "/report", reason="Outdated address")
        report = self.db.execute("select max(id) from reports").fetchone()[0]
        self.post(adm, "/admin/report/" + str(report), action="deactivate listing")
        self.assertEqual(c.get(path).status_code, 404)

    def test_score_threshold_and_photo_age(self):
        p = self.db.execute("select * from pgs where id=5").fetchone()
        self.db.execute("update photos set created='2000-01-01' where pg=5")
        self.assertEqual(details(self.db, p)["parts"]["Recent resident photos"], 0)
        self.db.execute("update reviews set status='rejected' where pg=5 and student=4")
        self.assertIsNone(details(self.db, p)["score"])
        self.db.rollback()

    def test_summary(self):
        p = details(self.db, self.db.execute("select * from pgs where id=1").fetchone())
        self.assertIsNone(summary(p))
        from unittest.mock import MagicMock

        reply = MagicMock()
        reply.__enter__.return_value.read.return_value = (
            b'{"choices":[{"message":{"content":"Two residents rated the home."}}]}'
        )
        with patch.dict(os.environ, OPENAI_API_KEY="test-only"), patch(
            "summaries.urlopen", return_value=reply
        ) as fetch:
            self.assertEqual(summary(p), "Two residents rated the home.")
            self.assertNotIn(b"@", fetch.call_args.args[0].data)
        generate.cache_clear()
        with patch.dict(os.environ, OPENAI_API_KEY="test-only"), patch(
            "summaries.urlopen", side_effect=TimeoutError
        ):
            self.assertIsNone(summary(p))


if __name__ == "__main__":
    unittest.main(verbosity=2)
