"""Walk from Home through isolated development fixtures and local accounts."""
import logging
import os
from pathlib import Path
import secrets
import sys
import tempfile
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from inventory import today

ROOT=Path(__file__).resolve().parent


class Journey:
    def __init__(self,browser,origin,out=None,width=1440):
        self.browser=browser
        self.origin=origin
        self.out=Path(out) if out else None
        if self.out:
            self.out.mkdir(exist_ok=True,parents=True)
        self.width=width
        self.errors=[]

    def start(self):
        p=self.browser.new_page(viewport=dict(width=self.width,height=960),has_touch=self.width<=600,service_workers="block")
        p.set_default_timeout(60000 if self.origin.startswith("https:") else 15000)
        p.on("dialog",lambda d:d.accept())
        p.on("pageerror",lambda _:self.errors.append("JS"))
        p.on("console",lambda m:self.errors.append("console") if m.type=="error" else None)
        p.on("response",lambda r:self.errors.append(r.status) if r.status>=400 else None)
        assert p.goto(self.origin+"/").ok
        return p

    def capture(self,p,name,selector=None,mobile=False):
        p.evaluate("document.fonts.ready")
        original=p.viewport_size
        for w in ([1440,390] if self.out and mobile else [original["width"]]):
            p.set_viewport_size(dict(width=w,height=940 if w>700 else 845))
            if selector:
                p.locator(selector).first.evaluate("node=>node.scrollIntoView({block:'start'})")
            else:p.evaluate("window.scrollTo(0,0)")
            p.wait_for_function("""() => Array.from(document.images).every(img=>{
                const r=img.getBoundingClientRect();
                return !r.width || r.top>=innerHeight || r.bottom<=0 || (img.complete && img.naturalWidth>0)
            })""")
            p.wait_for_timeout(170)
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(name,w)
            if self.out:
                p.screenshot(path=self.out/f"{name}-{w}.png",animations="disabled",
                    mask=[p.locator("input[type=email]:valid,input[type=password]:valid")],mask_color="#dce9e2")
        p.set_viewport_size(original)

    @staticmethod
    def link(p,label):
        if label in {"Sign up","Log in","List your property"}:
            menu=p.locator(".account-menu.guest")
            if menu.count():
                if not menu.locator(".menu-items").is_visible():
                    menu.locator("summary").click()
                p=menu
        p.get_by_role('link',name=label,exact=True).first.click()

    def menu(self,p,label):
        p.locator(".account-menu summary").click()
        self.link(p.locator(".menu-items"),label)

    def header_check(self,p,role):
        p.evaluate("document.fonts.ready")
        size=p.viewport_size
        p.evaluate("window.scrollTo(0,0)")
        summary=p.locator(".account-menu summary")
        summary.press("Enter")
        for w in (320,360,375,390,430,768,1024,1279,1280,1363,1366,1440,1920):
            p.set_viewport_size(dict(width=w,height=936 if w==1363 else 900))
            assert p.evaluate("""() => {
                const box=el=>el.getBoundingClientRect();
                const links=[...document.querySelectorAll('header nav a:not([hidden]),header .account>a:not([hidden]),.account-menu summary')];
                const menu=box(document.querySelector('.menu-items'));
                return menu.left>=0 && menu.right<=innerWidth && menu.height>0 &&
                  box(document.querySelector('header')).height<=(innerWidth<=720?102:86) &&
                  Math.abs(box(document.querySelector('header nav')).x+box(document.querySelector('header nav')).width/2-innerWidth/2)<2 &&
                  links.every(a=>{
                    const r=box(a);
                    return r.width>0 && r.left>=0 && r.right<=innerWidth && r.height<=52 &&
                      links.every(b=>b===a || box(b).left>=r.right || box(b).right<=r.left ||
                        box(b).bottom<=r.top || box(b).top>=r.bottom);
                  });
            }"""),(role,w)
            if self.out and w in (320,768,1363):
                p.screenshot(path=self.out/f"menu-{role}-{w}.png",animations="disabled",
                             clip=dict(x=0,y=0,width=w,height=520))
        p.set_viewport_size(size)
        p.keyboard.press("Escape")
        assert not p.locator(".menu-items").is_visible()

    @staticmethod
    def button(p,label):
        p.get_by_role('button',name=label,exact=True).first.click()

    @staticmethod
    def fill(p,**values):
        for key,value in values.items():
            p.locator('[name="'+key+'"]').fill(str(value))

    def signup(self,p,role,password):
        self.fill(p,name="Meera" if role=="student" else "Arun",email=role+"-walk@qa.invalid",password=password)
        assert p.locator("[name=role]").input_value()==role
        self.button(p,"Create account")

    def login(self,p,email,password):
        self.link(p,"Log in")
        self.fill(p,email=email,password=password)
        self.button(p,"Log in")
        assert p.locator("#bookings").is_visible()

    def logout(self,p):
        p.locator(".account-menu summary").click()
        self.button(p,"Log out")
        p.locator(".guest summary").wait_for()
        assert not p.locator(".member").count()
        p.locator(".guest summary").click()
        assert p.locator(".loginlink").is_visible()
        p.keyboard.press("Escape")

    def add(self,card):
        p=card.page
        p.locator('html.js .applied').wait_for()
        p.evaluate("document.fonts.ready")
        with p.expect_response(lambda r:r.request.method=="POST" and r.url==self.origin+"/compare") as result:
            card.locator(".compare-control").click()
        assert result.value.ok and result.value.request.resource_type=='fetch'
        card.locator('.compare-control[aria-pressed=true]').wait_for()

    def compare(self,p):
        p.locator('nav a[href="/compare"]').click()
        p.wait_for_url(self.origin+'/compare')
        p.locator('.compare-heads article').nth(1).wait_for()
        assert p.locator('.compare-heads article').count()==2

    def demo(self):
        p=self.start()
        self.capture(p,"01-home",mobile=True)
        self.link(p,"Explore PGs")
        self.capture(p,"02-explore",mobile=True)
        self.capture(p,"03-cards",".result-head",True)
        p.locator(".filter-panel summary").click()
        self.fill(p.locator(".filters"),rent=15000)
        self.button(p,"Apply filters")
        a=p.locator('.pgcard').filter(has_text="The Maple Residence").first
        b=p.locator('.pgcard').filter(has_text="Aster House").first
        self.link(a,"Simulate booking")
        p.locator(".choose-bed").first.wait_for()
        p.go_back()
        assert p.locator(".filters [name=rent]").input_value()=="15000"
        assert not p.locator(".filters [name=move_in]").count()
        self.add(a)
        self.add(b)
        self.compare(p)
        self.capture(p,"04-compare",mobile=True)
        self.capture(p,"05-prices","table")
        p.locator(".compare-heads article").first.locator("h2 a").click()
        self.capture(p,"06-listing",mobile=True)
        p.locator('.gallery-main').click()
        self.button(p,"Next photo")
        assert "2 of" in p.locator('.viewer-tools').inner_text()
        p.keyboard.press("Escape")
        self.link(p,"Reviews")
        self.capture(p,"07-reviews","#reviews",True)
        self.capture(p,"08-feedback","#review-list",True)
        total=p.locator('.review-item').count()
        assert total>1 and sum(map(int,p.locator('.distribution div span:last-child').all_inner_texts()))==total
        p.select_option("#review-order","low")
        stars=p.locator(".review-item").evaluate_all("rows=>rows.map(r=>r.dataset.stars)")
        assert stars==sorted(stars)
        p.select_option("#review-filter",stars[0])
        assert p.locator(".review-item").count()==stars.count(stars[0])
        p.select_option("#review-filter","")
        self.capture(p,"09-trust","#trust-score")
        p.locator(".price-panel a.button").click()
        f=p.locator("form.choose-bed").first
        assert not f.locator("[name=move_in]").input_value()
        f.locator("[name=bed]").first.check()
        assert f.locator("[name=move_in]").input_value()==today()
        self.capture(p,"10-room",mobile=True)
        self.button(p,"Continue as demo student")
        self.capture(p,"11-cost",mobile=True)
        p.locator('[name=terms]').check()
        self.button(p,"Send simulated request")
        assert "Pending" in p.locator(".state").inner_text()
        self.capture(p,"12-request",mobile=True)
        p.reload()
        self.button(p,"Switch to simulated owner")
        self.button(p,"Accept request")
        self.button(p,"Switch to simulated student")
        self.button(p,"Confirm booking")
        assert "Confirmed" in p.locator(".state").inner_text()
        self.capture(p,"13-confirmation",mobile=True)
        self.button(p,"Switch to simulated owner")
        self.button(p,"Record check-in")
        self.button(p,"Check out")
        assert "Completed" in p.locator(".state").inner_text()
        self.link(p,"Check availability")
        assert p.locator('.choose-bed input[name=bed]:enabled').count()
        assert not self.errors,self.errors
        print("PASS public journey, two-home comparison, gallery, reviews, private simulation and checkout",self.width,flush=True)
        p.close()

    def genuine(self,admin_email,admin_password,alternative="Aster House"):
        # Run only against a disposable local database.
        assert self.origin.startswith("http://127.0.0.1:")
        student_pw=secrets.token_urlsafe(20)
        o=self.start()
        self.link(o,"List your property")
        self.signup(o,"owner",secrets.token_urlsafe(20))
        self.link(o,"Add PG")
        self.capture(o,"11-listing-editor")
        self.fill(o,name="Cypress Court",city="Bangalore",locality="Whitefield",address="12 Lake Street",
            description="A quiet courtyard near the college with a common study room and plenty of daylight.",
            food="Breakfast and dinner in the dining room.",safety="Staffed entrance and secure storage.",
            contact="cypress@qa.invalid",rent=9800,deposit=15000)
        o.locator('[name=facility][value="Laundry"]').check()
        o.locator('[name=proof]').set_input_files(ROOT/"static/images/room1.jpg")
        o.locator('[name=rules]').fill("Quiet hours after 10 pm.")
        o.locator('[name=images]').set_input_files([ROOT/"static/images/room3.jpg",ROOT/"static/images/room2.jpg"])
        self.button(o,"Submit for verification")
        self.link(o,"Add room")
        self.fill(o,number="204",category="Garden twin",capacity=2,rent=8700,deposit=14000,fees=350,
            terms="Deposit returned after inspection. Linen fee included.",cancellation="Full refund before arrival.")
        o.locator('[name=images]').set_input_files(ROOT/"static/images/room1.jpg")
        self.button(o,"Create room and beds")
        self.capture(o,"14-inventory",mobile=True)
        a=self.start()
        self.login(a,admin_email,admin_password)
        self.capture(a,"15-admin",mobile=True)
        self.link(a,"Listings")
        entry=a.locator("#listings .entry").filter(has_text="Cypress Court")
        entry.locator("summary").filter(has_text="Owner and contact").click()
        with a.expect_popup() as opened:
            self.link(entry,"Open private ownership document")
        opened.value.wait_for_load_state()
        assert opened.value.locator("img").first.evaluate("img=>img.naturalWidth>0")
        opened.value.close()
        self.button(entry,"Confirm owner and email")
        self.button(entry,"Verify & activate")
        self.menu(o,"Dashboard")
        self.capture(o,"16-owner",mobile=True)
        s=self.start()
        self.link(s,"Explore PGs")
        form=s.locator(".filters")
        s.locator(".filter-panel summary").click()
        self.fill(form,rent=12000)
        self.button(s,"Apply filters")
        self.capture(s,"04-explore",mobile=True)
        self.capture(s,"04-listings",".grid",True)
        card=s.locator(".pgcard").filter(has_text="Cypress Court")
        assert "23,050" in card.inner_text()
        self.link(card,"Request booking")
        assert s.locator(".choose-bed").first.is_visible()
        s.go_back()
        assert s.locator('.filters [name=rent]').input_value()=='12000'
        self.add(card)
        self.add(s.locator(".pgcard").filter(has_text=alternative))
        self.compare(s)
        self.capture(s,"05-compare",mobile=True)
        s.locator(".compare-heads article").first.locator("h2 a").click()
        assert "Quiet hours after 10 pm." in s.locator("#overview").inner_text()
        self.capture(s,"06-property",mobile=True)
        self.capture(s,"17-no-reviews","#reviews")
        self.link(s.locator('.price-panel'),"Request booking")
        f=s.locator(".choose-bed").first
        f.locator('[name=bed]').last.check()
        self.fill(f,move_in=today())
        self.capture(s,"07-choose",mobile=True)
        self.button(s,"Review booking")
        self.capture(s,"08-cost",mobile=True)
        assert "Bed B" in s.locator("main").inner_text()
        self.link(s,"Sign in to continue")
        s.locator('.auth a[href^="/register"]').click()
        self.signup(s,"student",student_pw)
        assert "Bed B" in s.locator("main").inner_text() and today() in s.locator("main").inner_text()
        assert "23,050" in s.locator("main").inner_text()
        s.locator("[name=terms]").check()
        self.button(s,"Send booking request")
        self.capture(s,"09-pending",mobile=True)
        self.link(s,"Ask a question")
        self.fill(s,question="Could I visit the study room?",visit=today())
        self.button(s,"Send to owner")
        self.menu(o,"Enquiries and visits")
        self.fill(o,reply="Yes, please stop by after lunch.")
        self.button(o,"Accept visit")
        s.reload()
        assert "after lunch" in s.locator("main").inner_text()
        self.capture(s,"18-enquiry")
        self.menu(o,"Bookings")
        self.link(o,"Respond to request")
        self.button(o,"Accept request")
        self.logout(s)
        self.login(s,"student-walk@qa.invalid",student_pw)
        self.header_check(s,"student")
        self.capture(s,"19-student",mobile=True)
        self.menu(s,"My bookings")
        self.link(s,"Review & confirm")
        self.button(s,"Confirm booking")
        self.link(s,"View property")
        self.button(s,"Save home")
        s.locator('.save-control[aria-pressed=true]').wait_for()
        self.menu(s,"Saved properties")
        assert "Cypress Court" in s.locator('#saved + .grid').inner_text()
        self.button(s.locator('#saved + .grid'),'Remove saved home')
        s.locator('#saved + .grid .pgcard').wait_for(state='detached')
        assert s.locator('.task-links a[href="#saved"] b').inner_text()=="0"
        s.reload()
        assert not s.locator('#saved + .grid .pgcard').count()
        if not s.locator('.pgcard .save-control').count():
            self.link(s,"Explore PGs")
            self.button(s.locator(".pgcard").filter(has_text="Cypress Court"),"Save home")
            s.locator('.save-control[aria-pressed=true]').wait_for()
            self.menu(s,"Saved properties")
        else:
            s.locator('.pgcard .save-control').first.click()
        s.locator('#saved + .grid .pgcard').wait_for()
        assert s.locator('.task-links a[href="#saved"] b').inner_text()=="1"
        self.button(s.locator('#saved + .grid'),'Remove saved home')
        s.locator('#saved + .grid .pgcard').wait_for(state='detached')
        self.menu(s,"My bookings")
        self.link(s,"View booking")
        o.reload()
        self.button(o,"Record check-in")
        self.link(o,"Record payment or refund")
        o.select_option("[name=kind]","deposit")
        self.fill(o,amount=14000,reference="COURT-204")
        o.locator('[name=attest]').check()
        self.button(o,"Save record")
        s.locator(".account-menu summary").click()
        s.locator('.menu-items a[href="/notifications"]').click()
        self.capture(s,"20-notifications")
        s.locator('a').filter(has_text='recorded by owner').first.click()
        assert "9,050" in s.locator("#payments").inner_text()
        self.capture(s,"21-payments")
        with s.expect_download() as d:self.link(s,"Download statement")
        assert "COURT-204" in d.value.path().read_text(encoding="utf8")
        s.get_by_text("Report a dispute",exact=True).click()
        self.fill(s,reason="Could you verify my receipt?")
        self.button(s,"Request admin review")
        self.menu(a,"Dashboard")
        self.link(a,"Disputes")
        a.locator("#disputes a").first.click()
        self.fill(a,resolution="Receipt matches the recorded deposit.")
        self.button(a,"Resolve dispute")
        s.reload()
        assert "Receipt matches" in s.locator('#disputes').inner_text()
        self.link(s,"Residency and reviews")
        self.link(s,"Verify residency")
        f=s.locator('#verify')
        self.fill(f,note="Redacted letter checked in the local test.")
        f.locator("input[type=file]").set_input_files(ROOT/"static/images/room2.jpg")
        self.button(f,"Request verification")
        self.menu(a,"Dashboard")
        self.link(a,"Residency")
        self.button(a,"Approve residency")
        s.reload()
        self.link(s,"Write a review")
        f=s.locator("#write")
        self.capture(s,"22-write","#write")
        for width in (320,360,390,768,1024,1440,1920):
            s.set_viewport_size(dict(width=width,height=900))
            assert f.locator('.star-picker').evaluate_all("""pickers=>pickers.length===11 &&
                pickers.every(p=>p.scrollWidth<=p.clientWidth+1 &&
                new Set([...p.children].map(el=>el.offsetTop)).size===1)"""),width
        s.set_viewport_size(dict(width=self.width,height=960))
        self.fill(f,body="I shared a room overlooking the garden. "+("The study room stayed quiet through exam week and the laundry was open each morning. "*11),
                  amount=14000,experience="I received an itemised receipt on arrival.")
        for i,picker in enumerate(f.locator(".star-picker").all()):
            picker.locator('label').nth(2+i%3).click()
        f.locator('[name=residency_status]').select_option('currently')
        self.button(f,"Submit review")
        self.link(a,"Reviews")
        a.reload()
        self.button(a,"Publish review")
        s.reload()
        assert s.locator(".review-item .verification").count()==1
        self.capture(s,"23-ratings","#reviews",True)
        self.capture(s,"23-verified","#review-list",True)
        self.button(s,"Read more")
        assert s.locator(".review-body").inner_text().count("exam week")==11
        self.button(s,"Show less")
        assert s.locator(".review-body").inner_text().count("exam week")<11
        self.button(o,"Check out")
        self.menu(s,"My bookings")
        s.locator('#bookings .archive summary').click()
        assert 'Completed' in s.locator("#bookings").inner_text()
        assert not self.errors,self.errors
        print("PASS first-time registration return, owner inventory, admin review, stay, payments, dispute, evidence and moderation",self.width,flush=True)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        os.environ.pop("DATABASE_URL",None)
        os.environ.update(NESTLY_DATA_DIR=tmp,NESTLY_DEMO="1",OPENAI_API_KEY="")
        from app import app
        logging.getLogger("werkzeug").setLevel(logging.ERROR)
        server=make_server("127.0.0.1",0,app,threaded=True)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(channel="chrome")
        walk=Journey(browser,"http://127.0.0.1:"+str(server.server_port),sys.argv[1] if len(sys.argv)>1 else None,int(sys.argv[2]) if len(sys.argv)>2 else 1440)
        walk.demo()
        walk.genuine("admin@nestly.example",(Path(tmp)/"preview.key").read_text().strip())
        browser.close()
        server.shutdown()
        server.server_close()
