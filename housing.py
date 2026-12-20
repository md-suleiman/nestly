"""Accommodation requests. Mutations run under the app's existing transaction lock."""

from datetime import date, timedelta
import time
import catalogue
from flask import redirect, url_for

from flask import Blueprint, Response, abort, g, request, session
from inventory import property_for, room_data, today, timestamp
from model import FACILITIES
from preview_data import shared_account
from web import rupees, done, field, insert_id, number, one, role, rows, run, save_image, view

bp = Blueprint("stay", __name__)
bp.add_app_template_filter(timestamp, "localtime")


def now():
    return int(time.time())


def valid_date(value, earliest=None):
    try:
        day = date.fromisoformat(value)
    except ValueError:
        abort(400, "Choose a valid date.")
    if (
        day.isoformat() != value
        or value < (earliest or today())
        or day > date.fromisoformat(today()) + timedelta(days=730)
    ):
        abort(400, "Choose an available date within the next two years.")
    return value


def audit(subject, oid, action, demo=0, system=False):
    run(
        "insert into audit_log(actor,subject,record_id,action,created,demo) values(?,?,?,?,?,?)",
        None if system else g.user["id"],
        subject,
        oid,
        action,
        now(),
        int(demo),
    )


def notify(uid, message, link):
    run(
        "insert into notices(recipient,message,link,created) values(?,?,?,?)",
        uid,
        message,
        link,
        now(),
    )


def alert_admins(message, link):
    for admin in rows("select id from users where role='admin' and active=1"):
        notify(admin["id"], message, link)


def booking_notice(bid, student, owner, text, demo, system=False):
    audit("booking", bid, text, demo, system)
    for uid in (student, owner):
        if text in ("Accepted","Confirmed","Rejected","Cancelled","Hold expired","Checked in","Completed"):
            run("""update notices set seen=1 where recipient=? and link=? and seen=0
                   and message in (?,?,?)""",uid,f"/bookings/{bid}",
                *[f"Booking #{bid} · {stage}" for stage in ("Request pending","Accepted","Confirmed")])
        notify(uid, f"Booking #{bid} · {text}", f"/bookings/{bid}")


def expire():
    if g.get("fixtures"):
        run("update simulations set status='expired', expires=null where expires<=?",now())
    # Writers are serialized. Reads also exclude elapsed holds in the live inventory join.
    for b in rows(
        """select k.id,k.student,p.owner,p.demo from bookings k join beds b on b.id=k.bed
                 join rooms r on r.id=b.room join pgs p on p.id=r.pg where k.expires<=? and (p.demo=0 or ?=1)""",
        now(),int(g.get("fixtures",False)),
    ):
        run("update bookings set status='expired',expires=null where id=?", b["id"])
        booking_notice(
            b["id"], b["student"], b["owner"], "Hold expired", b["demo"], True
        )


@bp.app_context_processor
def inbox_badge():
    unread = 0
    if g.get("user"):
        unread = one(
            "select count(*) n from notices where recipient=? and seen=0", g.user["id"]
        )["n"]
    return dict(unread=unread, today=today())


@bp.route("/notifications", methods=["GET", "POST"])
@role()
def notifications():
    uid = g.user["id"]
    if request.method == "POST":
        if request.form.get("all"):
            run("update notices set seen=1 where recipient=?", uid)
        else:
            nid = number("notice", 1, 2**31 - 1)
            if not run(
                "update notices set seen=1 where id=? and recipient=?", nid, uid
            ).rowcount:
                abort(404)
        return done("stay.notifications", "Notifications updated.")
    return view(
        "notifications",
        notices=rows("select * from notices where recipient=? order by id desc", uid),
    )


@bp.route("/owner/<int:pid>/rooms", methods=["GET", "POST"])
@role("owner")
def manage(pid):
    p = property_for(pid, manage=True)
    if request.method == "GET":
        return view(
            "rooms", p=p, units=room_data(pid, photos=True).get(pid, []), manage=True
        )
    action = field("action")
    if action not in ("add", "edit", "bed", "expand"):
        abort(400)
    if action != "add":
        rid = number("room", 1, 2**31 - 1)
        room = one("select * from rooms where pg=? and id=?", pid, rid)
        if not room:
            abort(404)
        if number("version", 1, 2**31 - 1) != room["version"]:
            abort(409, "Room information changed. Reload it before saving.")
    if action in ("add", "edit"):
        label = field("number", 20).upper()
        if one(
            "select id from rooms where pg=? and number=? and id<>?",
            pid,
            label,
            0 if action == "add" else rid,
        ):
            abort(409, "That room number is already in use.")
        data = (
            label,
            field("category", 60),
            number("rent", 1, 10000000),
            number("deposit", 0, 10000000),
            number("fees", 0, 10000000),
            ",".join(f for f in FACILITIES if f in request.form.getlist("facility")),
            field("terms", 600),
            field("cancellation", 600),
        )
        if action == "add":
            rid = insert_id(
                """insert into rooms(number,category,rent,deposit,fees,facilities,terms,cancellation,pg)
                            values(?,?,?,?,?,?,?,?,?)""",
                *data,
                pid,
            )
            start = valid_date(field("available_from"))
            for i in range(number("capacity", 1, 16)):
                run(
                    "insert into beds(room,label,available_from,state) values(?,?,?,'available')",
                    rid,
                    chr(65 + i),
                    start,
                )
        else:
            if label != room["number"] and live_room(rid):
                abort(409, "Wait for active bookings to end before renaming this room.")
            run(
                """update rooms set number=?,category=?,rent=?,deposit=?,fees=?,facilities=?,terms=?,cancellation=?
                   where id=?""",
                *data,
                rid,
            )
        images = [image for image in request.files.getlist("images") if image.filename]
        if (
            len(images)
            + one("select count(*) n from room_photos where room=?", rid)["n"]
            > 6
        ):
            abort(
                400,
                "Keep up to six photos per room. Remove older images in the listing gallery.",
            )
        for image in images:
            name = save_image("media", upload=image)
            ph = insert_id(
                """insert into photos(pg,uploader,path,source,created,caption)
                            values(?,?,?,'owner',?,?)""",
                pid,
                g.user["id"],
                "/media/" + name,
                today(),
                "Room " + label,
            )
            run("insert into room_photos(room,photo) values(?,?)", rid, ph)
    else:
        bed_label = field("label", 12).upper()
        start = valid_date(
            field("available_from"), "1900-01-01" if action == "bed" else today()
        )
        bed = number("bed", 1, 2**31 - 1) if action == "bed" else 0
        if one(
            "select id from beds where room=? and label=? and id<>?",
            rid,
            bed_label,
            bed,
        ):
            abort(409, "Bed labels must be unique within a room.")
        if action == "expand":
            if (
                live_room(rid)
                or one("select count(*) n from beds where room=?", rid)["n"] >= 16
            ):
                abort(
                    409, "Only rooms without active bookings can expand, up to 16 beds."
                )
            run(
                "insert into beds(room,label,available_from,state) values(?,?,?,'available')",
                rid,
                bed_label,
                start,
            )
        else:
            state = field("state")
            if state not in ("available", "unavailable", "reserved", "occupied"):
                abort(400)
            if not one("select id from beds where id=? and room=?", bed, rid):
                abort(404)
            if one(
                "select id from bookings where bed=? and status in ('pending','accepted','confirmed')",
                bed,
            ):
                abort(409, "Manage this bed through its active booking.")
            run(
                "update beds set state=?,label=?,available_from=? where id=?",
                state,
                bed_label,
                start,
                bed,
            )
    if action != "add":
        run("update rooms set version=version+1 where id=?", rid)
    audit("room", rid, action, p["demo"])
    return done("stay.manage", "Inventory saved.", pid=pid, _anchor=f"room-{rid}")


def live_room(rid):
    return one(
        """select k.id from bookings k join beds b on b.id=k.bed
                where b.room=? and k.status in ('pending','accepted','confirmed')""",
        rid,
    )


def units_for(p):
    if catalogue.example(p):
        return [catalogue.simulated_room(p)]
    return room_data(p["id"],photos=True).get(p["id"],[])


@bp.get("/pg/<int:pid>/rooms")
def rooms(pid):
    import portfolio
    if g.get("portfolio"):
        p = portfolio.restore(portfolio.home(pid),request.args.get("unit",type=int),
                              request.args.get("move_in",""),any_date=request.args.get("dates")=="any"
                              or ("unit" in request.args and not request.args.get("move_in")))
        portfolio.record_visit(p)
        units = sorted(p["units"],key=lambda unit: unit["id"]!=p["preferred_room"])
        return view("rooms",p=p,units=units,manage=False,move_date=p["travel_date"])
    p=dict(property_for(pid))
    p["cover"]=one("""select path from photos where pg=? and source='owner'
        and status='published' order by is_cover desc,id limit 1""",pid)
    p["cover"]=p["cover"]["path"] if p["cover"] else None
    units=units_for(p)
    selected=request.args.get("unit",type=int)
    units.sort(key=lambda unit:unit["id"]!=selected)
    return view("rooms",p=p,units=units,manage=False)


def current_offer(draft):
    p=property_for(draft["pg"])
    if not catalogue.example(p) and g.user and (g.user["role"]!="student" or shared_account(g.user)!=bool(p["demo"])):
        abort(403,"Use a student account for this home.")
    for unit in units_for(p):
        if unit["id"]!=draft["room"]: continue
        for bed in unit["beds"]:
            if bed["id"]==draft["bed"] and bed["state"]=="available" and unit["version"]==draft["version"]:
                valid_date(draft["move_in"],max(bed["available_from"],today()))
                if unit.get("current"):
                    abort(409,"Continue your existing simulation from Simulated bookings.")
                return p,unit,bed
    abort(409,"The bed or price has changed. Choose an available bed again.")


@bp.post("/pg/<int:pid>/choose")
def choose(pid):
    import secrets
    draft=dict(pg=pid,room=number("room",1,2**31-1),bed=number("bed",1,2**31-1),
               version=number("version",1,2**31-1),move_in=valid_date(field("move_in")),
               nonce=secrets.token_urlsafe(18))
    if g.get("portfolio"):
        import portfolio
        return portfolio.choose(draft)
    p,r,b=current_offer(draft)
    session["draft"]=draft
    if catalogue.example(p):
        session.setdefault("trial_key",secrets.token_urlsafe(32))
    elif not g.user and not request.form.get("review"):
        return redirect(url_for("login",resume="booking"))
    return redirect(url_for("stay.checkout"))


@bp.route("/review-booking",methods=["GET","POST"])
def checkout():
    draft=session.get("draft")
    if not draft:
        abort(409,"This booking step is no longer active. Check your bookings before starting again.")
    p,r,bed=current_offer(draft)
    trial=catalogue.example(p)
    if not trial and not g.user and request.method=="POST":
        return redirect(url_for("login",resume="booking"))
    if request.method=="POST":
        if request.form.get("nonce")!=draft["nonce"]:
            abort(409,"Your selection changed in another tab. Review the latest offer.")
        if request.form.get("terms")!="yes": abort(400,"Accept the terms to continue.")
        if trial: return catalogue.submit(p,bed["id"],draft["move_in"])
        return reserve(p,draft["bed"],draft["version"],draft["move_in"])
    return view("checkout",p=p,r=r,bed=bed,draft=draft,trial=trial)


def student_home(pid):
    p = property_for(pid)
    if catalogue.example(p):
        abort(403)
    if bool(p["demo"]) != shared_account(g.user):
        abort(403)
    return p


@bp.post("/pg/<int:pid>/request")
@role("student")
def book(pid):
    p = student_home(pid)
    if request.form.get("terms")!="yes":
        abort(400,"Read and accept the deposit and cancellation conditions.")
    return reserve(p,number("bed",1,2**31-1),number("version",1,2**31-1),field("move_in"))


def reserve(p, bed, version, intended):
    pid=p["id"]
    uid=g.user["id"]
    r = one(
        """select r.*,b.label,b.available_from,b.state from beds b join rooms r on b.room=r.id
             where b.id=? and r.pg=?""",
        bed,
        pid,
    )
    if not r:
        abort(404)
    if r["state"] != "available" or r["version"] != version:
        abort(409, "The room has changed. Review current availability and pricing.")
    move_in = valid_date(intended, max(r["available_from"], today()))
    if request.form.get("terms") != "yes":
        abort(400, "Read and accept the deposit and cancellation conditions.")
    if one(
        """select k.id from bookings k join beds b on b.id=k.bed join rooms r on r.id=b.room
           where k.status in ('pending','accepted','confirmed') and (k.bed=? or (k.student=? and r.pg=?))""",
        bed,
        uid,
        pid,
    ):
        abort(409, "This bed is held or you already have a live booking at this PG.")
    if (
        one(
            "select count(*) n from bookings where student=? and created>?",
            uid,
            now() - 86400,
        )["n"]
        >= 10
        or one(
            "select count(*) n from bookings where student=? and status in ('pending','accepted')",
            uid,
        )["n"]
        >= 3
    ):
        abort(429, "You can hold three requests at once and send ten per day.")
    bid = insert_id(
        """insert into bookings(bed,student,status,created,expires,move_in,home,unit,rent,deposit,fees,terms,cancellation)
           values(?,?,'pending',?,?,?,?,?,?,?,?,?,?)""",
        bed,
        uid,
        now(),
        now() + 86400,
        move_in,
        p["name"],
        f'{r["number"]} · {r["category"]} · Bed {r["label"]}',
        r["rent"],
        r["deposit"],
        r["fees"],
        r["terms"],
        r["cancellation"],
    )
    session.pop("draft",None)
    booking_notice(bid, uid, p["owner"], "Request pending", p["demo"])
    return done(
        "stay.booking", "Request sent. The owner has 24 hours to respond.", bid=bid
    )


BOOKING_SQL = """select k.*,p.id pg,p.owner,p.demo,p.status listing_status,u.name student_name,
    u.active student_active,o.active owner_active from bookings k join beds b on b.id=k.bed
    join rooms r on r.id=b.room join pgs p on p.id=r.pg join users u on u.id=k.student
    join users o on o.id=p.owner """


def scope():
    if g.user["role"] == "admin":
        return "p.demo=0", ()
    column = "p.owner" if g.user["role"] == "owner" else "k.student"
    return column + "=? and p.demo=?", (g.user["id"], int(shared_account(g.user)))


def accessible(bid):
    clause, args = scope()
    b = one(BOOKING_SQL + " where k.id=? and " + clause, bid, *args)
    if not b:
        abort(404)
    return b


def transitions(b, actor=None, allow_virtual_arrival=False):
    status = b["status"]
    who = actor or g.user["role"]
    if b["checked_in"]:
        return (
            {"complete": "Check out"}
            if who == "owner" and status == "confirmed"
            else {}
        )
    if status not in ("pending", "accepted", "confirmed"):
        return {}
    active = (
        b["listing_status"] in ("approved", "workspace")
        and b["owner_active"]
        and b["student_active"]
    )
    if who == "student":
        options = (
            {"confirm": "Confirm booking"} if active and status == "accepted" else {}
        )
        return {
            **options,
            "cancel": "Cancel request" if status == "pending" else "Cancel booking",
        }
    if who == "owner":
        if status == "pending":
            options = {"accept": "Accept request"} if active else {}
            return {**options, "reject": "Reject request"}
        options = (
            {"checkin": "Record check-in"}
            if active and status == "confirmed" and (allow_virtual_arrival or b["move_in"] <= today())
            else {}
        )
        return {**options, "cancel": "Cancel reservation"}
    return {}


def next_status(action):
    return {
        "accept": "accepted",
        "reject": "rejected",
        "confirm": "confirmed",
        "cancel": "cancelled",
        "checkin": "confirmed",
        "complete": "completed",
    }[action]


@bp.post("/bookings/<int:bid>/change")
@role("owner", "student")
def change(bid):
    b = accessible(bid)
    action = field("action")
    if action not in transitions(b):
        abort(409, "This action is unavailable for the current booking.")
    status = next_status(action)
    deadline = now() + 48 * 3600 if action == "accept" else None
    run(
        """update bookings set status=?,expires=?,checked_in=?,checked_out=? where id=?""",
        status,
        deadline,
        today() if action == "checkin" else b["checked_in"],
        today() if action == "complete" else None,
        bid,
    )
    msg = "Checked in" if action == "checkin" else status.title()
    booking_notice(bid, b["student"], b["owner"], msg, b["demo"])
    return done("stay.booking", "Booking updated.", bid=bid)


def ledger(b):
    entries = rows("select * from payment_records where booking=? order by id", b["id"])
    received = {k: 0 for k in ("rent", "deposit", "fees")}
    balance = received.copy()
    for e in entries:
        if e["direction"] == "received":
            received[e["kind"]] += e["amount"]
            balance[e["kind"]] += e["amount"]
        else:
            balance[e["kind"]] -= e["amount"]
    total = b["rent"] + b["deposit"] + b["fees"]
    net = sum(balance.values())
    if not entries:
        status = "No payments recorded"
    elif not net:
        status = "Refunded"
    elif received != balance:
        status = "Partially refunded"
    else:
        status = "Recorded in full" if net == total else "Partially recorded"
    return dict(
        entries=entries,
        total=total,
        outstanding=total-sum(received.values()) if b["status"] in ("confirmed","completed") else None,
        refunds=sum(received.values())-net,
        net=net,
        status=status,
        balance=balance,
        received=received,
    )


@bp.post("/bookings/<int:bid>/record")
@role("owner")
def record(bid):
    b = accessible(bid)
    data = ledger(b)
    kind = field("kind")
    direction = field("direction")
    reference = field("reference", 64).upper()
    amount = number("amount", 1, 10000000)
    if (
        kind not in data["balance"]
        or direction not in ("received", "refunded")
        or request.form.get("attest") != "yes"
    ):
        abort(400, "Confirm the transaction type and receipt.")
    if direction == "received":
        if b["status"] not in ("confirmed", "completed"):
            abort(409, "Only confirmed stays can have payments recorded.")
        limit = b[kind] - data["received"][kind]
    else:
        limit = data["balance"][kind]
    if amount > limit:
        abort(400, "Amount exceeds the remaining charge or recorded funds.")
    if any(e["reference"] == reference for e in data["entries"]):
        abort(409, "This receipt reference is already recorded.")
    run(
        """insert into payment_records(booking,recorder,kind,direction,amount,reference,created)
           values(?,?,?,?,?,?,?)""",
        bid,
        g.user["id"],
        kind,
        direction,
        amount,
        reference,
        now(),
    )
    booking_notice(
        bid,
        b["student"],
        b["owner"],
        f"{kind.title()} {direction} · ₹{rupees(amount)} recorded by owner",
        b["demo"],
    )
    return done(
        "stay.booking",
        "Record added. Nestly did not transfer funds.",
        bid=bid,
        _anchor="payments",
    )


@bp.get("/bookings/<int:bid>/statement")
@role()
def statement(bid):
    b = accessible(bid)
    data = ledger(b)
    if b["status"] not in ("confirmed", "completed", "cancelled"):
        abort(409, "This booking has no statement yet.")
    lines = [
        (
            "Nestly · Booking statement"
            if not b["demo"]
            else "SIMULATION ONLY · No real reservation or payment"
        ),
        f'#{bid} · {b["status"].upper()} · {b["student_name"]}',
        b["home"],
        b["unit"],
        f'Move-in: {b["move_in"]} · Check-in: {b["checked_in"] or "—"} · Check-out: {b["checked_out"] or "—"}',
        f'Monthly rent: ₹{rupees(b["rent"])}   Deposit: ₹{rupees(b["deposit"])}   Additional charges: ₹{rupees(b["fees"])}',
        f'First month total: ₹{rupees(data["total"])}',
        "Deposit terms: " + b["terms"],
        "Cancellation and refunds: " + b["cancellation"],
        "",
        "Owner records only. Nestly does not process or verify payments.",
    ]
    for e in data["entries"]:
        lines.append(
            f'{timestamp(e["created"])} · {e["kind"]} {e["direction"]} ₹{rupees(e["amount"])} · {e["reference"]}'
        )
    lines.append(f'Net recorded: ₹{rupees(data["net"])} · {data["status"]}')
    lines.append(f'Refunds recorded: ₹{rupees(data["refunds"])}')
    if data["outstanding"] is not None:
        lines.append(f'Initial charges outstanding: ₹{rupees(data["outstanding"])}')
    return Response(
        "\n".join(lines),
        mimetype="text/plain",
        headers={"Content-Disposition": f'attachment; filename="nestly-{bid}.txt"'},
    )


@bp.get("/bookings/<int:bid>")
@role()
def booking(bid):
    b = accessible(bid)
    return view(
        "booking",
        b=b,
        actions=transitions(b),
        money=ledger(b),
        disputes=rows("select * from disputes where booking=? order by id desc", bid),
        events=rows(
            "select * from audit_log where subject='booking' and record_id=? order by id desc",
            bid,
        ),
    )


@bp.post("/bookings/<int:bid>/dispute")
@role("owner", "student", "admin")
def dispute(bid):
    b = accessible(bid)
    if b["demo"]:
        abort(403)
    uid = g.user["id"]
    if g.user["role"] == "admin":
        did = number("dispute", 1, 2**31 - 1)
        if not run(
            """update disputes set resolution=?,resolved_by=? where id=? and booking=? and resolution is null""",
            field("resolution", 800),
            uid,
            did,
            bid,
        ).rowcount:
            abort(404)
        msg = "Dispute resolved"
    else:
        if one(
            "select id from disputes where booking=? and reporter=? and resolution is null",
            bid,
            uid,
        ):
            abort(409, "Your report is already open.")
        run(
            "insert into disputes(booking,reporter,reason,created) values(?,?,?,?)",
            bid,
            uid,
            field("reason", 800),
            now(),
        )
        msg = "Dispute opened"
        alert_admins(f"Dispute for booking #{bid}", f"/bookings/{bid}#disputes")
    booking_notice(bid, b["student"], b["owner"], msg, False)
    return done("stay.booking", msg + ".", bid=bid, _anchor="disputes")


@bp.post("/pg/<int:pid>/enquiry")
@role("student")
def enquire(pid):
    p = student_home(pid)
    uid = g.user["id"]
    question = field("question", 800)
    visit = request.form.get("visit") or None
    if visit:
        valid_date(visit)
    recent = rows(
        "select * from enquiries where student=? and created>?", uid, now() - 3600
    )
    if (
        len(recent) >= 8
        or sum(e["pg"] == pid for e in recent) >= 3
        or any(
            e["pg"] == pid and e["question"] == question and e["visit"] == visit
            for e in recent
        )
    ):
        abort(429, "Check your previous enquiries. Please wait before sending another.")
    eid = insert_id(
        "insert into enquiries(pg,student,question,visit,created) values(?,?,?,?,?)",
        pid,
        uid,
        question,
        visit,
        now(),
    )
    notify(
        p["owner"],
        ("Visit requested" if visit else "New enquiry") + " · " + p["name"],
        f"/enquiries#thread-{eid}",
    )
    return done("stay.enquiries", "Sent to the owner.", _anchor=f"thread-{eid}")


@bp.route("/enquiries", methods=["GET", "POST"])
@role("owner", "student")
def enquiries():
    clause, args = scope()
    sql = (
        """select k.*,p.name,p.demo,u.name student_name from enquiries k join pgs p on p.id=k.pg
            join users u on u.id=k.student where """
        + clause
    )
    if request.method == "POST":
        if g.user["role"] != "owner":
            abort(403)
        eid = number("enquiry", 1, 2**31 - 1)
        e = one(sql + " and k.id=?", *args, eid)
        if not e:
            abort(404)
        decision = field("decision")
        if decision not in (("accepted", "declined") if e["visit"] else ("answered",)):
            abort(400)
        if e["reply"] or (
            e["visit"] and e["visit"] < today() and decision == "accepted"
        ):
            abort(409, "This request has been answered or the visit date has passed.")
        run(
            "update enquiries set reply=?,decision=?,responded=? where id=?",
            field("reply", 800),
            decision,
            now(),
            eid,
        )
        run("update notices set seen=1 where recipient=? and link=?",g.user["id"],f"/enquiries#thread-{eid}")
        notify(
            e["student"],
            ("Visit " + decision if e["visit"] else "Owner replied")
            + " · "
            + e["name"],
            f"/enquiries#thread-{eid}",
        )
        return done("stay.enquiries", "Reply sent.", _anchor=f"thread-{eid}")
    return view("enquiries", threads=rows(sql + " order by k.id desc", *args))


@bp.post("/admin/contacts/<int:pid>/verify")
@role("admin")
def verify_contact(pid):
    p = one("select * from pgs where id=? and demo=0", pid)
    if not p:
        abort(404)
    if not g.get("fixtures") and request.form.get("decision")=="verify":
        proof=one("select proof from listing_profiles where pg=?",pid)
        if not proof or not proof["proof"]:
            abort(409,"The owner must submit an ownership document before verification.")
    if field("contact") != p["contact"]:
        abort(409, "The contact address changed. Review the listing again.")
    verify = field("decision")
    if verify not in ("verify", "revoke"):
        abort(400)
    run(
        """insert into contact_settings(pg,verified_by) values(?,?)
        on conflict(pg) do update set verified_by=excluded.verified_by""",
        pid,
        g.user["id"] if verify == "verify" else None,
    )
    audit("contact", pid, verify)
    notify(
        p["owner"],
        "Contact "
        + ("verified" if verify == "verify" else "verification withdrawn")
        + " · "
        + p["name"],
        f"/owner/{pid}/edit",
    )
    return done("dashboard", "Contact status updated.", _anchor="listings")


def dashboard_data():
    clause, args = scope()
    bookings = rows(
        BOOKING_SQL + " where " + clause + " order by k.move_in desc,k.id desc", *args
    )
    active=[b for b in bookings if b["status"] in ("pending","accepted","confirmed")]
    active.sort(key=lambda b:(b["expires"] is None,b["expires"] or 0,b["move_in"]))
    archive=[b for b in bookings if b["status"] not in ("pending","accepted","confirmed")]
    queues=dict(bookings=active,past=archive,
                arrivals=[b for b in active if b["status"]=="confirmed" and not b["checked_in"]],
                occupied=[b for b in active if b["checked_in"]])
    if g.user["role"] == "admin":
        return dict(
            **queues,
            cases=rows(
                """select d.*,k.home from disputes d join bookings k on k.id=d.booking
                     where d.resolution is null order by d.id"""
            ),
            history=rows(
                """select a.*,u.name from audit_log a left join users u on u.id=a.actor
                     where a.demo=0 order by a.id desc limit 50"""
            ),
        )
    inbox = one(
        "select count(*) n from enquiries k join pgs p on p.id=k.pg where "
        + clause
        + " and k.reply is null",
        *args,
    )["n"]
    training = None
    if shared_account(g.user) and g.user["role"] == "student":
        training = one(
            """select p.id,p.name from pgs p join users u on u.id=p.owner
              where p.demo=1 and p.status='workspace' and u.active=1 order by p.id limit 1"""
        )
    compare_ids = session.get("compare", [])
    selection = (
        rows(
            "select id,name from pgs where status='approved' and id in ("
            + ",".join("?" for _ in compare_ids)
            + ")",
            *compare_ids,
        )
        if compare_ids
        else []
    )
    return dict(
        **queues, waiting=inbox, training=training, selection=selection
    )
