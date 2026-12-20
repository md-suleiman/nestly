"""Run with a separately imported Flask app, never the test suite's development routes."""
import importlib.util
from inventory import today
from pathlib import Path
import re
import secrets
import os
import tempfile
from unittest import TestCase
from unittest.mock import patch

from werkzeug.security import generate_password_hash
from model import connect, init


class ProductionBoundary(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env=patch.dict(os.environ,NESTLY_DATA_DIR=tmp.name,NESTLY_DEMO="0",NESTLY_PORTFOLIO="0",VERCEL="",
                       DATABASE_URL="",NESTLY_COOKIE_SECURE="0",OPENAI_API_KEY="")
        env.start()
        self.addCleanup(env.stop)
        self.password=secrets.token_urlsafe(22)
        self.db=db=connect(Path(tmp.name)/"nestly.sqlite3")
        self.addCleanup(db.close)
        # Existing development rows deliberately remain in the same database.
        init(db,True,self.password)
        self.count=db.execute("select count(*) from pgs where demo=1").fetchone()[0]
        self.assertGreaterEqual(self.count,9)
        for role in ("admin","owner","student"):
            db.execute("insert into users(name,email,password,role) values(?,?,?,?)",
                       (role,role+"@qa.invalid",generate_password_hash(self.password),role))
        db.commit()
        spec=importlib.util.spec_from_file_location("production_app",Path(__file__).with_name("app.py"))
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.app=module.app
        self.app.testing=True

    def test_static_cache_is_limited_to_public_assets(self):
        c = self.app.test_client()
        for path in ("/static/market.css?v=1", "/static/product.js?v=1",
                     "/static/images/hero.jpg", "/static/fonts/dm-sans.ttf"):
            with c.get(path) as result:
                self.assertEqual(result.status_code, 200)
                self.assertTrue(result.cache_control.public)
                self.assertEqual(result.cache_control.max_age, 86400)
                self.assertNotIn("Set-Cookie", result.headers)
                etag = result.headers["ETag"]
            with c.get(path, headers={"If-None-Match": etag}) as cached:
                self.assertEqual(cached.status_code, 304)
                self.assertEqual(cached.cache_control.max_age, 86400)
        for path in ("/", "/login", "/dashboard", "/static/images/room1.jpg",
                     "/static/missing.jpg"):
            with c.get(path) as result:
                self.assertTrue(result.cache_control.private, path)
                self.assertTrue(result.cache_control.no_store, path)
                if path.startswith("/static/"):
                    self.assertEqual(result.status_code, 404)

    def post(self,c,url,status=302,**data):
        c.get("/")
        with c.session_transaction() as s:
            data["csrf"]=s["csrf"]
        response=c.post(url,data=data)
        self.assertEqual(response.status_code,status,url)
        return response

    def login(self,role):
        c=self.app.test_client()
        self.post(c,"/login",email=role+"@qa.invalid",password=self.password)
        return c

    def test_old_accounts_sessions_and_direct_routes(self):
        c=self.app.test_client()
        with c.session_transaction() as s:
            s.update(uid=1,trial_key="retired",trial_role="owner",compare=[1],draft={"pg":1})
        for url in ["/","/explore","/compare","/trust","/login","/register","/recover"]:
            response=c.get(url)
            self.assertEqual(response.status_code,200)
            self.assertNotRegex(response.text.lower(),r"/simulation|illustrative|simulated|sample feedback|practice account|aster house")
        self.assertIn("No PGs listed yet",c.get("/").text)
        self.assertEqual(c.get("/selections").json,dict(compare=[],user="",saved=[],activity=False))
        for path in ["/simulation","/simulation/1","/pg/1","/pg/1/rooms","/practice-media/old.jpg","/static/images/room1.jpg"]:
            self.assertEqual(c.get(path).status_code,404,path)
        for path in ["/pg/1/practice-photo","/pg/1/practice-review","/simulation/1/switch"]:
            self.post(c,path,404)
        self.post(c,"/pg/1/choose",404,room=1,bed=1,version=1,move_in=today())
        self.post(c,"/login",200,email="student@nestly.example",password=self.password)
        self.assertEqual(c.get("/dashboard").status_code,302)
        self.post(c,"/compare",404,pg=1)
        self.assertEqual(self.db.execute("select count(*) from pgs where demo=1").fetchone()[0],self.count)
        admin=self.login("admin")
        self.post(admin,"/admin/listing/1",404,action="approved")
        self.assertNotIn("Aster House",admin.get("/dashboard").text)

    def test_recovery_codes_single_use_and_sessions(self):
        student=self.login("student")
        existing=self.login("student")
        self.post(student,"/profile/recovery",400,password=secrets.token_hex(8))
        def generate():
            page=self.post(student,"/profile/recovery",200,password=self.password)
            self.assertIn("no-store",page.headers["Cache-Control"])
            return re.search('id="recovery-code">([a-f0-9]{32})<',page.text)[1]
        old=generate()
        new=generate()
        self.assertNotEqual(self.db.execute("select digest from recovery_codes").fetchone()[0],new)
        guest=self.app.test_client()
        password=secrets.token_urlsafe(22)
        self.post(guest,"/recover",400,code=old,password=password,email="student@qa.invalid")
        self.post(guest,"/recover",400,code=new,password=password,email="owner@qa.invalid")
        self.post(guest,"/recover",400,code=new,password=password[:4],email="student@qa.invalid")
        self.post(guest,"/recover",code=new,password=password,email="student@qa.invalid")
        self.post(guest,"/recover",400,code=new,password=password,email="student@qa.invalid")
        self.assertEqual(existing.get("/profile").status_code,302)
        self.assertEqual(student.get("/profile").status_code,302)
        self.post(guest,"/login",email="student@qa.invalid",password=password)

    def test_ownership_document_is_private_and_gates_approval(self):
        admin,owner,student=map(self.login,("admin","owner","student"))
        listing=dict(name="Maple Court",city="Pune",address="1 Church St",locality="Camp",food="Kitchen",
                     safety="Secure gate",contact="office@qa.invalid",description="House near college",
                     rent=8000,deposit=4000,rooms=1,rules="Quiet after 10 pm")
        photo=Path("static/images/room1.jpg")
        with photo.open('rb') as f:
            self.post(owner,"/owner/new",400,**listing,images=f)
        with photo.open('rb') as f,photo.open('rb') as proof:
            self.post(owner,"/owner/new",**listing,images=f,proof=proof)
        pid,filename=self.db.execute("select pg,proof from listing_profiles").fetchone()
        self.assertEqual(self.db.execute("select count(*) from pgs where demo=0").fetchone()[0],1)
        for c in (student,owner):
            self.assertEqual(c.get(f"/admin/ownership/{pid}").status_code,403)
            self.assertEqual(c.get("/media/"+filename).status_code,404)
        evidence=admin.get(f"/admin/ownership/{pid}")
        self.assertEqual(evidence.mimetype,"image/jpeg")
        self.assertIn("no-store",evidence.headers["Cache-Control"])
        self.post(admin,f"/admin/listing/{pid}",409,action="approved")
        self.post(admin,f"/admin/listing/{pid}",400,action="rejected")
        self.post(admin,f"/admin/listing/{pid}",action="rejected",feedback="Clarify address")
        self.assertIn("Clarify address",owner.get("/dashboard").text)
        self.post(owner,f"/owner/{pid}/edit",**listing)
        self.post(admin,f"/admin/contacts/{pid}/verify",decision="verify",contact=listing['contact'])
        self.post(admin,f"/admin/listing/{pid}",action="approved")
        self.assertIn("Maple Court",student.get("/explore").text)
        page=student.get(f"/pg/{pid}").text
        self.assertNotIn(listing["contact"],page)
        self.assertIn("Contact owner",page)
        self.assertNotIn("Request booking",page)
        self.post(owner,f"/owner/{pid}/edit",**dict(listing,address="New address"))
        self.post(admin,f"/admin/listing/{pid}",409,action="approved")
