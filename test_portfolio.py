"""Public portfolio isolation, inventory and real catalogue fallback."""
import importlib.util
import json
import os
import re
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
        self.post(self.c,"/my-stays/900003/enquiry",question="Can I visit?",visit=first_visit(),slot="15:00")
        self.post(self.c,"/my-stays/900003/enquiry",status=409,question="Again?",visit=first_visit(),slot="15:00")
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

    def test_single_disclosure_including_direct_visits(self):
        for path in ("/", "/pg/900001", "/compare", "/explore", "/pg/900001/rooms"):
            client=self.app.test_client()
            self.assertIn("homes and reviews are fictional",self.page(path,client))
            self.assertNotIn("welcome-note",self.page("/",client))
            self.assertNotIn("portfolio-strip",self.page(path,client))

    def collection(self, name):
        page=self.page("/")
        match=re.search(fr'<section id="{name}".*?data-total="(\d+)"(.*?)</section>',page,re.S)
        self.assertIsNotNone(match,name)
        return int(match[1]), self.ids(match[2]), match[2]

    @staticmethod
    def ids(html):
        return [int(x) for x in re.findall('data-home-id="([0-9]+)"',html)]

    def test_independent_collections_and_actual_history(self):
        groups={}
        shown=set()
        for name,count in (("recommended",15),("top",6),("budget",8),("featured",3)):
            total,preview,_=self.collection(name)
            group=groups[name]=self.ids(self.page("/explore?collection="+name+("&rent=10000" if name=="budget" else "")))
            self.assertEqual((total,len(group)),(count,count))
            if name=="recommended":
                self.assertEqual(preview[0],group[0])
                self.assertEqual(len({homes(today())[i]["locality"] for i in preview}),4)
                self.assertTrue(set(preview)<set(group))
            else:
                fresh=[i for i in group if i not in shown]
                self.assertEqual(preview,(fresh or group)[:4])
            shown.update(preview)
            if len(preview)<count:
                self.assertIn(f'all {count}',self.collection(name)[2])
        self.assertIn(900001,set(groups["top"]) & set(groups["budget"]) & set(groups["featured"]))
        self.assertLess(groups["top"].index(900005),groups["top"].index(900015))
        self.page("/explore")  # Clear the Budget collection preference before comparing ranks.
        with patch.dict(homes(today())[900001],featured=False):
            self.assertEqual(groups["recommended"],self.ids(self.page("/explore?collection=recommended")))
            self.assertEqual(self.collection("featured")[0],2)
        self.assertNotIn('id="recent"',self.page("/"))
        for pid in (900004,900002,900004):
            self.page(f"/pg/{pid}")
        self.assertEqual(self.ids(self.page("/explore?collection=recent")),[900004,900002])
        self.assertEqual(self.collection("recent")[1],[900004,900002])
        self.page("/explore?rent=7000&q=Peenya")
        self.assertEqual(self.collection("recommended")[1][0],900004)
        self.assertEqual(set(self.ids(self.page("/explore?collection=budget&rent=7000"))),{k for k,p in homes(today()).items() if p["rent"]<=7000})

    def test_budget_cap_and_explicit_urls(self):
        self.page("/explore?rent=8000")
        count,_,group=self.collection("budget")
        self.assertEqual(count,3)
        self.assertIn("collection=budget&amp;rent=8000",group)
        self.assertIn("₹8,000",group)
        for rent,n in ((8000,3),(10000,8),(8000,3),(10000,8)):
            url=f"/explore?collection=budget&rent={rent}"
            for client in (self.c,self.app.test_client()):
                html=self.page(url,client)
                self.assertIn(f'Budget · up to ₹{rent:,}',html)
                self.assertIn(f'value="{rent}"',html)
                self.assertEqual(len(self.ids(html)),n)
        capped=self.c.get("/explore?collection=budget&rent=12000",follow_redirects=True)
        self.assertIn("rent=10000",capped.request.url)
        self.assertIn("Remove Budget",capped.text)
        self.assertEqual(len(self.ids(capped.text)),8)
        self.assertIn("Who can stay",capped.text)
        self.assertNotIn('name="available"',capped.text)
        self.assertEqual(len(self.ids(self.page("/explore"))),15)
        self.assertEqual(self.collection("budget")[0],8)
        self.page("/explore?rent=100")
        self.assertNotIn('id="budget"',self.page("/"))

    def test_recent_offer_and_independent_choices(self):
        from datetime import date,timedelta
        day=(date.fromisoformat(today())+timedelta(days=14)).isoformat()
        self.post(self.c,"/pg/900001/save",unit=9000010)
        self.post(self.c,"/compare",pg=900001,unit=9000011,move_in=day)
        self.post(self.c,"/compare",pg=900002)
        self.page("/explore?q=Aster&sharing=Single&move_in="+day)
        self.page("/pg/900001/rooms?unit=9000011&move_in="+day)
        for group in ("recent","recommended"):
            _,ids,html=self.collection(group)
            self.assertEqual(ids[0],900001)
            for text in ("unit=9000011","11,050","31,550"):
                self.assertIn(text,html)
        self.assertIn(day,self.collection("recent")[2])
        self.assertNotIn(day,self.collection("recommended")[2])
        self.assertIn("Room 202",self.collection("recent")[2])
        self.page("/pg/900001?unit=9000010")
        self.assertIn("29,000",self.collection("recent")[2])
        self.assertIn("29,000",self.page("/my-stays?tab=saved"))
        self.assertIn("31,550",self.page("/compare"))
        with self.c.session_transaction() as session:
            session["recent"]=[900001]
        self.assertIn("Aster House",self.collection("recent")[2])

    def test_recent_revalidates_and_recommended_obeys_query(self):
        from datetime import date,timedelta
        future=(date.fromisoformat(today())+timedelta(days=14)).isoformat()
        self.page("/explore?sharing=Double")
        self.assertIn("11,050",self.page("/explore?collection=recommended&q=Aster&sharing=Single&move_in="+future))
        url="/pg/900001?unit=9000011&move_in="+future
        self.page(url)
        with patch.dict(homes(today())[900001],joining_fee=900):
            self.assertIn("Price changed",self.collection("recent")[2])
            self.assertIn("costs changed",self.page(url+"&from_group=recent"))
        self.page("/pg/900001?unit=9000011&move_in="+today())
        row=self.collection("recent")[2]
        self.assertIn("Review availability",row)
        self.assertNotIn("9,500",row)
        self.assertEqual(self.c.get("/pg/900001?move_in=not-a-date").status_code,400)
        self.assertEqual(self.c.get("/pg/900001/rooms?move_in=2026-02-30").status_code,400)

    def test_no_discovery_date_or_stale_session_limit(self):
        with self.c.session_transaction() as s:
            s["move_date"]=today()
        for path in ("/","/explore?move_in=invalid","/explore?move_in="+today()):
            page=self.page(path)
            self.assertIn("City, locality or PG name",page)
            self.assertNotIn("type=\"date\"",page)
            self.assertNotIn("Move by ",page)
            self.assertNotIn("move_in=",page)
            self.assertNotIn(">View details<",page)
            if path!="/":
                self.assertEqual(len(self.ids(page)),15)
        with self.c.session_transaction() as s:
            self.assertNotIn("move_date",s)
        self.assertNotIn("panel-date",self.page("/pg/900001"))
        self.post(self.c,"/pg/900001/save",unit=9000010,move_in=today())
        self.assertIn(today(),self.page("/my-stays?tab=saved"))
        fresh=self.page("/pg/900001/rooms?unit=9000010")
        self.assertIn('name="move_in" type="date" required min="'+today()+'" value=""',fresh)
        self.assertIn('type="date"',self.page("/pg/900001/rooms"))

    def test_activity_requires_action_and_never_implies_login(self):
        for path in ("/","/explore","/pg/900001","/pg/900001/rooms"):
            header=self.page(path).split("</header>")[0]
            self.assertIn('class="account-menu guest"',header)
            self.assertNotIn('class="unread"',header)
            self.assertNotIn('href="/profile"',header)
            self.assertIn('href="/register?role=owner"',header)
            self.assertIn('href="/compare" data-compare-link',header)
            self.assertNotIn("My bookings",header)
            self.assertNotIn("Dashboard",header)
            self.assertIn('class="activity-link" hidden',header)
            self.assertFalse(self.c.get("/selections").json["activity"])
        self.post(self.c,"/compare",pg=900001)
        self.assertFalse(self.c.get("/selections").json["activity"])
        self.post(self.c,"/pg/900001/save",unit=9000011)
        self.assertTrue(self.c.get("/selections").json["activity"])
        self.assertIn("31,550",self.page("/my-stays"))
        self.assertNotIn("account-menu member",self.page("/"))
        self.assertFalse(self.app.test_client().get("/selections").json["activity"])
        self.post(self.c,"/pg/900001/save",remove=1)
        self.assertFalse(self.c.get("/selections").json["activity"])
        self.post(self.c,"/my-stays/900001/enquiry",question="What is the rent?")
        self.assertTrue(self.c.get("/selections").json["activity"])
        self.assertIn("What is the rent?",self.page("/my-stays"))

    def test_shared_discovery_filters_and_single_search(self):
        panels=[]
        for url in ("/", "/explore"):
            html=self.page(url)
            form=html.split('role="search"',1)[1].split('</form>',1)[0]
            self.assertEqual(form.count('name="q"'),1)
            self.assertNotIn('name="move_in"',form)
            panel=form.split('class="filter-panel"',1)[1].split('</details>',1)[0]
            for key in ('rent','sharing','gender','bookable','score','facility','origin','distance'):
                self.assertIn(f'name="{key}"',panel)
            panels.append(panel)
            footer=html.split('<footer>')[1]
            for link in ('/trust','/explore','/register?role=owner'):
                self.assertIn(f'href="{link}"',footer)
        self.assertEqual(*panels)

    def test_primary_navigation_for_empty_and_selected_comparison(self):
        for url in ("/", "/explore", "/compare"):
            nav=self.page(url).split("<nav ")[1].split("</nav>")[0]
            self.assertEqual(nav.count("<a "),3)
            self.assertIn('href="'+url+'" '+('data-compare-link ' if url=="/compare" else '')+'aria-current=page',nav)
            self.assertIn("data-count></span>",nav)
        self.post(self.c,"/compare",pg=900001)
        self.assertIn("data-count>1</span>",self.page("/"))
        self.assertIn("data-count></span>",self.app.test_client().get("/").text)

    def test_same_origin_home_links_and_direct_arrivals(self):
        url="/pg/900001?from_group=budget"
        self.assertIn('class="welcome-note"',self.page(url))
        self.assertNotIn('class="welcome-note"',self.page(url))
        self.assertIn('href="/#budget-900001" data-back',self.c.get(url,headers={"Referer":"http://localhost/"}).text)
        self.assertIn('href="/explore" data-back',self.c.get(url,headers={"Referer":"https://other.invalid/"}).text)
        self.assertIn('href="/explore" data-back',self.c.get("/pg/900001?from_group=//other.invalid",headers={"Referer":"http://localhost/"}).text)

    def test_review_records_and_self_catering(self):
        from model import FOOD
        from portfolio_data import AREAS, LISTINGS
        import portfolio_data
        self.assertEqual({r[2] for r in LISTINGS},set(AREAS))
        bodies={r["body"] for p in homes(today()).values() for r in p["feedback"]}
        self.assertEqual(len(bodies),155)
        self.assertLess(sum(10<=len(body.split())<20 for body in bodies),len(bodies)//2)
        self.assertGreater(len({i for p in homes(today()).values() for i,r in enumerate(p["feedback"]) if "photo" in r}),4)
        for pid in (900007,900011):
            p=homes(today())[pid]
            self.assertIsNone(p["display_food_score"])
            self.assertIsNone(p["presentation_parts"]["Food quality"])
            self.assertFalse(any(k in r for r in p["feedback"] for k in FOOD))
            html=self.page("/pg/"+str(pid))
            self.assertIn("Self-catering",html)
            self.assertNotIn("Food quality",html)
            self.assertNotIn("Hygiene",html)
            self.assertLess(html.index('id="trust-score"'),html.index('id="reviews"'))
            self.post(self.c,"/compare",pg=pid)
        self.assertGreaterEqual(self.page("/compare").count("Self-catering"),4)
        with patch.object(portfolio_data,"LISTINGS",tuple(reversed(LISTINGS))):
            self.assertIn("km straight-line distance",self.page("/explore?origin=Whitefield&sort=distance"))
            self.assertEqual(AREAS["Whitefield"],(12.9698,77.75))

    def test_registered_visitor_dashboard_totals(self):
        link=self.book(self.c)
        self.post(self.c,link,action="confirm")
        self.post(self.c,"/my-stays/900001/enquiry",question="What is the monthly rent?")
        self.post(self.c,"/register",name="Meera",email="guest@qa.invalid",role="student",password=secrets.token_urlsafe(16))
        dashboard=self.page("/dashboard")
        for metric in ("1</b> <span>My bookings</span>","1</b> <span>Enquiries and visits</span>","3</b> <span>Unread updates</span>"):
            self.assertIn(metric,dashboard)
        self.post(self.c,"/my-stays?tab=notifications")
        self.assertIn("0</b> <span>Unread updates</span>",self.page("/dashboard"))

    def test_room_quote_survives_save_compare_and_login(self):
        from datetime import date,timedelta
        day=(date.fromisoformat(today())+timedelta(days=14)).isoformat()
        password=secrets.token_urlsafe(20)
        self.post(self.c,"/register",name="Aditi",email="student@qa.invalid",role="student",password=password)
        self.post(self.c,"/logout")
        self.post(self.c,"/pg/900001/save",unit=9000011,move_in=day)
        self.post(self.c,"/compare",pg=900001)
        self.post(self.c,"/compare",pg=900002)
        self.page("/explore?sharing=Double")
        self.post(self.c,"/pg/900001/choose",room=9000011,bed=90000110,move_in=day,version=1)
        redirect=self.post(self.c,"/login?resume=portfolio",email="student@qa.invalid",password=password)
        self.assertEqual(redirect.location,"/my-stays/review")
        for path in ("/my-stays?tab=saved","/compare","/pg/900001","/my-stays/review"):
            page=self.page(path)
            for label in ("11,050","31,550",day):
                self.assertIn(label,page,path)
        self.assertIn("won’t reserve a real bed",self.page("/my-stays/review"))
        self.post(self.c,"/pg/900001/save",unit=9000011,quote="stale",status=409)
        with patch.dict(homes(today())[900001],joining_fee=900):
            self.assertIn("Costs changed",self.page("/compare"))
            self.assertEqual(self.c.get("/my-stays/review").status_code,409)
            self.assertIn("31,950",self.page("/my-stays?tab=saved"))
        self.assertIn("chosen room isn’t available",self.page("/pg/900001?move_in="+today()))

    def test_room_questions_and_visits(self):
        from portfolio import reply
        with self.app.test_request_context("/"):
            self.app.preprocess_request()
            p=homes(today())[900001]
            self.assertIn("₹19,000",reply(p,"Security deposit?"))
            self.assertNotIn(p["safety"],reply(p,"Security deposit?"))
            self.assertIn("₹9,500",reply(p,"Monthly rent?"))
            self.assertNotIn("₹",reply(p,"Coffee?"))
            self.assertNotIn("beds",reply(p,"Is coffee available?"))
            self.assertIn("15:00",reply(p,"Can I visit in the afternoon?"))
        url="/my-stays/900001/enquiry"
        self.post(self.c,url,status=400,visit=first_visit())
        self.post(self.c,url,status=400,visit=first_visit(),slot="03:00")
        redirect=self.post(self.c,url,visit=first_visit(),slot="10:00",unit=9000011,
                           question="Monthly rent, security deposit, safety, meals and coffee?")
        change="/my-stays/visit/"+redirect.location.split("#")[-1]
        html=self.page("/my-stays?tab=enquiries")
        for label in ("10:00 IST","11,050","20,000","31,550",p["safety"],p["food"],"Coffee service"):
            self.assertIn(label,html)
        self.post(self.app.test_client(),change,status=404,action="cancel")
        self.post(self.c,change,action="reschedule",visit=first_visit(),slot="17:30")
        self.assertIn("17:30 IST",self.page("/my-stays?tab=enquiries"))
        self.post(self.c,change,action="cancel")
        self.assertIn("Visit cancelled",self.page("/my-stays?tab=enquiries"))
        self.post(self.c,change,action="reschedule",visit=first_visit(),slot="10:00",status=409)

    def test_simultaneous_requests_same_guest_reserve_once(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        self.post(self.c,"/pg/900001/choose",room=9000010,bed=90000100,move_in=today(),version=1)
        with self.c.session_transaction() as session:
            form=dict(terms="yes",nonce=session["portfolio_draft"]["nonce"],csrf=session["csrf"])
        key=self.app.config["SESSION_COOKIE_NAME"]
        cookie=self.c.get_cookie(key).value
        barrier=Barrier(2)
        def send(_):
            visitor=self.app.test_client()
            visitor.set_cookie(key,cookie)
            barrier.wait(timeout=10)
            return visitor.post("/my-stays/review",data=form).status_code
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(send,range(2))),[302,409])
        state=json.loads(self.db.execute("select content from portfolio_spaces").fetchone()[0])
        self.assertEqual(len(state["bookings"]),1)
        self.assertEqual(len(state["alerts"]),1)
        self.assertEqual(self.db.execute("select count(*) from bookings").fetchone()[0],0)

    def test_return_before_javascript_keeps_filters_and_origin(self):
        query="?q=Bangalore&facility=Wi-Fi&facility=Meals&sort=initial"
        url="/pg/900001"
        result=self.c.get(url,headers={"Referer":"http://localhost/explore"+query})
        self.assertIn('href="/explore'+query.replace("&","&amp;")+'#home-900001" data-back',result.text)
        self.assertIn('id="home-900001"',self.page("/explore"+query))
        for origin in ("https://unrelated.invalid/explore","http://localhost/compare"):
            page=self.c.get(url,headers={"Referer":origin+query})
            self.assertIn('href="/explore" data-back',page.text)
            self.assertNotIn("unrelated.invalid",page.text)
