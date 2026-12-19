"""Run only on test_nestly's disposable SQLite snapshot, never the configured site."""

import io
import secrets
import sqlite3
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import test_nestly as fixture
from inventory import today
from model import init
from preview_data import DOMAIN

PID = fixture.TEST_PG_ID
OTHER = fixture.TEST_PG_SECOND_ID
ROOMS = f"/owner/{PID}/rooms"
BOOK = f"/pg/{PID}/request"
ASK = f"/pg/{PID}/enquiry"


class Accommodation(unittest.TestCase):
    setUp = fixture.Workflows.setUp
    login = fixture.Workflows.login
    post = fixture.Workflows.post

    def scalar(self, sql, *args):
        return self.db.execute(sql, args).fetchone()[0]

    def actor(self, uid):
        c = fixture.app.test_client()
        with c.session_transaction() as sess:
            sess.update(uid=uid, csrf=secrets.token_urlsafe(20))
        return c

    def alias(self, role):
        return self.actor(
            self.scalar("select id from users where email=?", role + DOMAIN)
        )

    def room(self, **changes):
        fields = dict(
            action="add",
            number="101",
            category="Garden twin",
            rent=7000,
            deposit=5000,
            fees=300,
            capacity=2,
            available_from=today(),
            terms="Deposit returned after inspection. Linen fee.",
            cancellation="Full refund before arrival.",
            facility=["Gym"],
        )
        return {**fields, **changes}

    def add(self, **changes):
        self.owner = self.actor(2)
        self.student = self.actor(1)
        self.admin = self.actor(3)
        self.other = self.actor(4)
        self.post(self.owner, ROOMS, **self.room(**changes))
        self.rid = self.scalar("select max(id) from rooms where pg=?", PID)
        self.bed = self.scalar("select min(id) from beds where room=?", self.rid)
        self.request = dict(bed=self.bed, version=1, terms="yes", move_in=today())

    def reserve(self, **changes):
        self.post(self.student, BOOK, **{**self.request, **changes})
        self.bid = self.scalar("select max(id) from bookings")
        self.path = f"/bookings/{self.bid}"

    def change(self, client, action, code=302):
        self.post(client, self.path + "/change", code, action=action)

    def test_inventory_prices_filters_photos_and_ownership(self):
        self.add(images=fixture.picture())
        page = self.client.get(f"/pg/{PID}/rooms")
        self.assertEqual(page.status_code, 200)
        self.assertIn("₹12,300", page.text)
        self.assertIn("2 of 2 beds open", page.text)
        self.assertIn("unit-photos", page.text)
        self.post(self.owner, ROOMS, 409, **self.room())
        self.post(
            self.owner,
            ROOMS,
            400,
            **self.room(number="3", images=(io.BytesIO(b"bad"), "x.png")),
        )
        self.assertEqual(self.scalar("select count(*) from rooms where pg=?", PID), 1)
        self.post(self.student, ROOMS, 403, **self.room())
        self.post(self.alias("pgowner"), ROOMS, 404, **self.room())
        self.post(
            self.owner,
            ROOMS,
            **self.room(number="102", capacity=1, rent=12000, facility=["Meals"]),
        )
        query = "/explore?bookable=1&rent=8000&facility="
        name = fixture.TEST_PG_NAMES[0]
        self.assertIn(
            name,
            self.client.get(query + "Gym&sharing=Double").text.split(
                '<div class="grid">'
            )[-1],
        )
        self.assertNotIn(
            name, self.client.get(query + "Meals").text.split('<div class="grid">')[-1]
        )
        for pid in (PID, OTHER):
            self.post(self.client, "/compare", pg=pid)
        self.assertIn("₹12,300", self.client.get("/compare").text)
        self.post(
            self.owner,
            ROOMS,
            **self.room(action="edit", room=self.rid, version=1, rent=8000),
        )
        self.assertIn("₹13,300", self.client.get("/compare").text)
        self.post(self.student, BOOK, 409, **self.request)
        self.post(
            self.owner,
            ROOMS,
            action="bed",
            room=self.rid,
            bed=self.bed,
            label="A",
            state="occupied",
            version=2,
            available_from=today(),
        )
        self.post(self.student, BOOK, 409, **{**self.request, "version": 3})
        self.post(
            self.owner,
            ROOMS,
            action="expand",
            room=self.rid,
            label="C",
            version=3,
            available_from=today(),
        )
        self.assertIn("2 of 3 beds open", self.owner.get(ROOMS).text)

    def test_racing_students_and_live_bed_constraint(self):
        self.add(capacity=1)
        barrier = threading.Barrier(2)

        def race(uid):
            client = self.actor(uid)
            with client.session_transaction() as sess:
                csrf = sess["csrf"]
            barrier.wait(timeout=10)
            return client.post(BOOK, data=dict(self.request, csrf=csrf)).status_code

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(race, [1, 4])), [302, 409])
        self.assertEqual(self.scalar("select count(*) from bookings"), 1)
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                """insert into bookings(bed,student,status,created,expires,move_in,home,unit,rent,deposit,fees,terms,cancellation)
              select bed,student,status,created,expires,move_in,home,unit,rent,deposit,fees,terms,cancellation from bookings"""
            )
        self.db.rollback()
        self.assertIn("0 of 1 beds open", self.client.get(f"/pg/{PID}/rooms").text)

    def test_deadlines_rejection_cancellation_rebooking(self):
        self.add()
        self.reserve()
        self.change(self.student, "accept", 409)
        self.change(self.owner, "reject")
        self.change(self.student, "confirm", 409)
        self.reserve()
        self.change(self.student, "cancel")
        self.reserve()
        with patch(
            "housing.now",
            return_value=self.scalar(
                "select expires from bookings where id=?", self.bid
            ),
        ):
            self.assertIn("Expired", self.student.get(self.path).text)
        self.reserve()
        self.change(self.owner, "accept")
        self.db.execute("update bookings set expires=1 where id=?", (self.bid,))
        self.db.commit()
        self.post(self.other, BOOK, **self.request)
        self.assertEqual(
            self.scalar("select count(*) from bookings where status='expired'"), 2
        )
        self.assertIn("Hold expired", self.student.get("/notifications").text)

    def test_isolation_terms_status_and_private_records(self):
        self.add()
        self.assertEqual(self.student.post(BOOK, data=self.request).status_code, 400)
        self.post(self.student, f"/pg/{OTHER}/request", 404, **self.request)
        self.post(self.student, BOOK, 400, **dict(self.request, terms=""))
        self.post(self.student, BOOK, 400, **dict(self.request, move_in="2020-01-01"))
        self.reserve(rent="1", deposit="1", status="confirmed")
        self.post(self.student, BOOK, 409, **dict(self.request, bed=self.bed + 1))
        self.post(
            self.owner,
            ROOMS,
            409,
            action="bed",
            room=self.rid,
            bed=self.bed,
            label="A",
            version=1,
            state="available",
            available_from=today(),
        )
        self.post(
            self.owner,
            ROOMS,
            **self.room(action="edit", room=self.rid, version=1, deposit=20000),
        )
        self.assertIn("₹12,300", self.student.get(self.path).text)
        self.assertEqual(self.student.get(self.path + "/statement").status_code, 409)
        for outsider in (self.other, self.alias("pgowner"), self.alias("student")):
            self.assertEqual(outsider.get(self.path).status_code, 404)
            self.change(outsider, "cancel", 404)
            self.assertEqual(outsider.get(self.path + "/statement").status_code, 404)
        self.change(self.owner, "accept")
        self.change(self.owner, "confirm", 409)
        self.change(self.student, "confirm")
        self.change(self.owner, "checkin")
        self.change(self.student, "cancel", 409)
        self.post(self.student, f"/pg/{PID}/review", 403)
        self.assertIn("independent verification", self.student.get(self.path).text)
        self.change(self.owner, "complete")
        self.assertIn("2 of 2 beds open", self.client.get(f"/pg/{PID}/rooms").text)
        self.assertIn("COMPLETED", self.student.get(self.path + "/statement").text)
        self.assertIn("Checked out", self.owner.get("/dashboard").text)

    def test_financial_records_and_disputes(self):
        self.add()
        self.reserve()
        data = dict(
            amount=4500,
            reference="R1",
            kind="deposit",
            direction="received",
            attest="yes",
        )
        path = self.path + "/record"
        self.post(self.owner, path, 409, **data)
        self.change(self.owner, "accept")
        self.change(self.student, "confirm")
        self.post(self.student, path, 403, **data)
        self.post(self.alias("pgowner"), path, 404, **data)
        self.post(self.owner, path, 400, **dict(data, amount=5001))
        self.post(self.owner, path, **data)
        self.post(self.owner, path, 409, **dict(data, amount=1))
        self.post(self.owner, path, 400, **dict(data, amount=501, reference="R2"))
        self.change(self.student, "cancel")
        refund = dict(data, direction="refunded", reference="RF1")
        self.post(self.owner, path, 400, **dict(refund, amount=4501))
        self.post(self.owner, path, **refund)
        self.assertIn("Refunded", self.student.get(self.path).text)
        self.assertIn(
            "Net recorded: ₹0", self.student.get(self.path + "/statement").text
        )
        self.post(self.student, self.path + "/dispute", reason="Refund not received")
        self.post(self.student, self.path + "/dispute", 409, reason="Again")
        self.assertIn("Open disputes · 1", self.admin.get("/dashboard").text)
        self.post(
            self.admin,
            self.path + "/dispute",
            dispute=self.scalar("select max(id) from disputes"),
            resolution="Receipt reviewed",
        )
        self.assertIn("Receipt reviewed", self.student.get(self.path).text)

    def test_enquiries_visits_and_notices(self):
        self.add()
        data = dict(question="<script>test</script>", visit=today())
        self.post(self.student, ASK, **data)
        self.post(self.student, ASK, 429, **data)
        eid = self.scalar("select max(id) from enquiries")
        self.assertNotIn("<script>test", self.owner.get("/enquiries").text)
        self.assertNotIn("thread-" + str(eid), self.other.get("/enquiries").text)
        response = dict(
            enquiry=eid, reply="Please arrive at noon.", decision="accepted"
        )
        self.post(self.alias("pgowner"), "/enquiries", 404, **response)
        self.post(self.other, "/enquiries", 403, **response)
        self.post(self.owner, "/enquiries", **response)
        self.post(self.owner, "/enquiries", 409, **response)
        self.assertIn(response["reply"], self.student.get("/enquiries").text)
        self.post(self.student, ASK, question="Are meals included?")
        self.post(
            self.owner, "/enquiries", enquiry=eid + 1, reply="Yes", decision="answered"
        )
        self.assertIn("Owner replied", self.student.get("/notifications").text)
        nid = self.scalar("select max(id) from notices")
        self.post(self.other, "/notifications", 404, notice=nid)
        self.post(self.student, "/notifications", notice=nid)
        self.post(self.student, "/notifications", all=1)
        self.assertEqual(
            self.scalar("select count(*) from notices where recipient=1 and seen=0"), 0
        )

    def test_demo_is_separate_and_migration_repeatable(self):
        self.add()
        owner = self.alias("pgowner")
        student = self.alias("student")
        pid = self.scalar("select id from pgs where status='workspace'")
        bed = self.scalar(
            "select b.id from beds b join rooms r on r.id=b.room where r.pg=?", pid
        )
        path = f"/pg/{pid}/request"
        self.post(student, BOOK, 403, **self.request)
        self.post(self.student, path, 404, **dict(self.request, bed=bed))
        self.post(student, path, **dict(self.request, bed=bed))
        self.path = "/bookings/" + str(self.scalar("select max(id) from bookings"))
        self.change(owner, "accept")
        self.change(student, "confirm")
        self.assertIn("SIMULATION ONLY", student.get(self.path + "/statement").text)
        self.assertEqual(self.admin.get(self.path).status_code, 404)
        self.assertNotIn("Courtyard Study Residence", self.admin.get("/dashboard").text)
        before = self.scalar("select count(*) from rooms")
        init(self.db, True, secrets.token_urlsafe(22))
        self.assertEqual(self.scalar("select count(*) from rooms"), before)
        self.assertEqual(self.scalar("select status from bookings"), "confirmed")
        self.assertFalse(self.db.execute("pragma foreign_key_check").fetchall())

    def test_suspension_revokes_existing_sessions_and_contact_requires_consent(self):
        self.add()
        self.post(
            self.client,
            "/register",
            role="student",
            name="Account",
            email="account@qa.invalid",
            password=secrets.token_urlsafe(22),
        )
        uid = self.scalar("select max(id) from users")
        self.post(self.admin, f"/admin/user/{uid}", action="0")
        self.post(self.admin, f"/admin/user/{uid}", action="1")
        self.assertEqual(self.client.get("/dashboard").status_code, 302)
        path = f"/pg/{PID}"
        verify = f"/admin/contacts/{PID}/verify"
        self.assertNotIn("mailto:", self.student.get(path).text)
        self.post(
            self.owner, verify, 403, decision="verify", contact="qa@example.invalid"
        )
        self.post(
            self.admin, verify, 409, decision="verify", contact="stale@qa.invalid"
        )
        self.post(self.admin, verify, decision="verify", contact="qa@example.invalid")
        self.assertNotIn("mailto:", self.student.get(path).text)
        self.db.execute("update contact_settings set publish=1 where pg=?", (PID,))
        self.db.commit()
        self.assertIn("mailto:", self.student.get(path).text)
        self.post(self.admin, verify, decision="revoke", contact="qa@example.invalid")
        self.assertNotIn("mailto:", self.student.get(path).text)

    def test_verified_deposit_uses_agreed_terms_only_for_the_correct_stay(self):
        self.add()
        s = fixture.app.test_client()
        self.post(
            s,
            "/register",
            name="Resident",
            role="student",
            email="resident@qa.invalid",
            password=secrets.token_urlsafe(20),
        )
        self.student = s
        self.reserve()
        self.change(self.owner, "accept")
        self.change(s, "confirm")
        self.change(self.owner, "checkin")
        self.post(s, f"/pg/{PID}/review", 403, stay=self.bid)
        self.post(s, f"/pg/{PID}/verify", note="Receipt", image=fixture.picture())
        vid = self.scalar("select max(id) from verifications")
        self.post(self.admin, f"/admin/verification/{vid}", action="approved")
        fields = {
            k: 4
            for k in (
                "overall",
                "cleanliness",
                "management",
                *fixture.FOOD,
                *fixture.SAFETY,
            )
        }
        fields.update(
            body="Quiet",
            amount=5000,
            experience="Receipt",
            refund="Still resident",
            residency_status="currently",
        )
        self.post(s, f"/pg/{PID}/review", 400, stay=self.bid + 1, **fields)
        self.post(s, f"/pg/{PID}/review", stay=self.bid, **fields)
        self.post(s, f"/pg/{PID}/review", 409, stay=self.bid, **fields)
        self.post(
            self.admin,
            "/admin/review/" + str(self.scalar("select max(id) from reviews")),
            action="approved",
        )
        self.post(
            self.owner,
            ROOMS,
            **self.room(action="edit", room=self.rid, version=1, deposit=12500),
        )
        home = fixture.details(
            self.db, self.db.execute("select * from pgs where id=?", (PID,)).fetchone()
        )
        self.assertEqual(home["reviews"][0]["agreed_deposit"], 5000)
        self.assertEqual(home["parts"]["Deposit transparency"], 100)
        self.post(self.admin, f"/admin/verification/{vid}", action="rejected")
        self.assertNotIn("Quiet", s.get(f"/pg/{PID}").text)

    def test_future_openings_and_pre_arrival_limits(self):
        from datetime import date, timedelta

        later = (date.fromisoformat(today()) + timedelta(days=5)).isoformat()
        self.add(available_from=later)
        self.post(self.student, BOOK, 400, **self.request)
        self.reserve(move_in=later)
        self.change(self.owner, "accept")
        self.change(self.student, "confirm")
        self.change(self.owner, "checkin", 409)
        self.change(self.owner, "cancel")
        for when, count in ((today(), 1), (later, 1)):
            page = self.client.get("/explore?bookable=1&move_in=" + when)
            self.assertEqual(page.text.count('class="pgcard"'), count)
            self.assertIn(later, page.text)
            self.assertNotIn('name="move_in"',page.text)
