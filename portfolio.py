"""Private, browser-scoped interactions for the read-only portfolio catalogue."""
import hashlib
import json
import secrets
import time
from datetime import date, datetime, timedelta

from flask import Blueprint, abort, g, redirect, request, session, url_for

from inventory import IST, listing_offers, timestamp, today
from portfolio_data import AREAS, PHOTOS, SHARING, homes
from web import done, field, one, run, view

bp = Blueprint("portfolio", __name__)
HOLD = 48 * 3600


def catalogue():
    return homes(today()) if g.get("portfolio") else {}


def home(pid):
    if pid not in catalogue():
        abort(404)
    return dict(catalogue()[pid])


def notice(text, link):
    box = g.space["alerts"]
    box.insert(0, dict(text=text, link=link, created=timestamp(time.time()), read=False))
    del box[40:]


def first_visit():
    return (date.fromisoformat(today()) + timedelta(days=1)).isoformat()


def deadline(draft):
    end = datetime.fromisoformat(draft["move_in"]).replace(hour=23, minute=59, second=59, tzinfo=IST)
    return min(int(end.timestamp()), int(time.time()) + HOLD)


def state():
    if "space" not in g:
        if "space" not in session:
            session["space"] = secrets.token_urlsafe(32)
        key = session["space"]
        g.visitor = hashlib.sha256(key.encode()).hexdigest()
        row = one("select content from portfolio_spaces where visitor=? and updated>=?",
                  g.visitor, int(time.time()) - 30*86400)
        g.space = json.loads(row["content"]) if row else dict(saved=[], bookings=[], enquiries=[], alerts=[])
        for k in g.space["bookings"]:
            if k["status"] == "confirmed" and k["move_in"] < today():
                k["status"] = "past"
            if k["status"] == "accepted" and (k["until"] <= time.time() or k["move_in"] < today()):
                k["status"] = "expired"
                notice(k["name"] + " · Confirmation window expired", k["url"])
    return g.space


def store():
    # prepare() serializes POSTs before state() reads. Keep only recent anonymous activity.
    now = int(time.time())
    events = [t for t in state().get("events", []) if now - t < 60]
    if len(events) >= 40:
        abort(429, "Please wait a minute before trying again.")
    g.space["events"] = events + [now]
    run("delete from portfolio_spaces where updated < ?", now - 30*86400)
    run("""insert into portfolio_spaces(visitor,content,updated) values (?,?,?)
           on conflict(visitor) do update set content=excluded.content,updated=excluded.updated""",
        g.visitor, json.dumps(g.space, ensure_ascii=False), now)
    g.db.commit()


@bp.before_request
def require_catalogue():
    if not g.get("portfolio"):
        abort(404)


def units(p):
    key = p["id"]
    active = {k["bed"]: k for k in state()["bookings"]
              if k["pg"] == key and k["status"] in ("accepted", "confirmed")}
    p['active_booking'] = next(iter(active.values()), None)
    rooms = []
    start = date.fromisoformat(session.setdefault("openings", today()))
    # One standard room, an alternative and an occupied room. Prices are per bed.
    for index, size in enumerate((*p["sizes"], p["sizes"][0])):
        rid = 10 * key + index
        rent = p["rent"] + (950 + 150*(key%7) if index==1 else 0)
        deposit = p["deposit"] + (1000 if index==1 else 0)
        fees = p["joining_fee"]
        beds = []
        for i in range(size):
            bid = rid*10+i
            status = "occupied" if index==2 or (size>1 and i==size-1) else "available"
            delay = 2 + key%6 if index==1 and i==0 and key%2 else 0
            beds.append(dict(id=bid, label=chr(65+i), state="reserved" if bid in active else status,
                             available_from=max(today(), (start + timedelta(days=delay)).isoformat())))
        rooms.append(dict(
            id=rid, number=str(100*(index+1)+key%15+1), version=1,
            category=("Classic", "Extra space", "Classic")[index], sharing=SHARING[size],
            beds=beds, open=sum(b["state"]=="available" for b in beds), photos=[],
            rent=rent, deposit=deposit, fees=fees, total=rent+deposit+fees,
            facilities="Desk,Wardrobe," + ("Attached bathroom" if index==1 else "Reading light"),
            terms=f"Deposit returned within {7+key%8} days of checkout, less documented damage. "
                  + ("One-time charge covers linen and keys." if fees else "No joining fee."),
            cancellation="Cancel before check-in at no cost. " +
                         ("Give 30 days’ notice after move-in." if key%2 else "Give two weeks’ notice after move-in.")))
    return rooms


def favourite(pid):
    home(pid)
    saved = state()["saved"]
    if pid in saved:
        saved.remove(pid)
    if not request.form.get("remove"):
        saved.insert(0, pid)
    store()
    if request.headers.get("X-Nestly-Action")=="save":
        return dict(saved=pid in saved)
    return done("detail", "Saved PGs updated.", pid=pid)


def selection(draft):
    from housing import valid_date
    if not draft:
        abort(409, "Choose an available room and bed to start a new request.")
    p = home(draft["pg"])
    for r in units(p):
        if r["id"] != draft["room"] or r["version"] != draft["version"]:
            continue
        for b in r["beds"]:
            if b["id"] == draft["bed"] and b["state"] == "available":
                valid_date(draft["move_in"], max(today(), b["available_from"]))
                return p, r, b
    abort(409, "This bed is unavailable. Please choose another bed.")


def quote_key(room):
    terms = [room[k] for k in ("rent", "deposit", "fees", "terms", "cancellation", "sharing")]
    return hashlib.sha256(json.dumps(terms).encode()).hexdigest()


def choose(draft):
    _, r, _ = selection(draft)
    session["portfolio_draft"] = dict(draft, quote=quote_key(r))
    return redirect(url_for("portfolio.checkout"))


@bp.route("/my-stays/review", methods=["GET","POST"])
def checkout():
    draft = session.get("portfolio_draft")
    p, r, b = selection(draft)
    if draft["quote"] != quote_key(r):
        abort(409, "The price has changed. Please select your room again.")
    if request.method == "GET":
        return view("checkout", p=p, r=r, bed=b, draft=draft, trial=False, deadline=timestamp(deadline(draft)))
    if request.form.get("terms") != "yes" or request.form.get("nonce") != draft["nonce"]:
        abort(400, "Review the current price and accept the terms.")
    bookings = state()["bookings"]
    if any(k["pg"]==p["id"] and k["status"] in ("accepted","confirmed") for k in bookings):
        abort(409, "You already have an active booking here. Check My bookings.")
    ref = "NS-" + secrets.token_hex(5).upper()
    link = url_for("portfolio.booking", ref=ref)
    now = int(time.time())
    quote = {key:r[key] for key in ("rent","deposit","fees","total","terms","cancellation","number","sharing")}
    bookings.insert(0, dict(ref=ref, pg=p["id"], name=p["name"], bed=b["id"], label=b["label"],
                            move_in=draft["move_in"], cost=quote, created=now, until=deadline(draft),
                            status="accepted", url=link))
    past = [k for k in bookings if k["status"] not in ("accepted","confirmed")]
    for old in past[40:]:
        bookings.remove(old)
    session.pop("portfolio_draft")
    notice(p["name"] + " · Request accepted. Confirm by " + timestamp(bookings[0]["until"]), link)
    store()
    return redirect(link)


@bp.route("/my-stays/booking/<ref>", methods=["GET","POST"])
def booking(ref):
    k = next((k for k in state()["bookings"] if k["ref"]==ref), None)
    if not k:
        abort(404)
    if request.method == "POST":
        action = field("action")
        if action=="confirm" and k["status"]=="accepted" and k["move_in"]>=today():
            k.update(status="confirmed", confirmed=int(time.time()))
        elif action=="cancel" and k["status"] in ("accepted", "confirmed"):
            k.update(status="cancelled", cancelled=int(time.time()))
        else:
            abort(409, "This booking can no longer be changed that way. Check My bookings.")
        notice(k["name"] + " · Booking " + k["status"], k["url"])
        store()
        return redirect(k["url"])
    return view("portfolio", tab="bookings", k=k, p=home(k["pg"]), stamp=timestamp)


def reply(p, question):
    q = question.casefold()
    for keys, answer in [
        (("meal","food","breakfast","lunch","dinner","cook","veg"), p["food"]),
        (("entry","safe","guard","security"), p["safety"]),
        (("rent","fee","deposit","refund","cost","price"), units(p)[0]["terms"]),
        (("curfew","rule","guest","visitor"), p["rules"]),
        (("wifi","wi-fi","internet","laundry","parking","gym"), "The facilities here include " + p["facilities"].replace(",", ", ") + "."),
        (("room","vacan","bed","available"), "You can choose an open bed and see its earliest move-in date under Select room."),
    ]:
        if any(word in q for word in keys):
            return answer
    return "Thanks for asking. You’re welcome to schedule a visit to look around and discuss your requirements."


@bp.post("/my-stays/<int:pid>/enquiry")
def enquiry(pid):
    from housing import valid_date
    p = home(pid)
    visit = request.form.get("visit")
    if visit:
        valid_date(visit, first_visit())
    question = field("question", 800)
    messages = state()["enquiries"]
    if visit and any(m["pg"]==pid and m["visit"]==visit for m in messages):
        abort(409, "You already have a visit scheduled here on this date.")
    response = (f"Your visit is scheduled for {visit} at 4 pm. Allow 30 minutes to see the rooms."
                if visit else reply(p,question))
    ref = secrets.token_hex(6)
    messages.insert(0, dict(pg=pid,name=p["name"],question=question,visit=visit,
                            response=response,created=timestamp(time.time()),ref=ref))
    del messages[40:]
    url = url_for("portfolio.hub", tab="enquiries", _anchor=ref)
    notice(p["name"] + (" · Visit scheduled" if visit else " · New reply"),url)
    store()
    return redirect(url)


@bp.route("/my-stays", methods=["GET","POST"])
def hub():
    tab = request.args.get("tab","bookings")
    if tab not in ("bookings","saved","enquiries","notifications"):
        abort(404)
    data = state()
    if request.method=="POST":
        if tab!="notifications":
            abort(400)
        for item in data["alerts"]:
            item["read"]=True
        store()
        return redirect(url_for("portfolio.hub", tab=tab))
    saved = listing_offers([home(pid) for pid in data["saved"] if pid in catalogue()]) if tab=="saved" else []
    return view("portfolio", tab=tab, data=data, saved=saved, homes=catalogue(), stamp=timestamp)

def sections(ranked):
    """Build non-overlapping collections. Keep three cards across the first row."""
    available = {p["id"]:p for p in ranked}
    def take(order):
        return [available.pop(pid) for pid in order[:3] if pid in available]

    featured = take([p["id"] for p in ranked if p["featured"]])
    budget = take([p["id"] for p in sorted(available.values(),key=lambda p:p["rent"])[:3]])
    top = take([p["id"] for p in sorted(available.values(), key=lambda p:-p["display_stats"]["overall"])[:3]])
    recent = [p for pid in session.get("recent",[]) for p in ranked if p["id"]==pid]
    recommended = list(available.values())[:3]
    return [("Recommended PGs", recommended), ("Featured properties", featured),
            ("Top-rated PGs", top), ("Budget-friendly stays", budget),
            ("Recently viewed", recent)]
