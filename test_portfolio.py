"""Public portfolio isolation, inventory and real catalogue fallback."""
import importlib.util
import json
import os
import secrets
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import test_production
from inventory import today
from portfolio import first_visit
from portfolio_data import homes


class Portfolio(TestCase):
    post = test_production.ProductionBoundary.post

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, NESTLY_DATA_DIR=tmp.name, NESTLY_PORTFOLIO="1",
                         NESTLY_ADMIN_EMAIL='admin@qa.invalid', NESTLY_ADMIN_PASSWORD=secrets.token_urlsafe(24),
                         NESTLY_DEMO="0", VERCEL="", DATABASE_URL="", NESTLY_COOKIE_SECURE="0")
        env.start()
        self.addCleanup(env.stop)
        spec = importlib.util.spec_from_file_location("portfolio_app",Path(__file__).with_name("app.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.db = module.database()
        self.addCleanup(self.db.close)
        self.app = module.app
        self.app.testing = True
        self.c = self.app.test_client()

    def page(self, url, client=None):
        result = (client or self.c).get(url)
        self.assertEqual(result.status_code, 200, url)
        body = result.get_data(as_text=True)
        self.assertNotRegex(body.lower(), r"simulate booking|simulation|illustrative|verified resident</span>|practice account")
        return body

    def test_all_homes_photography_feedback_and_prices(self):
        self.assertIn("Recommended PGs", self.page("/"))
        listing = self.page("/explore")
        self.assertEqual(listing.count("Request booking"), 15)
        paths, bodies = set(), set()
        for pid,p in homes(today()).items():
            with self.subTest(pg=p["name"]):
                detail = self.page(f"/pg/{pid}")
                self.assertIn(p["name"],listing)
                self.assertIn(p["name"],detail)
                self.assertIn("Review booking",self.page(f"/pg/{pid}/rooms"))
                self.assertIn(f'{p["display_score"]}/100 Trust Score',detail)
                self.assertIsNone(p["score"])
                self.assertFalse(p["reviews"])
                self.assertTrue(8 <= len(p["feedback"]) <= 20)
                self.assertEqual(len(p["feedback"]), detail.count('data-stars="'))
                for note in p["feedback"]:
                    self.assertNotIn(note["body"],bodies)
                    bodies.add(note["body"])
                for photo in p["photos"]+p["sample_photos"]:
                    path = photo["path"]
                    self.assertNotIn(path, paths)
                    paths.add(path)
                    with self.c.get(path) as response:
                        self.assertEqual(response.status_code,200)
                self.post(self.c,f"/pg/{pid}/save")
                self.assertIn(p["name"],self.page("/my-stays?tab=saved"))
        self.assertEqual(len(paths),45)
        self.assertEqual(self.c.get("/simulation").status_code,404)

    def test_alias_search_both_directions(self):
        for q in ("Bengaluru","bangalore","BENGAL","Banga"):
            self.assertEqual(self.page("/explore?q="+q).count('data-home-id='),15)
        for q in ("Koramangala,+Bengaluru","BANGALORE+kora","Kora+Ben"):
            self.assertEqual(self.page("/explore?q="+q).count('data-home-id='),2)
        self.assertIn("Paper Kite",self.page("/explore?sharing=Four+or+more&rent=5800&bookable=1&facility=Meals"))
        self.assertIn("No homes match",self.page("/explore?rent=100"))

    def test_genuine_approval_unpublishes_every_portfolio_route(self):
        self.post(self.c,"/compare",pg=900001)
        self.db.execute("insert into users(name,email,password,role) values('A','a@qa.invalid','unused','owner')")
        self.db.execute("""insert into pgs(owner,name,city,locality,address,description,contact,food,safety,
                        rent,deposit,facilities,sharing,gender,rooms,status,demo)
                        values((select id from users where role='owner' limit 1),'Newly open','Bengaluru',
                        'Banashankari','High Street','New listing','a@qa.invalid','Meals','Gate',8000,9000,
                        'Wi-Fi','Double','Women',1,'approved',0)""")
        self.db.commit()
        for q in ("Bangalore","BENGALURU","bana,+Banga","ben"):
            html=self.page("/explore?q="+q)
            self.assertIn("Newly open",html)
            self.assertNotIn("Aster House",html)
        for path in ("/pg/900001","/my-stays","/my-stays/review","/pg/900001/rooms"):
            self.assertEqual(self.c.get(path).status_code,404)
        self.assertEqual(self.c.get("/selections").json["compare"],[])

    def book(self, client):
        draft = self.post(client,"/pg/900001/choose",room=9000010,bed=90000100,move_in=today(),version=1)
        self.assertIn("29,000",self.page(draft.location,client))
        with client.session_transaction() as s:
            nonce = s["portfolio_draft"]["nonce"]
        self.post(client,draft.location,status=400,terms="yes",nonce="expired")
        link=self.post(client,draft.location,terms="yes",nonce=nonce).location
        self.post(client,draft.location,status=409,terms="yes",nonce=nonce)
        return link

    def test_guest_isolation_receipt_and_release(self):
        other=self.app.test_client()
        link=self.book(self.c)
        self.assertIn("Request accepted",self.page(link))
        self.assertIn("Reserved",self.page("/pg/900001/rooms"))
        self.assertEqual(other.get(link).status_code,404)
        self.post(other,link,status=404,action="confirm")
        second=self.book(other)
        self.assertNotEqual(link,second)
        self.post(self.c,link,action="confirm")
        self.assertIn("Booking confirmed",self.page(link))
        self.post(self.c,link,status=409,action="confirm")
        self.post(self.c,link,action="cancel")
        self.assertIn("Cancelled",self.page("/my-stays"))
        self.assertNotIn("Reserved",self.page("/pg/900001/rooms"))
        self.assertIn("Reserved",self.page("/pg/900001/rooms",other))
        self.assertEqual(self.db.execute("select count(*) from bookings").fetchone()[0],0)

    def test_expiry_occupied_beds_and_forgery(self):
        self.assertEqual(self.c.post("/pg/900001/save").status_code,400)
        for bed in (90000101,90000120,90000200):
            self.post(self.c,"/pg/900001/choose",status=409,room=9000010,bed=bed,move_in=today(),version=1)
        link=self.book(self.c)
        state=json.loads(self.db.execute("select content from portfolio_spaces").fetchone()[0])
        state["bookings"][0]["until"]=0
        self.db.execute("update portfolio_spaces set content=?",(json.dumps(state),))
        self.db.commit()
        self.assertIn("Request expired",self.page(link))
        self.post(self.c,link,status=409,action="confirm")
        self.assertNotIn("Reserved",self.page("/pg/900001/rooms"))

    def test_enquiries_visit_notifications_and_favourites(self):
        self.post(self.c,"/pg/900003/save")
        self.post(self.c,"/my-stays/900003/enquiry",question="What meals are served?")
        self.post(self.c,"/my-stays/900003/enquiry",status=400,question="Past slot?",visit=today())
        self.post(self.c,"/my-stays/900003/enquiry",question="Can I visit?",visit=first_visit())
        self.post(self.c,"/my-stays/900003/enquiry",status=409,question="Again?",visit=first_visit())
        html=self.page("/my-stays?tab=enquiries")
        self.assertIn("menus rotate",html)
        self.assertIn("Visit scheduled",html)
        self.assertNotIn("Can I visit?",self.page("/my-stays?tab=enquiries",self.app.test_client()))
        self.assertIn("Mark all as read",self.page("/my-stays?tab=notifications"))
        self.post(self.c,"/my-stays?tab=notifications")
        self.assertNotIn("Mark all as read",self.page("/my-stays?tab=notifications"))
        self.assertEqual(self.c.get("/selections").json["saved"],[900003])
        for table in ("pgs","beds","bookings","reviews","favourites","notices","enquiries","pg_activity"):
            self.assertEqual(self.db.execute(f"select count(*) from {table}").fetchone()[0],0,table)

    def test_guest_comparison_and_room_choice(self):
        for pid in (900001,900002):
            self.post(self.c,"/compare",pg=pid)
        self.post(self.c,"/compare",action="offer",pg=900001,unit=9000011)
        self.post(self.c,"/compare",action="preference",priority="trust")
        page=self.page("/compare")
        self.assertIn("Highest Trust Score",page)
        self.assertIn("202 · Single",page)
        self.post(self.c,"/compare",status=409,action="offer",pg=900001,unit=9000020)
        self.assertIn("202 · Single",self.page("/compare"))

    def test_all_fifteen_guest_booking_cycles(self):
        for pid in homes(today()):
            c=self.app.test_client()
            self.post(c,f"/pg/{pid}/choose",room=pid*10,bed=pid*100,move_in=today(),version=1)
            with c.session_transaction() as session:
                nonce=session["portfolio_draft"]["nonce"]
            link=self.post(c,"/my-stays/review",terms="yes",nonce=nonce).location
            self.post(c,link,action="confirm")
            self.assertIn("Booking confirmed",self.page(link,c))
            self.post(c,link,action="cancel")
            self.assertIn("Booking cancelled",self.page(link,c))
        self.assertEqual(self.db.execute("select count(*) from bookings").fetchone()[0],0)
        self.assertEqual(self.db.execute("select count(*) from portfolio_spaces").fetchone()[0],15)

    def test_price_change_requires_new_selection(self):
        self.post(self.c,"/pg/900001/choose",room=9000010,bed=90000100,move_in=today(),version=1)
        with self.c.session_transaction() as s:
            nonce=s["portfolio_draft"]["nonce"]
        with patch.dict(homes(today())[900001], joining_fee=600):
            self.post(self.c,"/my-stays/review",status=409,nonce=nonce,terms="yes")
        self.assertEqual(self.db.execute("select count(*) from portfolio_spaces").fetchone()[0],0)
