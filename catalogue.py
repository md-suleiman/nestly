"""Private booking scenarios for fictional catalogue homes.

A random capability in Flask's signed HttpOnly session authorizes only one visitor's
simulation. Only a digest is stored. No user or accommodation role is granted.
"""
import hashlib
import time

from flask import Blueprint, abort, g, request, session
from web import done, field, insert_id, one, rows, run, view

bp=Blueprint("catalogue",__name__)
SHARING={"Aster House":"Double","The Maple Residence":"Single","Olive Grove PG":"Triple",
         "Campus Corner":"Double","Cedar House":"Single"}


def example(p):
    return bool(p["demo"] and p["status"]=="approved")


def identity():
    key=session.get("trial_key")
    return hashlib.sha256(key.encode()).hexdigest() if key else None


def history():
    if "scenarios" not in g:
        g.scenarios=[]
        if identity():
            for row in rows("""select s.*,p.name,p.locality from simulations s join pgs p on p.id=s.pg
                          where s.visitor=? and p.demo=1 and p.status='approved' order by s.id desc""",identity()):
                b=dict(row)
                if b["expires"] and b["expires"]<=int(time.time()):
                    b.update(status="expired",expires=None)
                g.scenarios.append(b)
    return g.scenarios


def simulated_room(p):
    from inventory import today
    sharing=SHARING.get(p["name"],p["sharing"])
    capacity={"Single":1,"Double":2,"Triple":3,"Four or more":4}.get(sharing,2)
    current=next((b for b in history() if b["pg"]==p["id"] and b["status"] in ("pending","accepted","confirmed")),None)
    beds=[]
    for n in range(1,capacity+1):
        held=current and current["bed"]==n
        state=("occupied" if current["checked_in"] else "reserved") if held else "available"
        beds.append(dict(id=n,label=chr(64+n),state=state,available_from=today()))
    return dict(id=1,number="101",category=sharing+" room",sharing=sharing,facilities=p["facilities"],
                rent=p["rent"],deposit=p["deposit"],fees=0,total=p["rent"]+p["deposit"],
                terms="In this simulation the deposit is refundable after inspection. No money changes hands.",
                cancellation="Cancel before simulated check-in at no charge.",
                version=1,beds=beds,open=capacity-int(bool(current)),photos=[],current=current)


@bp.get("/simulation")
def index():
    return view("simulation",records=history(),b=None)


@bp.route("/simulation/<int:bid>",methods=["GET","POST"])
def track(bid):
    from housing import transitions, next_status
    from inventory import today
    b=next((x for x in history() if x['id']==bid),None)
    if not b:
        abort(404)
    actor=session.get("trial_role","student")
    actions=transitions(dict(b,listing_status="approved",owner_active=True,student_active=True),
                        actor,allow_virtual_arrival=True)
    if request.method=="POST":
        action=field("action")
        if action=="switch":
            session["trial_role"]="owner" if actor=="student" else "student"
            return done("catalogue.track","Switched simulation view.",bid=bid)
        if action not in actions:
            abort(409,"This simulation changed. Check its current status.")
        status=next_status(action)
        checked=b["move_in"] if action=="checkin" else b["checked_in"]
        departure=max(today(),checked) if action=="complete" else None
        run("""update simulations set status=?,expires=?,checked_in=?,checked_out=?
               where id=? and visitor=?""",status,int(time.time())+172800 if action=="accept" else None,
               checked,departure,bid,identity())
        return done("catalogue.track","Simulation updated.",bid=bid)
    return view("simulation",b=b,actor=actor,actions=actions)


def submit(p,bed,move_in):
    if not example(p) or not identity():
        abort(403)
    if any(b["pg"]==p["id"] and b["status"] in ("pending","accepted","confirmed") for b in history()):
        abort(409,"You have an active simulation here. Open your simulated bookings to continue.")
    now=int(time.time())
    if sum(b["created"]>=now-3600 for b in history())>=12:
        abort(429,"Please wait before starting another simulation.")
    bid=insert_id("""insert into simulations(visitor,pg,bed,rent,deposit,move_in,created,expires,status)
          values(?,?,?,?,?,?,?,?,'pending')""",identity(),p["id"],bed,p["rent"],p["deposit"],move_in,now,now+86400)
    session["trial_role"]="student"
    session.pop("draft",None)
    return done("catalogue.track","Simulated request sent. Switch to the owner view to respond.",bid=bid)
