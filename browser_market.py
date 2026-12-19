"""Production policy, empty catalogue and two approved homes on disposable local SQLite."""
import logging
import os
import secrets
import sys
import tempfile
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from browser_customer import Journey, ROOT

WIDTHS=(320,360,390,768,1024,1440,1920)


class Marketplace(Journey):
    def capture(self,p,name,selector=None,mobile=False):
        original=p.viewport_size
        for width in WIDTHS:
            p.set_viewport_size(dict(width=width,height=900))
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(name,width)
        p.set_viewport_size(original)
        for forbidden in ["illustrative","simulat","demo ","practice account","fictional","sample feedback","seeded catalogue"]:
            assert forbidden not in p.locator('body').inner_text().lower(),(name,forbidden)
        super().capture(p,name,selector,mobile)

    def launch(self,admin,password):
        assert self.origin.startswith('http://127.0.0.1:')
        o=self.start()
        switching = "--switch" in sys.argv
        if switching:
            assert o.locator("body[data-catalogue]").is_visible()
            self.link(o,"Explore PGs")
            assert o.locator(".pgcard").count()==15
            self.link(o,"Nestly home")
        else:
            assert o.locator('.opening').is_visible() and not o.locator('.pgcard').count()
            self.capture(o,'01-home',mobile=True)
            self.link(o,"Explore PGs")
            self.capture(o,'02-search',mobile=True)
            assert o.locator('.opening').is_visible()
            assert not o.locator('[data-compare-link]').is_visible()
            o.goto(self.origin+'/compare')  # Empty state remains available via a bookmark.
            self.capture(o,'03-compare-empty')
            self.link(o,'Nestly home')
        self.link(o,"List your PG")
        old=secrets.token_urlsafe(24)
        self.fill(o,name="Anu",email="owner-two@qa.invalid",password=old)
        self.button(o,"Create account")
        self.header_check(o,"owner")
        self.menu(o,"View profile")
        o.locator("#recovery summary").click()
        self.fill(o.locator("#recovery"),password=old)
        self.button(o,"Create recovery code")
        code=o.locator("#recovery-code").inner_text()
        self.logout(o)
        self.link(o,"Log in")
        self.link(o,"Forgot password?")
        new=secrets.token_urlsafe(24)
        self.fill(o,email="owner-two@qa.invalid",code=code,password=new)
        self.button(o,"Reset password")
        self.fill(o,email="owner-two@qa.invalid",password=new)
        self.button(o,"Log in")
        self.link(o,"Add PG")
        self.fill(o,name="Olive Place",city="Bangalore",locality="Peenya",address="2 College Road",
                  contact="manager@qa.invalid",description="Student rooms with a rooftop terrace.",
                  food="Common kitchen",safety="Night security",rent=7000,deposit=20000)
        o.locator("[name=proof]").set_input_files(ROOT/"static/images/room3.jpg")
        o.locator("[name=images]").set_input_files(ROOT/"static/images/room2.jpg")
        self.button(o,"Submit for verification")
        self.link(o,"Add room")
        for number,rent,deposit in [('A',7000,20000),('B',8000,4000)]:
            form=o.locator("#new-room")
            if number=='B':
                form.locator("summary").click()
            self.fill(form,number=number,category="Courtyard "+number,capacity=2,rent=rent,deposit=deposit,
                      fees=0,terms="Refundable after inspection",cancellation="Cancel before move-in")
            self.button(form,"Create room and beds")
        a=self.start()
        self.login(a,admin,password)
        self.header_check(a,"admin")
        self.link(a,"Listings")
        a.locator("#listings summary").filter(has_text="Owner and contact").click()
        self.button(a,"Confirm owner and email")
        self.button(a,"Verify & activate")
        self.logout(a)
        self.link(a,"Explore PGs")
        assert not a.locator("body[data-catalogue]").count()
        assert a.locator(".pgcard").count()==1
        def price(order,total):
            a.wait_for_selector('html.js [name=sort]')
            with a.expect_navigation():
                a.locator('[name=sort]').select_option(order)
            assert total in a.locator(".pgcard").inner_text()
        price('initial','12,000')
        price('price','27,000')
        price('initial','12,000')
        self.link(a.locator(".pgcard"),"Request booking")
        assert "Room B" in a.locator(".choice").first.inner_text()
        o.close()
        a.close()
        self.genuine(admin,password,"Olive Place")
        print("PASS", "portfolio switch" if switching else "empty launch", "code recovery, two verified homes, ordered room offers, all seven widths")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        for key in ('DATABASE_URL','VERCEL','NESTLY_COOKIE_SECURE'):
            os.environ.pop(key,None)
        admin='admin@qa.invalid'
        password=secrets.token_urlsafe(24)
        os.environ.update(NESTLY_DATA_DIR=tmp,NESTLY_DEMO="0",NESTLY_PORTFOLIO="1" if "--switch" in sys.argv else "0",OPENAI_API_KEY="",
                          NESTLY_ADMIN_EMAIL=admin,NESTLY_ADMIN_PASSWORD=password)
        from app import app, DEMO
        assert not DEMO
        logging.getLogger("werkzeug").setLevel(logging.ERROR)
        server=make_server("127.0.0.1",0,app,threaded=True)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            browser=pw.chromium.launch(channel="chrome")
            walk=Marketplace(browser,"http://127.0.0.1:"+str(server.server_port),
                             sys.argv[1] if len(sys.argv)>1 else None,int(sys.argv[2]) if len(sys.argv)>2 else 1440)
            walk.launch(admin,password)
            browser.close()
        finally:
            server.shutdown()
            server.server_close()
