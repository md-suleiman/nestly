"""Integration tests run against an isolated, freshly seeded temporary directory."""

import io
import sqlite3
from statistics import mean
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
    baseline = sqlite3.connect(":memory:")
    setup_db.backup(baseline)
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
        baseline.backup(self.db)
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

    def test_public_practice_accounts(self):
        for alias in ("student","pgowner"):
            c=app.test_client()
            self.post(c,"/login",email=alias,password=alias)
            page=c.get("/dashboard").text
            if alias=="student":
                history=page.split('id="review-history"')[1].split("</section>")[0]
                self.assertIn("Juniper Courtyard",history)
                self.assertEqual(history.count("<article"),1)
                self.assertIn("The courtyard was a comfortable place", history)
                self.assertNotIn("Metro Study House",history)
                self.assertNotIn("My desk had room",history)
                self.post(c,f"/pg/{TEST_PG_ID}/save",403)
                self.post(c,f"/pg/{TEST_PG_ID}/verify",403,note="Test")
            else:
                self.assertIn("Courtyard Study Residence",page)
                self.assertIn("contact clicks",page)
                self.assertNotIn("My desk had room",page)
                self.assertEqual(c.get(f"/owner/{TEST_PG_ID}/edit").status_code,404)
            self.assertNotIn("Courtyard Study Residence",c.get("/explore").text)

    def test_auth_validation(self):
        c=self.client
        for role in ("owner","student"):
            fields=dict(name="New user",email=role+"@five.invalid",role=role)
            self.post(c,"/register",400,password="abcd",**fields)
            self.post(c,"/register",password="abcde",**fields)
            self.post(c,"/profile?edit=1",400,action="password",current_password="abcde",new_password="1234")
            self.post(c,"/profile?edit=1",action="password",current_password="abcde",new_password="12345")
            self.post(c,"/logout")
            self.post(c,"/login",email=fields["email"],password="12345")
            self.post(c,"/logout")
        self.post(c,"/login",400,email="",password="")
        self.post(c,"/login",400,email="bad@",password="wrong")
        failed=self.post(c,"/login",200,email="unknown",password="wrong").text
        self.assertIn("Incorrect email/username or password",failed)
        self.assertIn('class="auth-error"',failed)

    def test_listing_activity_isolation(self):
        path=f"/pg/{TEST_PG_ID}"
        def count(event):
            row=self.db.execute("select quantity from pg_activity where pg=? and event=? and practice=0",(TEST_PG_ID,event)).fetchone()
            return row[0] if row else 0
        before=count("view")
        self.client.get(path)
        self.assertEqual(count("view"),before+1)
        before=count("enquiry")
        self.post(self.client,path+"/contact",204)
        self.assertEqual(count("enquiry"),before+1)
        alias="student"
        self.post(self.client,"/login",email=alias,password=alias)
        before=count("view")
        self.client.get(path)
        self.assertEqual(count("view"),before)
        self.post(self.client,path+"/contact",403)

    def test_currency_formatting(self):
        from web import rupees
        for value, rendered in ((0, "0"), (11050, "11,050"), (31550, "31,550"),
                                (100000, "1,00,000"), (12500000, "1,25,00,000")):
            self.assertEqual(rupees(value), rendered)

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
        home_html = c.get("/").text
        explore_html = c.get("/explore").text
        preview_detail = c.get("/pg/1").text
        for html in (home_html,explore_html,preview_detail):
            self.assertNotIn("Concept home",html)
        self.assertNotIn("Presentation Trust Score",preview_detail)
        self.assertIn("Nestly Trust Score</h2>",preview_detail)
        self.assertRegex(preview_detail, r'<strong class="score">[0-9]+</strong> / 100')
        self.assertEqual(preview_detail.count("<progress"),5)
        self.assertNotIn("Log in to verify residency", preview_detail)
        previews = self.db.execute(
            "select * from pgs where demo=1 and status='approved' order by id"
        ).fetchall()
        self.assertEqual(len(previews), 9)
        covers = set()
        feedback_count = 0
        for preview in previews:
            home = details(self.db, preview)
            self.assertIsNone(home["score"])
            self.assertGreaterEqual(home["sample_count"], 3)
            self.assertTrue(home["cover"])
            covers.add(home["cover"])
            gallery=[ph["path"] for ph in home["gallery"]+home["sample_photos"]]
            self.assertIn(len(gallery),(2,3))
            self.assertNotIn(home["cover"],gallery)
            self.assertEqual(len(gallery),len(set(gallery)))
            for image in [home["cover"],*gallery]:
                with Image.open(Path(__file__).parent/image.lstrip("/")) as loaded: loaded.verify()
            for feedback in home["sample_reviews"]:
                self.assertEqual(feedback["pg"], home["id"])
                self.assertIn(feedback["source"], ("sample", "practice"))
            feedback_count += home["sample_count"]
            detail_html = c.get(f"/pg/{home['id']}").text
            self.assertIn("Illustrative feedback", detail_html)
            self.assertNotIn("Verified resident", detail_html)
        self.assertEqual(len(covers), 9)
        self.assertEqual(feedback_count, sum(range(3,12)))
        self.assertEqual(
            self.db.execute(
                "select count(*) from reviews r join pgs p on p.id=r.pg where p.demo=1"
            ).fetchone()[0],
            0,
        )
        from preview_data import seed

        catalogue_owner = self.db.execute(
            "select id from users where email='owner@nestly.example'"
        ).fetchone()["id"]
        counts = tuple(
            self.db.execute("select count(*) from " + table).fetchone()[0]
            for table in ("pgs", "preview_feedback", "practice_stays", "practice_photos")
        )
        seed(self.db, catalogue_owner)
        self.assertEqual(
            counts,
            tuple(
                self.db.execute("select count(*) from " + table).fetchone()[0]
                for table in ("pgs", "preview_feedback", "practice_stays", "practice_photos")
            ),
        )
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
        self.assertIn("Best match for your preference", compared)
        self.assertIn("Lowest upfront cost", compared)
        self.post(c, "/compare", action="preference", priority="trust")
        self.assertIn("Highest Trust Score among the selected catalogue homes", c.get("/compare").text)
        self.assertIn("<noscript>", compared)
        self.assertNotIn("Index =", compared)
        self.assertNotIn("Trust Score points per", compared)
        self.post(c,"/compare",pg=2,action="remove")
        self.assertNotIn('data-home="The Maple Residence"',c.get("/compare").text)

    def test_presentation_filters_sorting_and_ranking(self):
        from app import recommendation
        homes=[details(self.db,p) for p in self.db.execute("select * from pgs where demo=1 and status='approved'")]
        self.assertEqual(sorted(p["sample_count"] for p in homes),list(range(3,12)))
        distributions={tuple(sum(r["overall"]==star for r in p["feedback"]) for star in range(1,6)) for p in homes}
        self.assertEqual(len(distributions),9)
        for p in homes:
            parts=p["presentation_parts"]
            self.assertEqual(len(parts),5)
            self.assertEqual(parts["Food quality"],round(20*mean(r[k] for r in p["feedback"] for k in FOOD),1))
            self.assertEqual(parts["Safety"],round(20*mean(r[k] for r in p["feedback"] for k in SAFETY),1))
            self.assertEqual(p["display_score"],round(mean(parts.values())))
            self.assertIsNone(p["score"])
            self.assertEqual(p["display_stats"]["overall"],round(mean(r["overall"] for r in p["feedback"]),1))
        homes.sort(key=lambda p:p["display_score"])
        low,high=homes[0],homes[-1]
        self.assertGreater(high["display_score"],low["display_score"])
        self.assertEqual([p["id"] for p in recommendation([low,high],"trust","")[0]],[high["id"]])
        listing=self.client.get("/explore?sort=trust&score="+str(low["display_score"]+1)).text
        positions=[]
        for p in reversed(homes):
            card='aria-label="View '+p["name"]+'"'
            if p["display_score"]>low["display_score"]:
                positions.append((listing.index(card),p["display_score"]))
            else: self.assertNotIn(card,listing)
        ordered=[score for _,score in sorted(positions)]
        self.assertEqual(ordered,sorted(ordered,reverse=True))

    def test_upgrade_existing_v8_catalogue(self):
        with tempfile.TemporaryDirectory() as folder:
            db=connect(Path(folder)/"old.db")
            try:
                db.executescript((Path(__file__).parent/"schema.sql").read_text())
                with patch("preview_data.migrate_presentation_feedback"):
                    seed_production_sample_catalogue(db)
                self.assertEqual(db.execute("select count(*) from practice_reviews").fetchone()[0],3)
                old=db.execute("select id,body from preview_feedback where practice_stay is not null").fetchall()
                self.assertEqual(len(old),1)
                db.commit()
                seed_production_sample_catalogue(db)
                seed_production_sample_catalogue(db)
                self.assertEqual(db.execute("select count(*) from practice_reviews").fetchone()[0],0)
                self.assertEqual(db.execute("select id,body from preview_feedback where practice_stay is not null").fetchall(),old)
                counts=db.execute("select count(*) from preview_feedback f join pgs p on p.id=f.pg where p.status='approved' group by f.pg order by count(*)").fetchall()
                self.assertEqual([r[0] for r in counts],list(range(3,12)))
                self.assertEqual(db.execute("select count(*) from reviews").fetchone()[0],0)
            finally:
                db.close()

    def test_value_for_money_locality_changes_unique_winner(self):
        with self.client.session_transaction() as sess:
            sess["compare"] = [TEST_PG_ID, TEST_PG_SECOND_ID]
        original = {
            row["id"]: row["rent"]
            for row in self.db.execute(
                "select id,rent from pgs where id in (?,?)",
                (TEST_PG_ID, TEST_PG_SECOND_ID),
            )
        }
        try:
            self.db.execute(
                "update pgs set rent=14000 where id in (?,?)",
                (TEST_PG_ID, TEST_PG_SECOND_ID),
            )
            self.db.commit()
            def choose(area):
                self.post(self.client,"/compare",action="preference",priority="location",preferred=area)
                return self.client.get("/compare").text
            koramangala, whitefield = choose("Koramangala"), choose("Whitefield")
            self.assertIn("<h3>Nestly QA Residence</h3>", koramangala)
            self.assertIn("<h3>Nestly QA Whitefield</h3>", whitefield)
            for html in (koramangala, whitefield):
                self.assertIn("Located in your preferred locality",html)
                self.assertNotIn("value_index", html)
                self.assertNotIn("Index =", html)
                self.assertNotIn("Trust Score points per", html)
                self.assertNotIn("highest value index", html)
        finally:
            for pid, rent in original.items():
                self.db.execute("update pgs set rent=? where id=?", (rent, pid))
            self.db.commit()

    def test_value_for_money_tie_has_no_winner(self):
        with self.client.session_transaction() as sess:
            sess["compare"] = [TEST_PG_ID, TEST_PG_SECOND_ID]
        with self.subTest("equal budget"):
            from app import recommendation
            items = [details(self.db,self.db.execute("select * from pgs where id=?", (pid,)).fetchone()) for pid in (TEST_PG_ID, TEST_PG_SECOND_ID)]
            items[1].update(rent=items[0]["rent"],deposit=items[0]["deposit"])
            winners,_=recommendation(items,"budget","")
            self.assertEqual(len(winners),2)

    def test_trust_recommends_only_eligible_home(self):
        with self.client.session_transaction() as sess:
            sess["compare"] = [TEST_PG_ID, 1]
        self.post(self.client,"/compare",action="preference",priority="trust")
        html=self.client.get("/compare").text
        self.assertIn("<h3>Nestly QA Residence</h3>",html)
        self.assertIn("Highest available Trust Score",html)

    def test_unavailable_trust_score_hides_category_values(self):
        self.db.execute(
            "update reviews set status='rejected' where pg=? and student=(select id from users where email='fixture-2@qa.invalid')",
            (TEST_PG_ID,),
        )
        self.db.commit()
        try:
            detail_html = self.client.get("/pg/" + str(TEST_PG_ID)).text
            self.assertIn("Awaiting verified resident feedback", detail_html)
            self.assertNotIn("<progress", detail_html)
            self.assertNotIn("<small>Food quality</small>", detail_html)
            with self.client.session_transaction() as sess:
                sess["compare"] = [TEST_PG_ID, 1]
            self.post(self.client,"/compare",action="preference",priority="trust")
            compare_html = self.client.get("/compare").text
            self.assertIn("Awaiting verified resident feedback", compare_html)
            self.assertIn("trust-based recommendation is unavailable", compare_html)
            self.assertNotIn("Best match:", compare_html)
        finally:
            self.db.execute(
                "update reviews set status='approved' where pg=? and student=(select id from users where email='fixture-2@qa.invalid')",
                (TEST_PG_ID,),
            )
            self.db.commit()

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
        self.assertEqual(len(first), 10)
        self.assertEqual([(r["id"], r["name"]) for r in first],
                         [(r["id"], r["name"]) for r in second])
        self.assertEqual(
            db.execute("select count(*) from pgs where demo=1").fetchone()[0], 10
        )
        self.assertEqual(
            db.execute("select count(*) from pgs where name='Real PG' and status='pending'").fetchone()[0], 1
        )
        self.assertEqual(
            db.execute("select count(*) from users where demo=1 and active=1").fetchone()[0], 2
        )
        for sample in db.execute("select * from pgs where demo=1"):
            p = details(db, sample)
            self.assertIsNone(p["score"])
            self.assertFalse(p["reviews"])
            self.assertTrue(all(value is None for value in p["parts"].values()))

    def test_preview_listings_are_read_only(self):
        self.post(
            self.client,
            "/register",
            name="Sample PG Tester",
            role="student",
            email="sample-tester@example.invalid",
            password="local-test-password",
        )
        preview_html = self.client.get("/pg/1").text
        self.assertIn("Nestly Trust Score</h2>", preview_html)
        self.assertRegex(preview_html, r'<strong class="score">[0-9]+</strong> / 100')
        self.assertNotIn('action="/pg/1/verify"', preview_html)
        self.assertNotIn('action="/pg/1/review"', preview_html)
        self.assertNotIn('action="/pg/1/photo"', preview_html)
        self.assertNotIn('action="/pg/1/report"', preview_html)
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
        profile_html = stu.get("/profile?edit=1").text
        self.assertIn('<h1>Edit profile</h1>', profile_html)
        self.assertNotIn("Edit name", profile_html)
        self.assertNotIn('id="edit-name"', profile_html)
        self.assertIn('id="edit-profile"', profile_html)
        nav_html = stu.get("/dashboard").text
        self.assertIn("Edit profile", nav_html)
        self.assertNotIn("Edit name", nav_html)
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
        self.assertIn("Submitted "+__import__("datetime").date.today().isoformat(),stu.get("/dashboard").text)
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
            dispute="on",
            residency_status="previously",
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
        self.post(
            stu,
            "/pg/" + str(TEST_PG_ID) + "/photo",
            400,
            image=picture(),
            caption="x" * 161,
        )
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

    def test_practice_residency_review_and_photo_flow(self):
        student = self.client
        self.post(student, "/login", email="student", password="student")
        current = self.db.execute(
            """select s.*,p.name from practice_stays s join pgs p on p.id=s.pg
               where s.student=(select id from users where email='student@practice.nestly.invalid')
                 and s.status='current'"""
        ).fetchone()
        previous = self.db.execute(
            "select * from practice_stays where student=? and status='completed'",
            (current["student"],),
        ).fetchone()
        self.assertIsNotNone(previous)
        dashboard = student.get("/dashboard").text
        self.assertIn("Previous stays", dashboard)
        self.assertIn("Current stay", dashboard)
        self.assertIn(current["name"], dashboard)
        self.assertIn("Rate your stay", dashboard)
        detail = student.get(f"/pg/{current['pg']}").text
        self.assertIn("Rate your stay and write a review", detail)
        self.assertIn('type="radio" name="overall"', detail)
        before_reviews = self.db.execute(
            "select count(*) from reviews where pg=?", (current["pg"],)
        ).fetchone()[0]
        ratings = {
            key: 4 for key in ("overall", "cleanliness", "management", *FOOD, *SAFETY)
        }
        self.post(
            student,
            f"/pg/{current['pg']}/practice-review",
            body="The kitchenette was useful during a busy project week.",
            **ratings,
            amount=24000,
            refund="Still resident",
            experience="The deposit conditions were explained when I arrived.",
            residency_status="currently",
            image=picture(),
            caption="Sample practice room update",
        )
        feedback = self.db.execute(
            "select * from preview_feedback where practice_stay=?",
            (current["id"],),
        ).fetchone()
        self.assertEqual(feedback["source"], "practice")
        self.assertEqual(feedback["pg"], current["pg"])
        self.assertEqual(
            self.db.execute(
                "select count(*) from reviews where pg=?", (current["pg"],)
            ).fetchone()[0],
            before_reviews,
        )
        page = student.get(f"/pg/{current['pg']}").text
        self.assertIn("The kitchenette was useful", page)
        self.assertIn("Photo contribution", page)
        self.assertIn("Illustrative feedback", page)
        self.assertNotIn("Verified resident", page)
        self.assertIn("Your feedback has been submitted", student.get("/dashboard").text)
        self.assertIsNone(
            details(
                self.db,
                self.db.execute("select * from pgs where id=?", (current["pg"],)).fetchone(),
            )["score"]
        )
        self.post(
            student,
            f"/pg/{current['pg']}/practice-photo",
            caption="A later common-area update",
            image=picture(),
        )
        self.assertIn("A later common-area update", student.get(f"/pg/{current['pg']}").text)
        self.post(
            student,
            f"/pg/{previous['pg']}/practice-review",
            403,
            body="No editing a completed stay",
            **ratings,
            amount=19000,
            refund="Returned",
            experience="Closed stay",
            residency_status="previously",
        )
        self.post(student, f"/owner/{current['pg']}/edit", 403)
        workspace = self.db.execute(
            "select id from pgs where name='Courtyard Study Residence'"
        ).fetchone()
        self.assertEqual(student.get(f"/owner/{workspace['id']}/edit").status_code, 403)

    def test_owner_gallery_permissions_and_cover_selection(self):
        owner = self.login("owner")
        pid = TEST_PG_ID
        self.assertEqual(owner.get(f"/owner/{pid}/edit").status_code, 200)
        self.post(
            owner,
            f"/owner/{pid}/photos",
            action="add",
            images=[picture(), picture()],
            photo_caption="Owner bedroom photograph",
        )
        photos = self.db.execute(
            "select * from photos where pg=? and source='owner' order by id",
            (pid,),
        ).fetchall()
        self.assertEqual(len(photos), 2)
        self.assertEqual(sum(photo["is_cover"] for photo in photos), 1)
        selected = photos[-1]
        self.post(owner, f"/owner/{pid}/photos", action="cover", photo=selected["id"])
        self.assertEqual(
            self.db.execute(
                "select id from photos where pg=? and source='owner' and is_cover=1",
                (pid,),
            ).fetchone()["id"],
            selected["id"],
        )
        resident = self.db.execute(
            "select id from photos where pg=? and source='resident' limit 1", (pid,)
        ).fetchone()
        self.assertIsNotNone(resident)
        self.post(owner, f"/owner/{pid}/photos", 404, action="remove", photo=resident["id"])
        self.post(owner, f"/owner/{pid}/photos", action="remove", photo=photos[0]["id"])
        self.assertIsNotNone(
            self.db.execute(
                "select id from photos where id=? and source='resident'", (resident["id"],)
            ).fetchone()
        )
        self.assertEqual(owner.get("/owner/1/edit").status_code, 404)
        before = self.db.execute("select count(*) from photos where pg=?", (pid,)).fetchone()[0]
        listing = self.db.execute("select * from pgs where id=?", (pid,)).fetchone()
        self.post(
            owner,
            f"/owner/{pid}/edit",
            name=listing["name"],
            city=listing["city"],
            locality=listing["locality"],
            address=listing["address"],
            description=listing["description"] + " Owner update.",
            food=listing["food"],
            safety=listing["safety"],
            contact=listing["contact"],
            rent=listing["rent"],
            deposit=listing["deposit"],
            rooms=listing["rooms"],
            sharing=listing["sharing"],
            gender=listing["gender"],
            lat=listing["lat"],
            lon=listing["lon"],
            facility=listing["facilities"].split(","),
        )
        self.assertEqual(
            self.db.execute("select count(*) from photos where pg=?", (pid,)).fetchone()[0],
            before,
        )
        self.db.execute("update pgs set status='approved' where id=?", (pid,))
        self.db.commit()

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
        self.assertIn("Not rated yet", c.get(path).text)
        self.assertNotIn("<progress", c.get(path).text)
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
        self.db.execute("update reviews set status='rejected' where pg=? and student=(select id from users where email='fixture-2@qa.invalid')", (TEST_PG_ID,))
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
