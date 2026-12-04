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
from model import connect, details, FOOD, SAFETY, seed_production_sample_catalogue
from summaries import summary, generate


from test_fixtures import add_evidence, TEST_PG_NAMES
with connect(DATA/"nestly.sqlite3") as setup_db:
    TEST_PG_ID, TEST_PG_SECOND_ID = add_evidence(setup_db)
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
        self.assertIn("Value for Money",compared)
        self.assertIn("sufficient verified Trust Scores",compared)
        self.post(c,"/compare",pg=2,action="remove")
        self.assertNotIn('data-home="The Maple Residence"',c.get("/compare").text)

    def test_compare_value_index_and_preference(self):
        with self.client.session_transaction() as sess:
            sess["compare"] = [TEST_PG_ID, TEST_PG_SECOND_ID]
        for preferred in ("Koramangala", "Whitefield"):
            html = self.client.get("/compare?preferred=" + preferred).get_data(as_text=True)
            for pid in (TEST_PG_ID, TEST_PG_SECOND_ID):
                p = details(
                    self.db,
                    self.db.execute("select * from pgs where id=?", (pid,)).fetchone(),
                )
                multiplier = 1.1 if p["locality"] == preferred else 1
                expected = round(1000 * p["score"] / p["rent"] * multiplier, 2)
                self.assertIn("<b>" + str(expected) + "</b>", html)
            self.assertIn("has the highest value index", html)

    def test_production_sample_catalogue_is_idempotent_and_isolated(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        db = connect(Path(directory.name) / "catalogue.sqlite3")
        self.addCleanup(db.close)
        db.executescript((Path(__file__).parent / "schema.sql").read_text())
        owner_id = db.execute(
            "insert into users(name,email,password,role) values('Real Owner','owner@real.invalid','unused','owner')"
        ).lastrowid
        db.execute(
            """insert into pgs(owner,name,description,address,city,locality,rent,deposit,facilities,
            food,safety,contact,rooms,status,demo) values(?,?,?,?,?,?,?,?,?,?,?,?,?,'pending',0)""",
            (owner_id, "Real PG", "Real description", "1 Main Road", "Pune", "Baner",
             12000, 24000, "Laundry", "Meals", "Entry", "owner@real.invalid", 2),
        )
        seed_production_sample_catalogue(db)
        first = db.execute(
            "select id,name from pgs where demo=1 order by name"
        ).fetchall()
        seed_production_sample_catalogue(db)
        second = db.execute(
            "select id,name from pgs where demo=1 order by name"
        ).fetchall()
        self.assertEqual(len(first), 5)
        self.assertEqual([(r["id"], r["name"]) for r in first],
                         [(r["id"], r["name"]) for r in second])
        self.assertEqual(
            db.execute("select count(*) from pgs where demo=1").fetchone()[0], 5
        )
        self.assertEqual(
            db.execute("select count(*) from pgs where name='Real PG' and status='pending'").fetchone()[0], 1
        )
        self.assertEqual(
            db.execute("select count(*) from users where demo=1 and active=1").fetchone()[0], 0
        )
        for sample in db.execute("select * from pgs where demo=1"):
            p = details(db, sample)
            self.assertIsNone(p["score"])
            self.assertFalse(p["reviews"])
            self.assertTrue(all(value is None for value in p["parts"].values()))

    def test_illustrative_listings_are_read_only(self):
        self.post(
            self.client,
            "/register",
            name="Sample PG Tester",
            role="student",
            email="sample-tester@example.invalid",
            password="local-test-password",
        )
        for endpoint, fields in (
            ("/pg/1/verify", {"note": "Test", "image": picture()}),
            ("/pg/1/report", {"reason": "Test"}),
        ):
            self.post(self.client, endpoint, 403, **fields)
        admin = self.login("admin")
        self.post(admin, "/admin/listing/1", 404, action="inactive")
        self.assertEqual(
            self.db.execute("select count(*) from verifications where pg=1").fetchone()[0],
            0,
        )
        self.assertEqual(
            self.db.execute("select count(*) from reviews where pg=1").fetchone()[0],
            0,
        )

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
        self.post(stu, "/admin/listing/" + str(TEST_PG_ID), 403, action="inactive")
        self.post(stu, "/pg/" + str(TEST_PG_ID) + "/review", 403)
        self.post(stu, "/pg/" + str(TEST_PG_ID) + "/photo", 403, image=picture())
        self.post(
            stu,
            "/pg/" + str(TEST_PG_ID) + "/verify",
            400,
            note="test",
            image=(io.BytesIO(b"bad"), "fake.jpg"),
        )
        self.post(stu, "/pg/" + str(TEST_PG_ID) + "/verify", note="Redacted receipt", image=picture())
        vid = self.db.execute("select max(id) from verifications").fetchone()[0]
        self.assertEqual(stu.get("/evidence/" + str(vid)).status_code, 403)
        with adm.get("/evidence/" + str(vid)) as res:
            self.assertEqual(res.mimetype, "image/jpeg")
        self.post(adm, "/admin/verification/" + str(vid), action="rejected")
        self.post(stu, "/pg/" + str(TEST_PG_ID) + "/verify", note="Revised evidence", image=picture())
        self.post(adm, "/admin/verification/" + str(vid), action="approved")
        ratings = {
            k: 3 for k in ("overall", "cleanliness", "management", *FOOD, *SAFETY)
        }
        self.post(
            stu,
            "/pg/" + str(TEST_PG_ID) + "/review",
            **ratings,
            body="The deposit refund was delayed.",
            amount=17000,
            experience="Two weeks late",
            refund="Delayed",
            dispute="on"
        )
        self.assertNotIn("Two weeks late", stu.get("/pg/" + str(TEST_PG_ID)).text)
        rid = self.db.execute("select max(id) from reviews").fetchone()[0]
        self.post(adm, "/admin/review/" + str(rid), action="approved")
        self.assertIn("Two weeks late", stu.get("/pg/" + str(TEST_PG_ID)).text)

        def pg():
            return details(
                self.db, self.db.execute("select * from pgs where id=?", (TEST_PG_ID,)).fetchone()
            )

        p = pg()
        self.assertEqual(p["parts"]["Deposit transparency"], 66.7)
        self.assertEqual(p["score"], round(sum(p["parts"].values()) / 5))
        self.assertEqual(p["reviews"][0]["curfew"], 3)
        self.assertEqual(p["reviews"][0]["hygiene"], 3)
        self.post(adm, "/admin/feature/" + str(TEST_PG_ID), action="0")
        self.assertEqual(p["score"], pg()["score"])
        self.post(stu, "/pg/" + str(TEST_PG_ID) + "/photo", image=picture())
        ph = pg()["photos"][0]
        self.assertEqual(ph["source"], "resident")
        with stu.get(ph["path"]) as res:
            self.assertEqual(res.status_code, 200)
        self.post(stu, "/pg/" + str(TEST_PG_ID) + "/report", photo=ph["id"], reason="Incorrect subject")
        report = self.db.execute("select max(id) from reports").fetchone()[0]
        self.post(adm, "/admin/report/" + str(report), action="hide photo")
        self.assertEqual(stu.get(ph["path"]).status_code, 404)
        self.post(adm, "/admin/verification/" + str(vid), action="rejected")
        self.assertNotIn("Two weeks late", stu.get("/pg/" + str(TEST_PG_ID)).text)
        self.post(stu, "/logout")
        self.assertEqual(stu.get("/dashboard").status_code, 302)
        self.post(stu, "/login", email="s@example.com", password="example-password")
        uid = self.db.execute(
            "select id from users where email='s@example.com'"
        ).fetchone()[0]
        self.post(adm, "/admin/user/" + str(uid), action="0")
        self.assertEqual(stu.get("/dashboard").status_code, 302)
        self.assertEqual(
            adm.post("/admin/listing/" + str(TEST_PG_ID), data={"action": "inactive"}).status_code, 400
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
        p = self.db.execute("select * from pgs where id=?", (TEST_PG_ID,)).fetchone()
        self.db.execute("update photos set created='2000-01-01' where pg=?", (TEST_PG_ID,))
        self.assertEqual(details(self.db, p)["parts"]["Recent resident photos"], 0)
        self.db.execute("update reviews set status='rejected' where pg=? and student=4", (TEST_PG_ID,))
        self.assertIsNone(details(self.db, p)["score"])
        self.db.rollback()

    def test_summary(self):
        p = details(self.db, self.db.execute("select * from pgs where name=?", (TEST_PG_NAMES[0],)).fetchone())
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
