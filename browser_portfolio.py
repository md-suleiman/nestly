"""Walk from Home in Chrome. Optional --live mode only operates on portfolio pages."""
import logging
import os
import secrets
import sys
import tempfile
import threading

from playwright.sync_api import sync_playwright, expect
from werkzeug.serving import make_server
from browser_customer import Journey
from inventory import today
from portfolio import first_visit

WIDTHS = (320,360,390,768,1024,1440,1920)


class PortfolioJourney(Journey):
    def check(self,p,name,selector=None):
        expect(p.locator(".portfolio-strip")).to_contain_text("Fictional homes and reviews")
        text=p.locator("body").inner_text().casefold()
        assert not any(x in text for x in ("simulat","demo student","illustrative","seeded catalogue","practice account","verified resident")),name
        p.wait_for_load_state("load")
        original=p.viewport_size
        for w in WIDTHS:
            p.set_viewport_size(dict(width=w,height=860))
            overflow=p.evaluate("""() => document.documentElement.scrollWidth-innerWidth""")
            assert overflow<=1,(name,w,overflow)
        p.set_viewport_size(original)
        self.capture(p,name,selector,mobile=True)
        print("PASS",name,flush=True)

    def run(self,all_homes):
        p=self.start()
        p.set_default_timeout(45000)
        self.check(p,"01-home")
        self.check(p,"02-cards",".collection")
        self.fill(p,q="Bengaluru, Kora")
        self.button(p,"Search PGs")
        expect(p.locator(".pgcard")).to_have_count(2)
        self.fill(p,q="bangalore",rent=10000)
        p.locator(".filter-panel summary").click()
        p.locator('input[value="Wi-Fi"]').check()
        self.button(p,"Apply filters")
        # The new form can be visible before its deferred change listener is installed.
        # Wait for the actual filter navigation and assets before testing automatic sorting.
        p.wait_for_load_state("load")
        expect(p.locator("html")).to_have_class("js")
        expect(p.locator(".filters [name=rent]")).to_have_value("10000")
        expect(p.locator('input[value="Wi-Fi"]')).to_be_checked()
        assert 0<p.locator(".pgcard").count()<15
        with p.expect_navigation():
            p.locator("[name=sort]").select_option("initial")
        totals=[int(x.split("₹")[-1].replace(",","")) for x in p.locator(".move-cost").all_inner_texts()]
        assert totals and totals==sorted(totals)
        expect(p.locator("[name=sort]")).to_have_value("initial")
        self.link(p.locator("header"),"Explore PGs")
        expect(p.locator(".pgcard")).to_have_count(15)
        expect(p.locator(".pgcard a.button",has_text="Request booking")).to_have_count(15)
        self.check(p,"03-explore")
        cards=p.locator(".pgcard")
        names=cards.locator("h3").all_inner_texts()
        assert len(set(names))==15
        paths=set()
        for name in names if all_homes else names[:1]:
            self.link(cards.filter(has_text=name),"View details")
            expect(p.locator("h1")).to_have_text(name)
            p.wait_for_function("() => Array.from(document.querySelectorAll('.gallery-layout img')).every(i=>i.complete&&i.naturalWidth)")
            photos=p.locator(".gallery-layout img").evaluate_all("els=>els.map(i=>i.src)")
            assert len(set(photos))==3 and not set(photos)&paths,name
            paths.update(photos)
            assert 8<=p.locator(".review-item").count()<=20
            if name==names[0]:
                self.check(p,"04-detail")
                p.locator(".gallery-main").click()
                p.locator('[data-step="1"]').click()
                self.check(p,"05-gallery")
                p.keyboard.press("Escape")
                self.check(p,"06-reviews","#reviews")
                self.check(p,"07-feedback","#review-list")
                p.locator("#review-list summary").first.click()
                p.locator("#review-order").select_option("low")
                p.locator("#review-filter").select_option("4")
                assert p.locator(".review-item:visible:not([data-stars='4'])").count()==0
                self.check(p,"08-trust","#trust-score")
            if all_homes:
                p.locator(".listing a.button:visible",has_text="Request booking").first.click()
                assert p.locator(".bed-option input:enabled").count()>0
                self.link(p.locator("header"),"Explore PGs")
            else:
                p.go_back()
        print("Checked",len(paths),"distinct gallery sources",flush=True)
        first=cards.filter(has_text="Aster House")
        first.locator("button.save-control").click()
        expect(first.locator(".save-control")).to_have_attribute("aria-pressed","true")
        for name in ("Aster House","Sampige House"):
            button=cards.filter(has_text=name).locator(".compare-control")
            button.click()
            expect(button).to_have_attribute("aria-pressed","true")
        p.locator('header [href="/compare"]').click()
        expect(p.locator(".compare-heads article")).to_have_count(2)
        self.check(p,"09-compare")
        p.locator('[name=priority]').select_option('trust')
        expect(p.locator(".match-panel")).to_contain_text("Highest Trust Score")
        p.reload()
        expect(p.locator(".compare-heads article")).to_have_count(2)
        self.link(p.locator(".folio-nav"),"Saved PGs")
        expect(p.locator(".pgcard")).to_have_count(1)
        self.check(p,"10-saved")
        self.link(p.locator(".pgcard"),"View details")
        self.link(p.locator("aside"),"Ask a question")
        self.fill(p,question="What meals are included?")
        self.button(p,"Send enquiry")
        expect(p.locator("main")).to_contain_text("Three meals")
        p.locator(".message-grid a",has_text="Select room").first.click()
        p.locator('a[data-intent="visit"]').click()
        self.fill(p,question="Can I visit in the afternoon?",visit=first_visit())
        self.button(p,"Send enquiry")
        expect(p.locator("main")).to_contain_text("Visit scheduled")
        self.check(p,"11-enquiries")
        self.link(p.locator("header"),"Explore PGs")
        self.link(first,"Request booking")
        self.check(p,"12-rooms")
        self.check(p,"12-select-bed",".bed-option")
        room=p.locator(".choice").first
        room.locator(".bed-option input:enabled").first.check()
        room.locator("[name=move_in]").fill(today())
        self.button(room,"Review booking")
        self.check(p,"13-review-costs")
        expect(p.locator("main")).to_contain_text("29,000")
        p.locator("[name=terms]").check()
        self.button(p,"Send booking request")
        expect(p.locator("h1")).to_have_text("Request accepted")
        self.check(p,"14-accepted")
        self.button(p,"Confirm booking")
        expect(p.locator("h1")).to_have_text("Booking confirmed")
        self.check(p,"15-confirmed")
        p.reload()
        expect(p.locator("h1")).to_have_text("Booking confirmed")
        self.link(p.locator(".folio-nav"),"My bookings")
        self.check(p,"16-bookings")
        p.locator('.folio-nav a[href*="notifications"]').click()
        self.check(p,"17-notifications")
        self.button(p,"Mark all as read")
        expect(p.locator(".folio-nav")).not_to_contain_text("Notifications (")
        self.link(p.locator(".folio-nav"),"My bookings")
        self.link(p,"View booking")
        p.locator(".cancel-stay summary").click()
        self.button(p,"Confirm cancellation")
        expect(p.locator("h1")).to_have_text("Booking cancelled")
        self.check(p,"18-cancelled")
        self.link(p.locator("main"),"Select room")
        expect(p.locator(".bed-option input").first).to_be_enabled()
        self.link(p.locator("header"),"Home")
        expect(p.locator("main")).to_contain_text("Recently viewed")
        assert not self.errors,self.errors
        p.close()
        print("PASS portfolio booking, cancellation and interactions at",self.width,"layout widths",WIDTHS)


if __name__=="__main__":
    live="--live" in sys.argv
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        if live:
            origin="https://nestlypg.vercel.app"
        else:
            os.environ.update(NESTLY_DEMO="0",NESTLY_PORTFOLIO="1",NESTLY_DATA_DIR=tmp,
                              DATABASE_URL="",VERCEL="",NESTLY_COOKIE_SECURE="0",OPENAI_API_KEY="",
                              NESTLY_ADMIN_EMAIL="admin@qa.invalid",NESTLY_ADMIN_PASSWORD=secrets.token_urlsafe(24))
            from app import app
            logging.getLogger("werkzeug").setLevel(logging.ERROR)
            server=make_server("127.0.0.1",0,app,threaded=True)
            threading.Thread(target=server.serve_forever,daemon=True).start()
            origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with pw.chromium.launch(channel="chrome") as browser:
                walk=PortfolioJourney(browser,origin,sys.argv[1],int(sys.argv[2]))
                walk.run("--quick" not in sys.argv)
        finally:
            if not live:
                server.shutdown()
                server.server_close()
