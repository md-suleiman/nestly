"""Regression tests for public and authenticated customer journeys, isolated SQLite only."""
from datetime import date, timedelta
import unittest

import test_housing as setup
from inventory import today
from model import details

PID = setup.PID


class Customer(unittest.TestCase):
    setUp = setup.Accommodation.setUp
    scalar = setup.Accommodation.scalar
    actor = setup.Accommodation.actor
    room = setup.Accommodation.room
    add = setup.Accommodation.add
    reserve = setup.Accommodation.reserve
    change = setup.Accommodation.change
    post = setup.Accommodation.post

    def choose(self, c, pg, bed=1, room=1):
        response = self.post(c, f"/pg/{pg}/choose", room=room, bed=bed, version=1, move_in=today())
        self.assertTrue(response.location.endswith("/review-booking"))
        with c.session_transaction() as session:
            return session["draft"]["nonce"]

    def start_trial(self, c):
        pg = self.scalar("select id from pgs where demo=1 and name='The Maple Residence'")
        nonce = self.choose(c, pg)
        self.post(c, "/review-booking", 409, nonce="stale", terms="yes")
        self.post(c, "/review-booking", 400, nonce=nonce)
        response = self.post(c, "/review-booking", nonce=nonce, terms="yes")
        self.post(c, "/review-booking", 409, nonce=nonce, terms="yes")
        return response.location

    def test_private_catalogue_and_no_real_side_effects(self):
        def counts():
            return [self.scalar("select count(*) from "+table) for table in (
                "bookings", "beds", "payment_records", "reviews", "notices", "pg_activity", "users"
            )]
        initial = counts()
        other = setup.fixture.app.test_client()
        a = self.start_trial(self.client)
        b = self.start_trial(other)
        self.assertNotEqual(a,b)
        self.assertEqual(self.client.get(b).status_code,404)
        self.post(other, a, 404, action="switch")
        self.post(self.client, a, 409, action="accept")
        self.post(self.client, a, action="switch")
        self.post(self.client, a, action="accept")
        self.post(self.client, a, 409, action="confirm")
        self.post(self.client, a, action="switch")
        self.post(self.client, a, action="confirm")
        self.assertIn("Pending",other.get(b).text)
        self.post(other,b,action="cancel")
        self.assertIn("Cancelled",other.get(b).text)
        self.assertIn("Confirmed",self.client.get(a).text)
        self.assertEqual(initial,counts())

    def test_expired_simulation_releases_only_that_session(self):
        path = self.start_trial(self.client)
        self.db.execute("update simulations set expires=1")
        self.db.commit()
        self.assertIn("Expired",self.client.get(path).text)
        self.assertNotEqual(path,self.start_trial(self.client))
        self.assertEqual(self.scalar("select count(*) from simulations where status='pending'"),1)

    def test_real_offer_consent_and_stale_price_guard(self):
        self.add()
        path=f"/pg/{PID}/choose"
        form=dict(room=self.rid,bed=self.bed,version=1,move_in=today())
        self.assertIn("resume=booking",self.post(self.client,path,**form).location)
        self.post(self.owner,path,403,**form)
        self.post(self.student,path,409,**dict(form,room=self.rid+100))
        nonce=self.choose(self.student,PID,self.bed,self.rid)
        self.assertIn("12,300",self.student.get("/review-booking").text)
        self.post(self.owner,setup.ROOMS,**self.room(action="edit",room=self.rid,version=1,rent=7500))
        self.post(self.student,"/review-booking",409,terms="yes",nonce=nonce)
        self.assertEqual(self.scalar("select count(*) from bookings"),0)

    def test_comparison_and_search_respect_same_bed_date_and_price(self):
        tomorrow=(date.fromisoformat(today())+timedelta(days=1)).isoformat()
        self.add(available_from=tomorrow)
        self.post(self.owner,setup.ROOMS,**self.room(number="202",rent=9000))
        search=f"/explore?bookable=1&move_in={today()}&facility=Gym&sharing=Double"
        # Names remain available in the autocomplete even with no matching cards.
        card=f'data-home-id="{PID}"'
        self.assertIn(card,self.client.get(search+"&rent=8000").text)
        self.assertNotIn(card,self.client.get(search+"&rent=6000").text)
        results=self.client.get(search+"&rent=9000").text
        self.assertIn(card,results)
        self.assertIn("₹7,000",results)
        self.assertIn(tomorrow,results)
        self.post(self.client,"/compare",pg=PID,action="add",unit=self.rid)
        self.assertIn("₹12,300",self.client.get("/compare").text)
        self.assertIn("₹12,300",self.client.get(f"/pg/{PID}").text)
        self.post(self.client,"/compare",pg=PID,action="offer",unit=self.rid)
        self.client.get("/explore?move_in="+tomorrow)
        self.assertIn("₹12,300",self.client.get("/compare").text)

    def test_card_selection_idempotence_csrf_and_limit(self):
        c=self.actor(1)
        c.get("/")
        with c.session_transaction() as session:
            token=session["csrf"]
        def update(url,action,**data):
            return c.post(url,data=dict(csrf=token,**data),headers={"X-Nestly-Action":action})
        url=f"/pg/{PID}/save"
        self.assertEqual(c.post(url,headers={"X-Nestly-Action":"save"}).status_code,400)
        for _ in range(2):
            self.assertTrue(update(url,"save").json["saved"])
        self.assertEqual(c.get("/selections").json["saved"].count(PID),1)
        self.assertFalse(update(url,"save",remove=1).json["saved"])
        homes=[r[0] for r in self.db.execute("select id from pgs where status='approved' order by id limit 4")]
        for pg in homes[:3]:
            self.assertEqual(update("/compare","compare",pg=pg).status_code,200)
        self.assertEqual(update("/compare","compare",pg=homes[3]).status_code,409)
        self.assertEqual(c.get("/selections").json["compare"],homes[:3])

    def test_incomplete_legacy_rating_cannot_inflate_score_or_break_detail(self):
        self.db.execute("update food_ratings set taste=null where review=(select min(id) from reviews where pg=?)",(PID,))
        self.db.commit()
        p=details(self.db,self.db.execute("select * from pgs where id=?",(PID,)).fetchone())
        self.assertIsNone(p["score"])
        self.assertEqual(len(p["feedback"]),1)
        page=self.client.get(f"/pg/{PID}")
        self.assertEqual(page.status_code,200)
        self.assertEqual(page.text.count('class="verification"'),1)
        self.assertIn('1 approved review',page.text)

    def test_offline_record_balance_and_refund(self):
        self.add()
        self.reserve()
        self.change(self.owner,"accept")
        self.change(self.student,"confirm")
        record=dict(amount=5000,kind="deposit",direction="received",reference="ABC1",attest="yes")
        self.post(self.owner,self.path+"/record",**record)
        self.assertIn("₹7,300",self.student.get(self.path).text)
        self.post(self.owner,self.path+"/record",**dict(record,amount=2500,direction="refunded",reference="ABC2"))
        page=self.student.get(self.path).text
        self.assertIn("₹7,300",page)
        self.assertIn("₹2,500",page)
        self.assertIn("Partially refunded",page)
