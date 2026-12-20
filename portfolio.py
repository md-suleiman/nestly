"""Private, browser-scoped interactions for the read-only portfolio catalogue."""
import hashlib
import json
import re
import secrets
import time
from datetime import date, datetime, timedelta

from flask import Blueprint, abort, g, redirect, request, session, url_for

from inventory import IST, offer, timestamp, today
from portfolio_data import AREAS, PHOTOS, SHARING, homes
from web import rupees, done, field, one, run, view

bp = Blueprint("portfolio", __name__)
HOLD = 48 * 3600


SLOTS = ("10:00", "12:30", "15:00", "17:30", "19:00")


def first_look():
    if request.method != "GET" or session.get("first_look"):
        return False
    session["first_look"] = True
    return True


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


def has_activity():
    data = state()
    return any(data[k] for k in ("saved", "bookings", "enquiries", "alerts"))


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
    for room in rooms:
        room["quote"] = quote_key(room)[:16]
    return rooms


def choice(pid):
    return session.get("offer_choices", {}).get(str(pid), {})


def remember(pid, rid, move_in="", quote="", *, target=None):
    from housing import valid_date
    p = home(pid)
    room = next((r for r in units(p) if r["id"]==rid), None)
    if not room:
        abort(409, "Please choose a room at this property.")
    if move_in:
        valid_date(move_in)
    signature = quote_key(room)[:16]
    if quote and quote != signature:
        abort(409, "The offer has changed. Review the updated costs before continuing.")
    selected = dict(unit=rid, date=move_in, quote=signature)
    session["offer_choices"] = {**session.get("offer_choices",{}), str(pid): selected}
    if target:
        session[target] = {**session.get(target,{}), str(pid): selected}
    return room


def restore(p, requested=None, move_in="", *, any_date=False, context=None, **filters):
    """Revalidate the signed selection against current prices and bed inventory."""
    if move_in:
        try:
            if date.fromisoformat(move_in).isoformat() != move_in:
                raise ValueError
        except ValueError:
            abort(400, "Enter a valid move-in date.")
    old = choice(p["id"]) if context is None else context
    rid = requested or old.get("unit")
    selected_date = "" if any_date else move_in or (old.get("date","") if old.get("unit")==rid else "")
    p.update(preferred_room=rid, travel_date=selected_date)
    rooms = units(p)
    valid = offer(p, rooms, move_in=selected_date, **filters)
    p["outside_filters"] = not valid
    room = next((r for r in rooms if r["id"]==rid), None)
    if rid and (not room or not room["matching_beds"] or selected_date and selected_date < today()):
        # A fallback may be listed as another option, never as the selected offer.
        p.update(changed_offer=True, bookable=False, selected_unit=None, offer_id=None)
        if room:
            p.update(rent=room["rent"], deposit=room["deposit"], fees=room["fees"],
                     initial=room["total"], sharing=room["sharing"], selected_beds=0)
    elif room and old.get("unit")==rid and old["quote"]!=quote_key(room)[:16]:
        p["price_changed"] = True
    return p


def saved_home(pid):
    return restore(home(pid), context=session.get("saved_offers",{}).get(str(pid)))


def record_visit(p):
    """A view is never a save, comparison change or booking instruction."""
    pid = p["id"]
    selected = p.get("preferred_room") or p.get("offer_id")
    unit = next((r for r in p["units"] if r["id"] == selected), None)
    visit = dict(pg=pid, unit=selected, date=p["travel_date"], quote=unit["quote"] if unit else "")
    session["recent"] = [visit] + [r for r in recent_visits() if r["pg"] != pid][:14]


def recent_visits():
    # Retain history in signed cookies issued by the ID-only version.
    for row in session.get("recent", []):
        yield row if isinstance(row, dict) else dict(pg=row, **choice(row))


def favourite(pid):
    home(pid)
    if not request.form.get("remove") and request.form.get("unit"):
        remember(pid, request.form.get("unit",type=int),request.form.get("move_in",""),
                 request.form.get("quote"), target="saved_offers")
    saved = state()["saved"]
    if pid in saved:
        saved.remove(pid)
    if not request.form.get("remove"):
        saved.insert(0, pid)
    store()
    if request.headers.get("X-Nestly-Action")=="save":
        return dict(saved=pid in saved, activity=has_activity())
    return done("detail", "Saved properties updated.", pid=pid)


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
    remember(draft["pg"], r["id"], draft["move_in"], request.form.get("quote"))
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


@bp.route("/my-stays", methods=["GET","POST"])
def hub():
    data = state()
    default = "bookings" if data["bookings"] else "enquiries" if data["enquiries"] else "saved" if data["saved"] else "bookings"
    tab = request.args.get("tab",default)
    if tab not in ("bookings","saved","enquiries","notifications"):
        abort(404)
    if request.method=="POST":
        if tab!="notifications":
            abort(400)
        for item in data["alerts"]:
            item["read"]=True
        store()
        return redirect(url_for("portfolio.hub", tab=tab))
    saved = [saved_home(pid) for pid in data["saved"] if pid in catalogue()] if tab=="saved" else []
    return view("portfolio", tab=tab, visit_passed=visit_passed, data=data, saved=saved, homes=catalogue(), stamp=timestamp)


BUDGET_CAP = 10000


def budget_limit(value):
    return min(BUDGET_CAP, value) if value is not None else BUDGET_CAP


def sections(properties, *, limit=None, recent=False, preferences=None):
    """Each collection starts with the same eligible inventory, regardless of promotion."""
    prefs = session.get("browse", {}) if preferences is None else preferences
    budget = prefs.get("budget")
    ceiling = budget_limit(limit)
    by_id = {p["id"]:p for p in properties}
    eligible = [p for p in properties if p["bookable"] and not p.get("active_booking")]

    # Only the recommendations change room to match a sharing preference.
    # Other collections keep their own ordering and prices.
    recommended = []
    for original in eligible:
        p = original
        preferred = prefs.get("sharing")
        if preferred and preferred != p["sharing"]:
            candidate = home(p["id"])
            if offer(candidate, units(candidate), sharing=preferred,
                     facilities=prefs.get("facilities",()), budget=budget):
                p = candidate
            else:
                p = dict(p, alternative=True)
        recommended.append(p)

    history = []
    if recent:
        for entry in recent_visits():
            if entry["pg"] in by_id:
                history.append(restore(home(entry["pg"]),context=entry))

    def ranking(p):
        terms = set(prefs.get("q","").split()) - {"bangalore","bengaluru"}
        text = (p["locality"] + " " + p["name"]).casefold()
        matches = sum((
            bool(terms) and all(word in text for word in terms),
            budget is not None and p["rent"] <= budget,
            bool(prefs.get("sharing")) and prefs["sharing"]==p["sharing"],
            prefs.get("gender")==p["gender"],
            bool(prefs.get("facilities")) and set(prefs["facilities"])<=set(p["amenities"]),
        ))
        # Preference fit first. Then weigh trust, relative move-in cost and open beds.
        cheaper_than = sum(q["initial"] > p["initial"] for q in recommended)
        value = 25 * cheaper_than / max(1,len(eligible)-1)
        quality = .65 * (p["display_score"] or 0) + value + min(10, p["free_beds"]*3)
        return bool(p.get("alternative")), -matches, -quality, p["initial"], p["id"]

    top = [p for p in eligible if (p["display_stats"]["overall"] or 0) >= 4]
    return {
        "recommended": ("Recommended PGs", sorted(recommended,key=ranking)),
        "top": ("Top Rated", sorted(top,key=lambda p:(-p["display_stats"]["overall"],-len(p["feedback"]),p["id"]))),
        "budget": ("Budget", sorted((p for p in eligible if p["rent"]<=ceiling),
                                    key=lambda p:(p["rent"],p["initial"],p["id"]))),
        "featured": ("Featured", sorted((p for p in eligible if p["featured"]),key=lambda p:p["id"])),
        "recent": ("Recently viewed", history),
    }


def shortlist(ranked, size=4):
    """Keep the strongest match, then spread the preview across localities."""
    chosen = []
    for alternatives in (False, True):
        group = [p for p in ranked if bool(p.get("alternative")) == alternatives]
        for p in group:
            if not any(old["locality"]==p["locality"] for old in chosen):
                chosen.append(p)
        chosen.extend(p for p in group if p not in chosen)
        if len(chosen) >= size:
            break
    return chosen[:size]


def previews(groups):
    """Diversify only the Home previews. Each complete collection retains its rank."""
    shown = set()
    result = {}
    for key, (_, ranked) in groups.items():
        if key == "recent":
            result[key] = ranked
            continue
        if key == "recommended":
            cards = shortlist(ranked)
        else:
            fresh = [p for p in ranked if p["id"] not in shown]
            cards = (fresh or ranked)[:4]
        result[key] = cards
        shown.update(p["id"] for p in cards)
    return result


def reply(p, question, room=None):
    """Answer independent topics from recorded terms. Match words, never substrings."""
    text = question.casefold()
    answers = []

    def asks(pattern):
        return re.search(r"\b(?:" + pattern + r")\b",text)

    room = room or units(p)[0]
    if (asks("how much") and not asks("coffee|deposit|refund")) or asks("rent|monthly|price|pricing|cost|total|move[- ]in|charges?|fees?"):
        answers.append(f"Room {room['number']} costs ₹{rupees(room['rent'])} per month. "
                       f"With a ₹{rupees(room['deposit'])} security deposit and ₹{rupees(room['fees'])} in additional charges, "
                       f"the move-in total is ₹{rupees(room['total'])}.")
    elif asks("deposit|advance|refund"):
        answers.append(f"The security deposit for room {room['number']} is ₹{rupees(room['deposit'])}.")
    if asks("refund|deposit|advance|fees?|charges?"):
        answers.append(room["terms"])
    if asks("cancellation|cancel"):
        answers.append(room["cancellation"])
    if asks("meals?|food|breakfast|lunch|dinner|cook|kitchen|veg"):
        answers.append(p["food"])
    if re.search(r"\b(security|safe|guard|safety|cctv)\b",re.sub(r"\bsecurity[\s-]+deposit\b","",text)):
        answers.append(p["safety"])
    if asks("curfew|rules?|guests?|visitors?"):
        answers.append(p["rules"])
    if asks("wi[- ]?fi|internet|laundry|parking|gym|facilities|amenities|power|ac"):
        answers.append("Listed facilities include " + ", ".join(p["amenities"] + room["facilities"].split(",")) + ".")
    if asks("visits?|viewing|tour"):
        answers.append("Visit times (IST) are " + ", ".join(SLOTS) + ".")
    if asks("rooms?|vacancy|beds?|availability|sharing") or (asks("available") and not answers and not asks("coffee")):
        answers.append(f"Room {room['number']} · {room['sharing']} sharing · {room['open']} of {len(room['beds'])} beds open.")
    if asks("coffee"):
        answers.append("Coffee service isn’t listed.")
    return " ".join(answers) or "That information isn’t listed for this home."


def visit_passed(message):
    if not message.get("visit"):
        return False
    return (message["visit"], message.get("slot") or "16:00") <= (today(), datetime.now(IST).strftime("%H:%M"))


def visit_time(messages, ignore=None):
    from housing import valid_date
    day = valid_date(field("visit"), first_visit())
    slot = field("slot")
    if slot not in SLOTS:
        abort(400, "Choose one of the available visit times.")
    if any(m is not ignore and m.get("visit")==day and (m.get("slot") or "16:00")==slot and not m.get("cancelled")
           for m in messages):
        abort(409, "You already have a visit at this time. Choose another slot.")
    return day, slot


def message_notice(message, label):
    url = url_for("portfolio.hub", tab="enquiries", _anchor=message["ref"])
    notice(message["name"]+" · "+label,url)
    store()
    return redirect(url)


@bp.post("/my-stays/<int:pid>/enquiry")
def enquiry(pid):
    p = home(pid)
    messages = state()["enquiries"]
    visit,slot = None,None
    if request.form.get("visit") or request.form.get("slot"):
        visit,slot = visit_time(messages)
    question = request.form.get("question","").strip()
    if len(question)>800 or (not question and not visit):
        abort(400,"Enter a question of up to 800 characters or choose a visit date and time.")
    rid = request.form.get("unit",type=int) or choice(pid).get("unit") or pid*10
    room = next((r for r in units(p) if r["id"]==rid),None)
    if not room:
        abort(400, "Choose a room at this home.")
    message = dict(pg=pid,name=p["name"],question=question,visit=visit,slot=slot,unit=rid,
                   response=reply(p,question,room) if question else "",
                   created=timestamp(time.time()),ref=secrets.token_hex(6))
    messages.insert(0,message)
    del messages[40:]
    return message_notice(message,"Visit scheduled" if visit else "New reply")


@bp.post("/my-stays/visit/<ref>")
def change_visit(ref):
    messages = state()["enquiries"]
    m = next((m for m in messages if m["ref"]==ref and m.get("visit")),None)
    if not m:
        abort(404)
    if m.get("cancelled") or visit_passed(m):
        abort(409,"This visit can no longer be changed.")
    action = field("action")
    if action=="cancel":
        m["cancelled"]=True
    elif action=="reschedule":
        m["visit"],m["slot"]=visit_time(messages,ignore=m)
    else:
        abort(400, "Choose reschedule or cancel.")
    if m["response"].startswith("Your visit is scheduled for "):
        m["response"]=""
    return message_notice(m,"Visit cancelled" if action=="cancel" else "Visit rescheduled")
