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

WIDTHS = (320,360,375,390,430,768,1024,1279,1280,1363,1366,1440,1920)


class PortfolioJourney(Journey):
    def activity(self,p,label):
        self.link(p.locator("header"),"My activity")
        self.link(p.locator(".activity-tabs"),label)

    def check(self,p,name,selector=None):
        expect(p.locator("body[data-catalogue]")).to_be_visible()
        expect(p.locator(".portfolio-strip")).to_have_count(0)
        text=p.locator("body").inner_text().casefold()
        assert not any(x in text for x in ("simulat","demo student","illustrative","seeded catalogue","practice account","verified resident")),name
        p.wait_for_load_state("load")
        original=p.viewport_size
        for w in WIDTHS:
            p.set_viewport_size(dict(width=w,height=936 if w==1363 else 900))
            if self.out and name=="03-explore" and self.width==1440:
                p.evaluate("window.scrollTo(0,0)")
                p.wait_for_function("() => [...document.querySelectorAll('.pgcard img')].every(i=>i.getBoundingClientRect().top>=innerHeight || i.naturalWidth)")
                p.screenshot(path=self.out/f"width-{w}.png",animations="disabled")
            if name=="03-explore" and w in (1363,1440):
                p.evaluate("window.scrollTo(0,0)")
                expect(p.locator(".pgcard a.button").first).to_be_in_viewport(ratio=1)
            if name=="04-detail" and w>680:
                p.evaluate("window.scrollTo(0,0)")
                expect(p.locator(".title-book a.button")).to_be_in_viewport(ratio=1)
            if name=="04-detail" and w<=390:
                expect(p.locator(".phone-book a.button")).to_be_in_viewport(ratio=1)
                assert p.evaluate("""() => parseFloat(getComputedStyle(document.body).paddingBottom)
                    >= document.querySelector('.phone-book').offsetHeight""")
            assert p.locator("header").bounding_box()["height"]<=(102 if w<=720 else 86),(name,w)
            assert p.locator("header .account-menu.guest").count()==1
            assert not p.locator("header .member,header .unread,header .menu-items b,header [href='/dashboard']").count()
            assert p.evaluate("""() => {
                const box=e=>e.getBoundingClientRect(), nav=box(document.querySelector("header nav"));
                const links=[...document.querySelectorAll("header nav a, .brand,.account-menu summary,.account>a:not([hidden])")].map(box);
                return Math.abs(nav.left+nav.width/2-innerWidth/2)<2 && links.length>=5 &&
                  links.every(a=>a.width>0 && a.left>=0 && a.right<=innerWidth && a.height>=30 &&
                    links.every(b=>a===b||a.right<=b.left||a.left>=b.right||a.bottom<=b.top||a.top>=b.bottom));
            }"""),(name,w,"header")
            overflow=p.evaluate("""() => document.documentElement.scrollWidth-innerWidth""")
            assert overflow<=1,(name,w,overflow)
        p.set_viewport_size(original)
        self.capture(p,name,selector,mobile=True)
        print("PASS",name,flush=True)

    def header_and_search(self):
        p=self.start()
        p.wait_for_load_state("load")
        expect(p.locator("body[data-catalogue]")).to_be_visible()
        header=p.locator("header")
        nav=header.locator("nav")
        expect(nav.locator("a .icon")).to_have_count(3)
        expect(nav.locator("[aria-current]")).to_have_text("Home")
        assert nav.locator("[aria-current]").evaluate(
            "a=>parseFloat(getComputedStyle(a).borderRadius)>0 && getComputedStyle(a).backgroundColor!=='rgba(0, 0, 0, 0)'")
        assert p.locator("footer a[href='/register?role=owner']").count()==1
        def scroll(y):
            p.evaluate("y=>scrollTo(0,y)",y)
            p.wait_for_timeout(290)
        start=p.locator("main").bounding_box()["y"]
        scroll(500)
        assert header.bounding_box()["y"] < -40
        assert abs(p.locator("main").bounding_box()["y"]+500-start)<1
        scroll(497)
        assert header.bounding_box()["y"] < -40
        scroll(455)
        expect(header).to_be_in_viewport(ratio=1)
        header.locator(".guest summary").click()
        scroll(700)
        expect(header.locator(".loginlink")).to_be_in_viewport(ratio=1)
        p.keyboard.press("Escape")
        expect(header.locator("summary")).to_be_focused()
        scroll(850)
        expect(header).to_be_in_viewport(ratio=1)
        p.keyboard.press("Tab")
        scroll(0)
        expect(header).to_be_in_viewport(ratio=1)
        p.emulate_media(reduced_motion="reduce")
        assert header.evaluate("h=>getComputedStyle(h).transitionDuration")=="0s"
        form=p.locator(".home-search")
        query=form.locator("[name=q]")
        query.fill("Aster House")
        trigger=form.locator(".filter-panel summary")
        y=p.locator("#recommended").bounding_box()["y"]
        if self.width<600:
            trigger.tap()
        else:
            trigger.press("Enter")
        expect(form.locator("[data-close-filters]")).to_be_focused()
        assert abs(p.locator("#recommended").bounding_box()["y"]-y)<1
        expect(form.locator("[name=move_in]")).to_have_count(0)
        form.locator("[name=rent]").fill("8500")
        self.button(form,"Reset")
        expect(form.locator("[name=rent]")).to_have_value("")
        expect(query).to_have_value("Aster House")
        form.locator("[name=rent]").fill("12000")
        form.locator("[name=sharing]").select_option("Single")
        form.locator("[name=gender][value=Women]").check()
        form.locator("[name=bookable]").check()
        form.locator("[value='Wi-Fi']").check()
        p.keyboard.press("Escape")
        expect(trigger).to_be_focused()
        expect(trigger.locator("[data-filter-count]")).to_have_text("5")
        expect(query).to_have_value("Aster House")
        trigger.click()
        self.button(form,"Apply filters")
        p.wait_for_load_state("load")
        expect(p.locator(".pgcard")).to_have_count(1)
        expect(p.locator(".pgcard")).to_contain_text("31,550")
        expect(p.locator(".filters [name=q]")).to_have_value("Aster House")
        expect(p.locator(".filters [name=rent]")).to_have_value("12000")
        expect(p.locator(".filters [name=sharing]")).to_have_value("Single")
        expect(p.locator(".filters [data-filter-count]")).to_have_text("5")
        for item in ("[name=bookable]","[value=Women]","[value='Wi-Fi']"):
            expect(p.locator(".filters "+item)).to_be_checked()
        p.locator(".pgcard h3 a").click()
        p.go_back()
        expect(p.locator("header nav a[aria-current]")).to_have_text("Explore PGs")
        expect(p.locator(".pgcard")).to_contain_text("31,550")
        expect(header).to_be_in_viewport()
        self.link(nav,"Compare")
        p.wait_for_load_state("load")
        assert p.evaluate("()=>document.querySelector('footer').getBoundingClientRect().bottom>=innerHeight-1")
        assert not self.errors,self.errors
        p.close()
        print("PASS header direction, focus, filters, Reset, Back and footer",self.width,flush=True)

    def navigation(self):
        """Same paths with native links, history, changed queries and no enhancements."""
        for scripts in (False,True):
            p=self.browser.new_page(java_script_enabled=scripts,viewport=dict(width=1363,height=936))
            p.goto(self.origin+"/")
            if scripts:
                account=p.locator(".guest summary")
                account.press("Enter")
                p.keyboard.press("Tab")
                expect(p.locator(".guest .loginlink")).to_be_focused()
                p.keyboard.press("Escape")
                expect(account).to_be_focused()
                self.link(p.locator("header"),"Compare")
                expect(p.locator("#comparison-view")).to_contain_text("Explore PGs")
                self.link(p.locator("header"),"Home")
                query=p.get_by_role("combobox",name="City, locality or PG name")
                query.fill("Aste")
                expect(p.get_by_role("option",name="Aster House")).to_be_visible()
                query.press("ArrowDown")
                expect(query).to_have_attribute("aria-activedescendant","place-0")
                query.press("Enter")
                expect(p.locator(".pgcard")).to_have_count(1)
                expect(p.locator(".pgcard")).to_contain_text("Aster House")
                p.locator(".filter-panel summary").click()
                p.get_by_role("radio",name="Women",exact=True).check()
                self.button(p,"Apply filters")
                expect(p.locator("[name=gender][value=Women]")).to_be_checked()
                self.link(p.locator("header"),"Home")
            p.locator(".location-search input[name=q]").press("Enter")
            expect(p.locator(".pgcard")).to_have_count(15)
            p.locator(".filter-panel summary").click()
            self.fill(p.locator(".filters"),rent=8000)
            self.button(p,"Apply filters")
            self.link(p.locator("header"),"Nestly home")
            p.locator("#budget .all-link a").click()
            field=p.locator(".filters [name=rent]")
            expect(field).to_have_value("8000")
            expect(p.locator(".pgcard")).to_have_count(3)
            narrow=p.url
            p.locator(".filter-panel summary").click()
            field.fill("10000")
            self.button(p,"Apply filters")
            expect(p.locator(".pgcard")).to_have_count(8)
            p.reload()
            expect(field).to_have_value("10000")
            p.go_back()
            expect(p).to_have_url(narrow)
            expect(field).to_have_value("8000")
            expect(p.locator(".applied")).to_contain_text("8,000")
            self.link(p.locator(".applied"),"Clear all")
            expect(p.locator(".pgcard")).to_have_count(15)
            expect(field).to_have_value("")
            self.link(p.locator("header"),"Nestly home")
            last=p.locator("#budget .pgcard").last
            anchor=last.get_attribute("id")
            last.locator("h3 a").click()
            self.link(p.locator(".anchors"),"Reviews")
            p.locator("a[data-back]").click()
            expect(p).to_have_url(self.origin+"/#"+anchor)
            expect(last).to_be_in_viewport()
            p.locator("#budget .all-link a").click()
            url=p.url
            card=p.locator(".pgcard").nth(4)
            anchor=card.get_attribute("id")
            card.locator("h3 a").click()
            self.link(p.locator(".anchors"),"Rooms")
            self.link(p.locator(".anchors"),"Reviews")
            p.locator("a[data-back]").click()
            expect(p).to_have_url(url+"#"+anchor)
            expect(card).to_be_in_viewport()
            if scripts:
                card.locator("h3 a").click()
                p.wait_for_load_state("load")
                self.link(p.locator(".anchors"),"Reviews")
                p.go_back()
                expect(p).to_have_url(url+"#"+anchor)
                expect(card).to_be_in_viewport()
            p.close()
        print("PASS budget, refresh, Back, no-script links and return targets")

    def saved_offer(self):
        """Disposable local account only, including checkout sign-in and slow scripts."""
        from datetime import date, timedelta
        import time
        assert self.origin.startswith("http://127.0.0.1:")
        day=(date.fromisoformat(today())+timedelta(days=14)).isoformat()
        p=self.start()
        password=secrets.token_urlsafe(18)
        self.link(p,"Sign up")
        self.signup(p,"student",password)
        self.logout(p)
        p.go_back()
        expect(p.locator(".account-menu.guest")).to_have_count(1)
        expect(p.locator(".member")).to_have_count(0)
        p.reload()
        p.locator(".guest summary").press("Enter")
        expect(p.locator(".loginlink")).to_be_visible()
        p.keyboard.press("Escape")
        def slow(route):
            time.sleep(.5)
            route.continue_()
        p.route("**/static/product.js",slow,times=1)
        self.link(p.locator("header"),"Explore PGs")
        self.fill(p.locator(".filters"),q="Unlisted Address")
        self.button(p,"Search PGs")
        expect(p.locator(".no-results")).to_contain_text("No homes match")
        self.link(p.locator(".no-results"),"Show all PGs")
        self.fill(p.locator(".filters"),q="Aster")
        p.locator(".filter-panel summary").click()
        p.locator("[name=sharing]").select_option("Single")
        self.button(p,"Apply filters")
        card=p.locator(".pgcard")
        expect(card).to_contain_text("31,550")
        # Click Back with the deferred enhancement absent, as on a slow initial load.
        p.route("**/static/product.js",lambda r:r.fulfill(status=200,content_type="text/javascript",body=""),times=1)
        card.locator("h3 a").click()
        self.link(p.locator(".anchors"),"Reviews")
        p.locator("a[data-back]").click()
        expect(p.locator(".filters [name=q]")).to_have_value("Aster")
        expect(p.locator(".filters [name=sharing]")).to_have_value("Single")
        expect(p.locator(".filters [name=move_in]")).to_have_count(0)
        expect(card).to_contain_text("31,550")
        p.wait_for_load_state("load")
        card.locator("h3 a").click()
        p.wait_for_load_state("load")
        shortcut = p.locator(".title-book a:visible,.phone-book a:visible")
        expect(shortcut).to_have_count(1)
        shortcut.click()
        room=p.locator(".choice").first
        expect(room).to_contain_text("202 · Single")
        expect(room.locator("[name=move_in]")).to_have_value("")
        self.link(p.locator("header"),"Nestly home")
        recent=p.locator(".recent-home").first
        for amount in ("31,550","11,050","Room 202"):
            expect(recent).to_contain_text(amount)
        expect(p.locator("#recommended .pgcard").first).to_contain_text("31,550")
        recent.click()
        self.link(p.locator(".anchors"),"Reviews")
        p.locator("[data-back]").click()
        expect(p).to_have_url(self.origin+"/#recent-900001")
        self.link(p.locator("header"),"Explore PGs")
        self.fill(p.locator(".filters"),q="Aster")
        p.locator(".filter-panel summary").click()
        p.locator("[name=sharing]").select_option("Single")
        self.button(p,"Apply filters")
        p.wait_for_load_state("load")
        card.locator(".save-control").press("Enter")
        expect(card.locator(".save-control")).to_have_attribute("aria-pressed","true")
        self.activity(p,"Saved properties")
        expect(card).to_contain_text("11,050")
        expect(card).to_contain_text("31,550")
        card.locator(".compare-control").click()
        expect(card.locator(".compare-control")).to_have_attribute("aria-pressed","true")
        p.locator('header [href="/compare"]').click()
        expect(p.locator("main")).to_contain_text("31,550")
        self.link(p.locator(".compare-heads"),"Request booking")
        room=p.locator(".choice").first
        expect(room).to_contain_text("202 · Single")
        room.locator(".bed-option input:enabled").first.check()
        room.locator("[name=move_in]").fill(day)
        expect(room.locator("[name=move_in]")).to_have_value(day)
        self.button(room,"Review booking")
        self.link(p.locator("header"),"Log in")
        self.fill(p,email="student-walk@qa.invalid",password=password)
        self.button(p,"Log in")
        expect(p.locator("main")).to_contain_text("31,550")
        expect(p.locator("main")).to_contain_text(day)
        self.capture(p,"19-selected-single",mobile=True)
        p.locator("[name=terms]").check()
        self.button(p,"Send booking request")
        self.button(p,"Confirm booking")
        self.menu(p,"Saved properties")
        p.locator(".pgcard").locator("h3 a").click()
        self.link(p.locator("aside"),"Ask a question")
        self.fill(p,question="Security deposit, monthly rent and coffee?")
        self.button(p,"Send enquiry")
        expect(p.locator(".message-grid")).to_contain_text("31,550")
        self.menu(p,"Dashboard")
        for label in ("1 My bookings","1 Enquiries and visits","3 Unread updates"):
            expect(p.locator(".task-links").first).to_contain_text(label)
        for width in WIDTHS:
            p.set_viewport_size(dict(width=width,height=845))
            levels=p.locator(".visitor-activity a").evaluate_all("items=>items.map(el=>el.offsetTop)")
            assert len(set(levels))==(2 if width<=980 else 1),(width,levels)
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        self.capture(p,"20-activity",mobile=True)
        assert not self.errors,self.errors
        p.close()
        print("PASS saved single, date, login, dashboard counts and slow JavaScript")

    def run(self,all_homes):
        p=self.start()
        p.set_default_timeout(60000)
        expect(p.locator(".welcome-note")).to_contain_text("homes and reviews are fictional")
        expect(p.locator(".activity-link")).to_be_hidden()
        expect(p.locator("[data-compare-link]")).to_be_visible()
        expect(p.locator("[data-count]")).to_be_empty()
        expect(p.locator("header nav a")).to_have_text(["Home","Explore PGs","Compare"])
        expect(p.locator(".loginlink")).to_be_hidden()
        p.locator(".guest summary").press("Enter")
        expect(p.locator(".guest .menu-items a")).to_have_text(["Log in","Sign up","List your property"])
        p.keyboard.press("Escape")
        expect(p.locator(".loginlink")).to_be_hidden()
        expect(p.locator(".hero input:visible")).to_have_count(1)
        expect(p.locator(".hero [name=q]")).to_be_visible()
        expect(p.locator(".hero [name=move_in]")).to_have_count(0)
        expect(p.get_by_label("City, locality or PG name",exact=True)).to_be_visible()
        self.check(p,"01-home")
        p.locator(".welcome-note button").press("Enter")
        expect(p.locator(".welcome-note")).not_to_be_visible()
        self.check(p,"02-cards",".collection")
        expect(p.locator("#recommended .pgcard")).to_have_count(4)
        for key,total in (("budget",8),("top",6),("featured",3)):
            expect(p.locator("#"+key)).to_have_attribute("data-total",str(total))
            assert 0<p.locator("#"+key+" .pgcard").count()<=min(total,4)
        button=p.locator("#recommended [data-slide='1']")
        button.evaluate("b=>b.scrollIntoView({block:'center'})")
        before=button.bounding_box()
        if self.width<=600:
            button.tap()
        else:
            button.press("Enter")
            expect(button).to_be_focused()
        p.wait_for_function("() => document.querySelector('#recommended-row').scrollLeft > 0")
        assert abs(button.bounding_box()["y"]-before["y"])<2
        p.locator("#recommended [data-slide='-1']").press("Enter")
        p.wait_for_function("() => document.querySelector('#recommended-row').scrollLeft < 2")
        p.locator("#top .all-link a").press("Enter")
        expect(p.locator(".pgcard")).to_have_count(6)
        self.link(p.locator("header"),"Nestly home")
        self.fill(p,q="Bengaluru, Kora")
        self.button(p,"Search PGs")
        expect(p.locator(".pgcard")).to_have_count(2)
        self.fill(p,q="bangalore")
        p.locator(".filter-panel summary").click()
        self.fill(p,rent=10000)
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
        last=p.locator(".pgcard").last
        last.scroll_into_view_if_needed()
        offset=p.evaluate("scrollY")
        last.locator("h3 a").click()
        for section in ("Reviews","Rooms","Location","Reviews"):
            self.link(p.locator(".anchors"),section)
        p.locator('a[data-back]').click()
        expect(p.locator("[name=sort]")).to_have_value("initial")
        expect(p.locator(".filters [name=rent]")).to_have_value("10000")
        p.wait_for_function("y=>Math.abs(scrollY-y)<20",arg=offset,timeout=5000)
        self.link(p.locator("header"),"Explore PGs")
        expect(p.locator(".pgcard")).to_have_count(15)
        expect(p.locator(".pgcard a.button",has_text="Request booking")).to_have_count(15)
        expect(p.locator(".welcome-note")).to_have_count(0)
        self.check(p,"03-explore")
        cards=p.locator(".pgcard")
        names=cards.locator("h3").all_inner_texts()
        assert len(set(names))==15
        paths=set()
        for name in names if all_homes else names[:1]:
            cards.filter(has_text=name).locator("h3 a").click()
            p.wait_for_load_state("load")
            expect(p.locator("h1")).to_have_text(name)
            p.wait_for_function("() => Array.from(document.querySelectorAll('.gallery-layout img')).every(i=>i.complete&&i.naturalWidth)")
            photos=p.locator(".gallery-layout img").evaluate_all("els=>els.map(i=>i.src)")
            assert len(set(photos))==3 and not set(photos)&paths,name
            paths.update(photos)
            assert 8<=p.locator(".review-item").count()<=20
            expect(p.locator(".review-item:visible")).to_have_count(3)
            if all_homes:
                for width in WIDTHS:
                    p.set_viewport_size(dict(width=width,height=900))
                    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(name,width)
                p.set_viewport_size(dict(width=self.width,height=900))
            if name==names[0]:
                self.check(p,"04-detail")
                p.locator(".gallery-main").click()
                p.locator('[data-step="1"]').click()
                self.check(p,"05-gallery")
                p.keyboard.press("Escape")
                self.check(p,"06-reviews","#reviews")
                self.check(p,"07-feedback","#review-list")
                p.locator("#all-reviews").click()
                assert p.locator(".review-item:visible").count()==p.locator(".review-item").count()
                p.locator("#review-list summary").first.click()
                p.locator("#review-order").select_option("low")
                p.locator("#review-filter").select_option("4")
                assert p.locator(".review-item:visible:not([data-stars='4'])").count()==0
                self.check(p,"08-trust","#trust-score")
            if all_homes:
                p.locator(".listing a.button:visible",has_text="Request booking").first.click()
                expect(p.locator(".bed-option input:enabled").first).to_be_visible()
                self.link(p.locator("header"),"Explore PGs")
            else:
                p.go_back()
        p.wait_for_load_state("load")
        expect(p.locator("html")).to_have_class("js")
        print("Checked",len(paths),"distinct gallery sources",flush=True)
        first=cards.filter(has_text="Aster House")
        expect(p.locator(".activity-link")).to_be_hidden()
        first.locator("button.save-control").click()
        expect(first.locator(".save-control")).to_have_attribute("aria-pressed","true")
        for name in ("Aster House","Sampige House"):
            button=cards.filter(has_text=name).locator(".compare-control")
            button.click()
            expect(button).to_have_attribute("aria-pressed","true")
        p.locator('header [href="/compare"]').click()
        expect(p.locator(".compare-heads article")).to_have_count(2)
        self.check(p,"09-compare")
        p.wait_for_load_state('load')
        p.locator('[name=priority]').select_option('trust')
        expect(p.locator(".match-panel")).to_contain_text("Highest Trust Score")
        p.reload()
        expect(p.locator(".compare-heads article")).to_have_count(2)
        self.activity(p,"Saved properties")
        expect(p.locator(".pgcard")).to_have_count(1)
        self.check(p,"10-saved")
        p.locator(".pgcard").locator("h3 a").click()
        self.link(p.locator("aside"),"Ask a question")
        self.fill(p,question="What meals are included?")
        self.button(p,"Send enquiry")
        expect(p.locator("main")).to_contain_text("Three meals")
        p.locator(".message-grid a",has_text="Select room").first.click()
        p.wait_for_load_state("load")
        p.locator('a[data-intent="visit"]').click()
        self.fill(p,question="Can I visit in the afternoon?",visit=first_visit())
        p.locator("#enquiry select[name=slot]").select_option("15:00")
        self.button(p,"Send enquiry")
        expect(p.locator("main")).to_contain_text("Visit scheduled")
        expect(p.locator(".message-grid")).to_contain_text("Visit times (IST)")
        self.check(p,"11-enquiries")
        self.link(p.locator("header"),"Explore PGs")
        p.wait_for_load_state('load')
        third=cards.filter(has_text="Cedar House").locator(".compare-control")
        third.click()
        expect(p.locator("header [data-count]")).to_contain_text("3")
        self.check(p,"11-guest-header")
        self.activity(p,"Enquiries and visits")
        expect(p.locator(".message-grid")).to_contain_text("15:00 IST")
        p.locator(".message-grid summary").click()
        p.locator(".message-grid select[name=slot]").select_option("17:30")
        self.button(p,"Reschedule visit")
        expect(p.locator(".message-grid")).to_contain_text("17:30 IST")
        p.locator(".message-grid summary").click()
        self.button(p,"Cancel visit")
        expect(p.locator(".message-grid")).to_contain_text("Visit cancelled")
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
        self.activity(p,"My bookings")
        self.check(p,"16-bookings")
        self.link(p.locator(".activity-tabs"),"Notifications")
        self.check(p,"17-notifications")
        expect(p.locator(".stay-row b.green").first).to_be_visible()
        self.button(p,"Mark all as read")
        expect(p.locator(".stay-row b.green")).to_have_count(0)
        self.activity(p,"My bookings")
        self.link(p,"View booking")
        p.locator(".cancel-stay summary").click()
        self.button(p,"Confirm cancellation")
        expect(p.locator("h1")).to_have_text("Booking cancelled")
        self.check(p,"18-cancelled")
        self.link(p.locator("main"),"Select room")
        expect(p.locator(".bed-option input").first).to_be_enabled()
        self.activity(p,"My bookings")
        expect(p.locator("main")).to_contain_text("Cancelled")
        self.link(p.locator("header"),"Nestly home")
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
                walk.header_and_search()
                if "--header-only" in sys.argv:
                    sys.exit()
                if not live and "--quick" not in sys.argv:
                    walk.navigation()
                if "--navigation-only" in sys.argv:
                    sys.exit()
                if "--offer-only" not in sys.argv:
                    walk.run("--quick" not in sys.argv)
                if not live and "--quick" not in sys.argv:
                    walk.saved_offer()
        finally:
            if not live:
                server.shutdown()
                server.server_close()
