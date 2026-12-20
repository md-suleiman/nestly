import io
import housing
import catalogue
import portfolio
from inventory import listing_offers, offer, room_data, today
from preview_data import ALIASES, DOMAIN, shared_account
import hmac
import math
import os
import re
import secrets
import time
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    request,
    send_from_directory,
    send_file,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from web import rupees, rows, one, run, insert_id, view, done, role, field, number, save_image
from summaries import summary
from model import (
    FACILITIES,
    FOOD,
    SAFETY,
    LOCALITIES,
    COORDS,
    TODAY,
    connect,
    details, details_for,
    init,
    km,
)

ROOT = Path(__file__).resolve().parent
DATA = Path(os.getenv("NESTLY_DATA_DIR") or ROOT / "instance").resolve()
HOSTED = bool(os.getenv("VERCEL"))
REMOTE = bool(os.getenv("DATABASE_URL"))
DEMO = not HOSTED and not REMOTE and os.getenv("NESTLY_DEMO", "1") == "1"
PORTFOLIO = not DEMO and os.getenv("NESTLY_PORTFOLIO", "1" if HOSTED else "0")=="1"
if HOSTED and not REMOTE:
    raise RuntimeError("Set DATABASE_URL to a persistent PostgreSQL database before deployment.")

def private_key(filename):
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / filename
    if not path.exists():
        try:
            with path.open("x") as output:
                output.write(secrets.token_urlsafe(36))
        except FileExistsError:
            pass
    return path.read_text().strip()

secret = os.getenv("NESTLY_SECRET_KEY")
if (REMOTE or HOSTED) and not secret:
    raise RuntimeError("Set NESTLY_SECRET_KEY before deployment.")
app = Flask(__name__)
app.jinja_env.filters["rupees"] = rupees
# Version styles and scripts across releases. Private pages keep no-store.
asset_version = os.environ.get("VERCEL_GIT_COMMIT_SHA", "")[:12]
app.jinja_env.globals["asset_version"] = asset_version


@app.template_filter()
def asset(path):
    """Only revision public files. User uploads and evidence retain their own routes."""
    if asset_version and isinstance(path, str) and path.startswith("/static/"):
        return f"{path}?v={asset_version}"
    return path

app.register_blueprint(housing.bp)
if PORTFOLIO:
    app.register_blueprint(portfolio.bp)
if DEMO:
    app.register_blueprint(catalogue.bp)
app.config.update(SECRET_KEY=secret or private_key("session.key"),
                  MAX_CONTENT_LENGTH=4*1024*1024, SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=HOSTED or os.getenv("NESTLY_COOKIE_SECURE")=="1")

def database():
    if REMOTE:
        from postgres import open_database
        return open_database()
    return connect(DATA / "nestly.sqlite3")

if not REMOTE:
    _db=database()
    init(_db,DEMO,private_key("preview.key") if DEMO else None)
    _db.close()

@app.before_request
def prepare():
    g.fixtures = DEMO
    if request.endpoint == "static":
        if not DEMO and request.path.startswith("/static/images/") and request.path != "/static/images/hero.jpg":
            if PORTFOLIO and request.view_args.get("filename","").removeprefix("images/") in portfolio.PHOTOS:
                return
            abort(404)
        return
    session.pop("move_date", None)  # Retire legacy discovery limits.
    if not DEMO:
        if request.endpoint in {"practice_review","practice_photo","practice_media"}:
            abort(404)
        if "trial_key" in session:
            for key in ("trial_key","trial_role","draft","_flashes"):
                session.pop(key,None)
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    if request.method == "POST" and not hmac.compare_digest(
        session["csrf"].encode(), request.form.get("csrf", "").encode()
    ):
        abort(400, "This form expired. Reload the page and try again.")
    if request.method=="POST" and any("\x00" in v for _,v in request.form.items(multi=True)):
        abort(400,"Remove invalid characters and try again.")
    g.db = database()
    write = request.method == "POST"
    if write:
        g.db.execute("select pg_advisory_xact_lock(615272)" if REMOTE else "BEGIN IMMEDIATE")
    g.portfolio = PORTFOLIO and not one(
        "select 1 from pgs p join users u on u.id=p.owner where "+PUBLIC+" limit 1")
    isolated = request.blueprint=="portfolio" or (g.portfolio and (
        (request.view_args or {}).get("pid") in portfolio.catalogue()
        or request.endpoint=="compare"))
    sweep = not isolated and not write and (request.endpoint == "dashboard" or request.blueprint=="stay") and one(
        """select k.id from bookings k join beds b on b.id=k.bed join rooms r on r.id=b.room
           join pgs p on p.id=r.pg where k.expires<=? and (p.demo=0 or ?=1) limit 1""",housing.now(),int(DEMO))
    if sweep:
        g.db.execute("select pg_advisory_xact_lock(615272)" if REMOTE else "BEGIN IMMEDIATE")
    if (write and not isolated) or sweep:
        housing.expire()
        if sweep:
            g.db.commit()
    g.user = one("""select u.id,u.role,u.name,u.email,u.demo from users u
        left join session_epochs e on e.account=u.id
        where u.id=? and u.active=1 and coalesce(e.epoch,0)=? and (u.demo=0 or ?=1)""",
        session.get("uid"),session.get("epoch",0),int(DEMO)) if session.get("uid") else None
    if not DEMO and session.get("compare"):
        ids=session["compare"]
        visible_ids=set(ids).intersection(portfolio.catalogue()) if g.portfolio else {r["id"] for r in rows("select id from pgs where demo=0 and id in ("+
                     ",".join("?" for _ in ids)+")",*ids)}
        if len(visible_ids)!=len(ids):
            session["compare"]=[x for x in ids if x in visible_ids]
            session["compare_rooms"]={k:v for k,v in session.get("compare_rooms",{}).items() if int(k) in visible_ids}
    if write and g.user:
        if request.files:
            throttle("upload",g.user["id"],30)
        if request.endpoint=="report":
            throttle("report",g.user["id"],10)
    if not g.user and "uid" in session:
        session.clear()
        session["csrf"]=secrets.token_urlsafe(32)


def opaque_key(value):
    return hmac.new(app.secret_key.encode(), value.encode(), "sha256").hexdigest()


def throttle(category, identity, maximum, seconds=3600):
    """Reserve a slot in the caller's transaction. Invalid writes roll back."""
    key = opaque_key(f"{category}:{identity}")
    now = int(time.time())
    usage = one("select * from login_attempts where key=?", key)
    if not usage or now - usage["started"] >= seconds:
        run("""insert into login_attempts values(?,?,1)
               on conflict(key) do update set started=excluded.started,attempts=1""",key,now)
    elif usage["attempts"] >= maximum:
        abort(429, "This activity is temporarily limited. Please try again later.")
    else:
        run("update login_attempts set attempts=attempts+1 where key=?",key)


def invalidate(uid):
    run("""insert into session_epochs(account,epoch) values(?,1)
           on conflict(account) do update set epoch=session_epochs.epoch+1""",uid)


@app.teardown_request
def close(error):
    if hasattr(g, "db"):
        g.db.close()


@app.after_request
def headers(r):
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "same-origin"
    r.headers["Content-Security-Policy"] = "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    r.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(self)"
    # On Vercel Flask can serve /static directly and override the edge headers.
    if request.endpoint == "static" and r.status_code in (200, 304) and not DEMO:
        r.headers["Cache-Control"] = "public, max-age=86400"
    else:
        r.headers["Cache-Control"] = "private, no-store"
    return r


@app.template_filter()
def display_date(value):
    from datetime import date
    try:
        day = date.fromisoformat(str(value)[:10])
    except ValueError:
        return value
    return f"{day.day} {day:%b %Y}"


def move_date():
    value = request.args.get("move_in", "") if request.endpoint in ("detail", "stay.rooms") else ""
    return value if value >= today() and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",value) else ""


@app.context_processor
def shared():
    return dict(
        copyright_year=today()[:4],
        me=g.get("user"),
        practice_account=shared_account(g.get("user")),
        demo=DEMO,
        portfolio=g.get("portfolio"),
        first_look=portfolio.first_look() if g.get("portfolio") else False,
        activity=portfolio.state() if g.get("portfolio") else None,
        has_activity=g.get("portfolio") and portfolio.has_activity(),
        visit_slots=portfolio.SLOTS,
        first_visit=portfolio.first_visit() if g.get("portfolio") else None,
        localities=tuple(portfolio.AREAS) if g.get("portfolio") else LOCALITIES,
        facilities=FACILITIES,
        preferences={"sharing":("Single","Double","Triple","Four or more"),"gender":("Women","Men","All genders")},
        food_keys=FOOD,
        safety_keys=SAFETY,
        comparison=session.get("compare", []),
        saved_ids=portfolio.state()["saved"] if g.get("portfolio") else {r["pg"] for r in rows("select f.pg from favourites f join pgs p on p.id=f.pg where f.student=? and (p.demo=0 or ?=1)",g.user["id"],int(DEMO))} if g.get("user") and g.user["role"]=="student" else set(),
        move_date=move_date(),
        trial_active=DEMO and bool(session.get("trial_key")),
    )


# The production predicate is reused by discovery, autocomplete and direct URLs.
PUBLIC = ("p.status='approved' and (u.active=1 or (p.demo=1 and u.demo=1 and u.role='owner'))"
          if DEMO else "p.status='approved' and p.demo=0 and u.demo=0 and u.active=1 and u.role='owner'")


def public_pg(pid):
    if g.portfolio:
        return portfolio.home(pid)
    p = one("select p.* from pgs p join users u on u.id=p.owner where p.id=? and "+PUBLIC,pid)
    if not p:
        abort(404)
    return p


def visible(**filters):
    if g.portfolio:
        return listing_offers([dict(p) for p in portfolio.catalogue().values()], **filters)
    listings=rows("select p.* from pgs p join users u on u.id=p.owner where "+PUBLIC)
    return listing_offers(details_for(g.db,listings),**filters)


def genuine_pg(pid):
    p = public_pg(pid)
    if p["demo"] or shared_account(g.user):
        abort(403, "This listing does not accept resident submissions.")
    return p


def coordinate(s, limit):
    if not s:
        return None
    try:
        n = float(s)
    except ValueError:
        abort(400, "Invalid coordinates.")
    if not math.isfinite(n) or abs(n) > limit:
        abort(400, "Invalid coordinates.")
    return n


@app.route("/")
def home():
    ps = visible(keep_unavailable=True)
    rec = sorted(ps, key=lambda p: (p["bookable"],p["display_score"] if p["display_score"] is not None else -1), reverse=True)
    limit = portfolio.budget_limit(session.get("browse",{}).get("budget"))
    groups = portfolio.sections(rec,limit=limit,recent=True) if g.portfolio else {}
    return view(
        "home",
        items=rec,
        sections=groups, budget_limit=int(limit),
        previews=portfolio.previews(groups),
        suggestions=suggestions(),
        featured=[p for p in rec if p["featured"]],
        available_count=len(rec),
    )


def suggestions():
    places={*LOCALITIES, "Bangalore", "Bengaluru"}
    if g.portfolio:
        return sorted(places | set(portfolio.AREAS) | {p["name"] for p in portfolio.catalogue().values()})
    for p in rows("select p.name,p.city,p.locality from pgs p join users u on u.id=p.owner where "+PUBLIC):
        places.update((p["city"],p["locality"],p["name"]))
    return sorted(places)

def locations():
    return {**COORDS, **portfolio.AREAS} if g.get("portfolio") else COORDS


def search_text(text):
    return re.sub(r"[^\w]+", " ", text.casefold().replace("bengaluru", "bangalore"))


@app.route("/explore")
def explore():
    a = request.args.copy()
    a.pop("move_in", None)
    q = search_text(a.get("q", ""))
    area = a.get("area", "")
    origin = (coordinate(a.get("lat"), 90), coordinate(a.get("lon"), 180))
    if None in origin:
        origin = locations().get(a.get("origin"))

    def threshold(k):
        if not a.get(k):
            return None
        n = coordinate(a[k], 10000000)
        if n < 0:
            abort(400, "Enter a positive filter value.")
        return n

    rent, score, dist = map(threshold, ["rent", "score", "distance"])
    collection = a.get("collection","") if g.portfolio else ""
    if collection=="budget":
        ceiling = portfolio.budget_limit(rent)
        if rent is not None and rent>ceiling:
            flash("Budget PGs cost up to ₹10,000 a month. Remove Budget to search above that limit.")
        rent = int(ceiling)
    if g.portfolio:
        # Canonicalize legacy links and expose the full effective limit in shared URLs.
        if a.get("available") or (collection=="budget" and a.get("rent")!=str(rent)):
            params = a.to_dict(flat=False)
            if params.pop("available",None):
                params["bookable"]=["1"]
            if collection=="budget":
                params["rent"]=[str(rent)]
            return redirect(url_for("explore",**params))
    if (dist is not None or a.get("sort")=="distance") and not origin:
        flash("Choose a distance origin or use your current location.")
    result = []
    limits = dict(sharing=a.get("sharing",""), facilities=sorted(set(a.getlist("facility")) & set(FACILITIES)), budget=rent)
    if limits["sharing"] not in ("","Single","Double","Triple","Four or more"):
        abort(400,"Choose a listed sharing type.")
    session["search_limits"]=limits
    preferences = dict(q=q[:96], gender=a.get("gender","")[:15], **limits)
    if g.portfolio and collection in ("", "budget"):
        session["browse"] = preferences
    for p in visible(**limits, order=a.get("sort")):
        if a.get("bookable") and not p["bookable"]:
            continue
        p["distance"] = km(*origin, p) if origin else None
        if not all(
            t in search_text(" ".join(p[k] for k in ("name", "city", "locality"))).replace("bangalore", "bangalore bengaluru")
            for t in q.split()
        ):
            continue
        if area and p["locality"].casefold() != area.casefold():
            continue
        if rent is not None and p["rent"] > rent:
            continue
        if score is not None and (p["display_score"] is None or p["display_score"] < score):
            continue
        if (
            dist is not None
            and origin
            and (p["distance"] is None or p["distance"] > dist)
        ):
            continue
        if not set(a.getlist("facility")).issubset(p["amenities"]):
            continue
        if a.get("featured") and not p["featured"]:
            continue
        if any(a.get(k) and p[k] != a[k] for k in ("sharing","gender")): continue
        if a.get("available") and not p["rooms"]: continue
        result.append(p)
    sorts = {
        "initial": lambda p: (not (p["bookable"] or p.get("simulated")), p["initial"]),
        "price": lambda p: p["rent"],
        "price_desc": lambda p: -p["rent"],
        "distance": lambda p: p["distance"] if p["distance"] is not None else math.inf,
    }
    title = ""
    if collection:
        groups = portfolio.sections(result, limit=rent, recent=collection=="recent", preferences=preferences)
        if collection not in groups:
            abort(400, "Choose a listed collection.")
        title, result = groups[collection]
    if not collection or a.get("sort"):
        result.sort(key=sorts.get(a.get("sort"), lambda p: -(p["display_score"] if p["display_score"] is not None else -1)))
    active=[]
    def filter_link(label,*keys,value=None):
        args=a.to_dict(flat=False)
        args.pop("filters",None)
        for key in keys:
            if value is None:
                args.pop(key,None)
            elif key in args:
                args[key]=[v for v in args[key] if v!=value]
        active.append((label,url_for("explore",**args)))
    if title:
        if collection=="budget":
            filter_link(f"Budget · up to ₹{rupees(rent)}", "collection", "rent")
        else:
            filter_link(title,"collection")
    if a.get("q") or area: filter_link(a.get("q") or area,"q","area")
    if rent is not None and collection!="budget": filter_link(f"Rent up to ₹{rupees(round(rent))}","rent")
    if score is not None: filter_link(f"Trust Score ≥ {score:g}","score")
    if dist is not None: filter_link(f"Within {dist:g} km straight-line","distance")
    if origin:
        clear_origin = ["origin","lat","lon","distance"]
        if a.get("sort")=="distance":
            clear_origin.append("sort")
        filter_link("Current location" if a.get("lat") else "From "+a["origin"],*clear_origin)
    for key,label in [("gender",a.get("gender")),("sharing",a.get("sharing")),
                      ("available","Available rooms"),("bookable","Beds available" if g.portfolio else "Bookable beds"),("featured","Featured")]:
        if a.get(key): filter_link(label,key)
    for f in a.getlist("facility"): filter_link(f,"facility",value=f)
    return view(
        "explore",
        items=result,
        has_listings=g.portfolio or bool(result) or bool(one("select 1 from pgs p join users u on u.id=p.owner where "+PUBLIC+" limit 1")),
        suggestions=suggestions(),
        active=active, a=a,
    )



@app.route("/pg/<int:pid>")
def detail(pid):
    # The return link must work before the deferred browser script has run.
    # Never redirect to a supplied host or path. Only restore an Explore query.
    base, _, query = (request.referrer or "").partition("?")
    if base in ("http://" + request.host + "/explore", "https://" + request.host + "/explore"):
        g.results_link = url_for("explore") + ("?" + query if query else "") + f"#home-{pid}"
    elif g.portfolio and base in ("http://" + request.host + "/", "https://" + request.host + "/"):
        source = request.args.get("from_group")
        if source in ("recommended","budget","top","featured","recent"):
            g.results_link = url_for("home", _anchor=f"{source}-{pid}")
            g.from_home = True
    if g.portfolio:
        recent = None
        if request.args.get("from_group") == "recent":
            recent = next((v for v in portfolio.recent_visits() if v["pg"] == pid), None)
        p = portfolio.restore(portfolio.home(pid), request.args.get("unit",type=int),
                              request.args.get("move_in",""), context=recent,
                              any_date="unit" in request.args and not request.args.get("move_in"))
        units = p["units"]
        portfolio.record_visit(p)
        return view("detail", p=p, units=units, move_date=p["travel_date"], stays=[], verification=None, mine=None, ai_summary=None)
    owned = one("select * from pgs where id=? and owner=? and status='workspace' and demo=1",pid,g.user["id"]) if shared_account(g.user) and g.user["role"]=="owner" else None
    p = details(g.db, owned or public_pg(pid))
    p["preferred_room"]=request.args.get("unit",type=int) or session.get("compare_rooms",{}).get(str(pid))
    units=housing.units_for(p)
    offer(p,units,move_in=move_date())
    profile=one("select rules from listing_profiles where pg=?",pid)
    p["rules"]=profile["rules"] if profile else ""
    p["publish"]=one("select pg from contact_settings where pg=? and publish=1 and verified_by is not null",pid)
    if not p["demo"] and not shared_account(g.user) and (not g.user or g.user["id"]!=p["owner"]):
        track_event(pid,"view")
    verification = (
        one("select * from verifications where pg=? and student=?", pid, g.user["id"])
        if g.user
        else None
    )
    mine = (
        one("select status from reviews where pg=? and student=? and status<>'illustrative'", pid, g.user["id"])
        if g.user
        else None
    )
    practice_stay = (
        one(
            """select s.*,s.id stay_id,f.id feedback_id,f.body,f.overall,
                      f.cleanliness,f.management,f.taste,f.hygiene,f.variety,
                      f.meal_quality,f.security,f.cctv,f.neighborhood,f.curfew,
                      f.amount,f.refund,f.dispute,f.experience,f.residency_status
               from practice_stays s
               left join preview_feedback f on f.practice_stay=s.id and f.pg=s.pg
               where s.pg=? and s.student=?""",
            pid,
            g.user["id"],
        )
        if g.user and shared_account(g.user) and p["demo"]
        else None
    )
    return view(
        "detail", p=p, units=units, stays=checked_stays(pid) if verification and verification["status"]=="approved" else [],
        saved=bool(g.user and one("select 1 from favourites where student=? and pg=?",g.user["id"],pid)), verification=verification, mine=mine, practice_stay=practice_stay, ai_summary=summary(p)
    )


def track_event(pid,event):
    run("""insert into pg_activity(pg,event,quantity,practice) values(?,?,1,0)
           on conflict(pg,event,practice) do update set quantity=pg_activity.quantity+1""",pid,event)
    g.db.commit()

@app.post("/pg/<int:pid>/contact")
def contact_event(pid):
    p=genuine_pg(pid)
    if not g.user or g.user["id"]!=p["owner"]: track_event(pid,"enquiry")
    return "",204

@app.get("/selections")
def selections():
    return dict(activity=bool(g.portfolio and portfolio.has_activity()),compare=session.get("compare",[]),user=str(g.user["id"]) if g.user else "",
                saved=portfolio.state()["saved"] if g.portfolio else [row["pg"] for row in rows("select f.pg from favourites f join pgs p on p.id=f.pg where f.student=? and (p.demo=0 or ?=1)",g.user["id"],int(DEMO))] if g.user else [])


@app.post("/pg/<int:pid>/save")
def favourite(pid):
    if g.portfolio:
        return portfolio.favourite(pid)
    return student_favourite(pid)


@role("student")
def student_favourite(pid):
    home=public_pg(pid)
    if shared_account(g.user) and not home["demo"]: abort(403)
    uid=g.user["id"]
    if request.headers.get("X-Nestly-Action")=="save":
        removed=bool(request.form.get("remove"))
        if removed:
            run("delete from favourites where student=? and pg=?",uid,pid)
        else:
            run("insert into favourites(student,pg) values(?,?) on conflict(student,pg) do nothing",uid,pid)
        g.db.commit()
        return dict(saved=not removed)
    if request.form.get("remove"):
        run("delete from favourites where student=? and pg=?",uid,pid)
        return done("detail","Home removed from your saved list.",pid=pid)
    run("insert into favourites(student,pg) values(?,?) on conflict(student,pg) do nothing",uid,pid)
    return done("detail","Home saved to your dashboard.",pid=pid)

@app.route("/trust")
def trust():
    return view("trust")


def recommendation(items, priority, preferred):
    if len(items) < 2:
        return [], "Select at least two homes to compare."
    only_examples=all(p["demo"] for p in items)
    if not only_examples:
        items=[p for p in items if not p["demo"] and not p.get("outside_filters")]
    items=[p for p in items if (not p.get("managed") or p["bookable"]) and not p.get("trial") and p.get("rooms",1)>0]
    if not items:
        return [], "No selected home has available accommodation."
    if priority == "budget":
        # A confirmed inventory price takes precedence over a historical listing estimate.
        open_homes = [p for p in items if p.get("bookable")]
        items = open_homes or [p for p in items if not p.get("managed")]
        if not items:
            return [], "No selected home has an open bed."
        ranked = [(p["rent"] + p["deposit"] + p.get("fees",0), p["rent"], p) for p in items]
        reason = "Lowest upfront cost including the first month’s rent, deposit and disclosed charges. Lower monthly rent breaks an upfront-cost tie."
        reason += (" Based on simulated prices." if only_examples and not items[0].get("portfolio") else " Only homes with open beds are included." if open_homes
                   else " These are estimates before any unlisted charges.")
    elif priority == "trust":
        presentation = all(p["demo"] for p in items)
        key = "presentation_score" if presentation else "score"
        ranked = [(-p[key], 0, p) for p in items if p[key] is not None]
        if not ranked:
            return [], "A trust-based recommendation is unavailable until a selected home has sufficient verified evidence." if not presentation else "More illustrative feedback is needed to calculate a Trust Score."
        reason = ("Highest Trust Score among the selected catalogue homes."
                  if presentation else "Highest available Trust Score among the selected homes with verified resident evidence.")
    else:
        if not preferred:
            return [], "Choose your preferred locality to find the closest match."
        ranked = [(0, 0, p) for p in items if p["locality"].casefold() == preferred.casefold()]
        reason = f"Located in your preferred locality, {preferred}."
        if not ranked:
            origin = locations().get(preferred)
            ranked = [(1, round(km(*origin, p), 1), p) for p in items if origin and p["lat"] is not None and p["lon"] is not None]
            if not ranked:
                return [], "No selected home matches this locality and distance information is unavailable."
            reason = f"Nearest measured distance to {preferred}, about {min(r[1] for r in ranked)} km in a straight line."
    best = min(row[:2] for row in ranked)
    winners = [p for first, second, p in ranked if (first, second) == best]
    return winners, reason


@app.route("/compare", methods=["GET", "POST"])
def compare():
    ids = session.get("compare", [])
    if request.method == "POST":
        action = request.form.get("action", "add")
        if action=="reset-room":
            pid=number("pg",1,2**31-1)
            for key in ("compare_rooms","room_filters"):
                session[key]={k:v for k,v in session.get(key,{}).items() if k!=str(pid)}
            if g.portfolio:
                for key in ("offer_choices","compared_offers"):
                    session[key]={k:v for k,v in session.get(key,{}).items() if k!=str(pid)}
        elif action == "preference":
            priority = request.form.get("priority")
            if priority not in ("location", "budget", "trust"): abort(400)
            session["priority"] = priority
            session["preferred"] = request.form.get("preferred", "")[:120]
        elif action=="offer":
            pid=number("pg",1,2**31-1)
            unit=number("unit",1,2**31-1)
            if pid not in ids:
                abort(409,"Choose a property in this comparison.")
            selections=session.get("room_filters",{})
            details_pg=dict(public_pg(pid))
            details_pg["amenities"]=details_pg["facilities"].split(",")
            date_for_room = session.get("compared_offers",{}).get(str(pid),portfolio.choice(pid)).get("date","") if g.portfolio else ""
            offer(details_pg,portfolio.units(details_pg) if g.portfolio else room_data(pid).get(pid,[]),
                  move_in=date_for_room,**selections.get(str(pid),{}))
            if not any(u["id"]==unit and u.get("matching_beds") for u in details_pg["units"]):
                abort(409,"Choose a room within your search preferences.")
            if g.portfolio:
                portfolio.remember(pid, unit, date_for_room, target="compared_offers")
            session["compare_rooms"]={**session.get("compare_rooms",{}),str(pid):unit}
        elif action in ("add", "remove", "replace"):
            pid = number("pg", 1, 2**31)
            if action == "remove":
                ids = [i for i in ids if i != pid]
            elif action == "replace":
                replacement = number("replacement", 1, 2**31)
                public_pg(replacement)
                if pid in ids and replacement not in ids:
                    ids = [replacement if i == pid else i for i in ids]
            elif pid not in ids:
                public_pg(pid)
                if len(ids) < 3: ids = ids + [pid]
                elif request.headers.get("X-Nestly-Action")=="compare":
                    return dict(error="Compare up to three homes. Remove one to add another."),409
                else: flash("Compare up to three homes. Remove one to add another.")
            session["compare"] = ids
            choices=session.get("compare_rooms",{})
            constraints=session.get("room_filters",{})
            if action=="add" and str(pid) not in choices:
                if request.form.get("filtered") and session.get("search_limits"):
                    constraints[str(pid)]=session["search_limits"]
                if request.form.get("unit") and not request.form.get("automatic"):
                    choices[str(pid)]=number("unit",1,2**31-1)
            if g.portfolio and action=="add" and pid in ids and request.form.get("unit"):
                chosen = request.form.get("unit",type=int)
                portfolio.remember(pid,chosen,request.form.get("move_in",""),request.form.get("quote"),target="compared_offers")
                choices[str(pid)] = chosen
            if g.portfolio:
                session["compared_offers"]={k:v for k,v in session.get("compared_offers",{}).items() if int(k) in ids}
            session["room_filters"]={k:v for k,v in constraints.items() if int(k) in ids}
            session["compare_rooms"]={k:v for k,v in choices.items() if int(k) in ids}
        else: abort(400)
        if not request.headers.get("X-Nestly-Fragment") and not request.headers.get("X-Nestly-Action"): return redirect(url_for("compare"))
    if request.method=="POST" and request.headers.get("X-Nestly-Action")=="compare":
        return dict(ids=ids)
    price_order = "initial" if session.get("priority","budget")=="budget" else "price"
    if g.portfolio:
        homes = {pid:portfolio.restore(dict(row), session.get("compare_rooms",{}).get(str(pid)),
                    context=session.get("compared_offers",{}).get(str(pid)),
                    order=price_order, **session.get("room_filters",{}).get(str(pid), {}))
                 for pid,row in portfolio.catalogue().items()}
    else:
        homes = {p["id"]:p for p in visible(preferred=session.get("compare_rooms",{}),
                    keep_unavailable=True,constraints=session.get("room_filters",{}),order=price_order)}
    items = [homes[pid] for pid in ids if pid in homes]
    for home in items:
        home["offers"]=home.get("units",[])
    preferred = session.get("preferred", "")
    priority = session.get("priority", "budget")
    winners, reason = recommendation(items, priority, preferred)
    for p in items:
        p["distance"]=km(*locations()[preferred],p) if preferred in locations() else None
    leaders={key:[p["id"] for p in recommendation(items,key,preferred)[0]]
             for key in ("budget","location","trust")}
    return view("compare", items=items, unavailable=[pid for pid in ids if pid not in homes],
                options=[p for p in homes.values() if p["id"] not in ids], preferred=preferred,
                areas=sorted(set(LOCALITIES) | {p["locality"] for p in homes.values()}),
                priority=priority, leaders=leaders, winners=winners, reason=reason)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        def invalid(message, status=400):
            return view("auth", signup=True, error=message), status
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        account = request.form.get("role")
        password = request.form.get("password", "")
        if not 1 <= len(name) <= 80: return invalid("Enter a name of up to 80 characters.")
        if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or email.endswith(DOMAIN):
            return invalid("Enter a valid personal email address.")
        if not 5 <= len(password) <= 256: return invalid("Use a password between 5 and 256 characters.")
        if account not in ("owner","student"): return invalid("Choose a student or PG owner account.")
        if one("select id from users where email=?", email):
            return invalid("This email already has an account.", 409)
        throttle("register",request.remote_addr,20)
        uid = insert_id(
            "insert into users(name,email,password,role) values(?,?,?,?)",
            name,
            email,
            generate_password_hash(password),
            account,
        )
        start_session(uid)
        if request.args.get("resume"): return resume_student(uid,account)
        return done("dashboard", "Account created.")
    return view("auth", signup=True)


def resume_student(uid,account):
    target=request.args.get("resume")
    if account!="student": return done("dashboard","Signed in. Student actions require a student account.")
    if g.portfolio and target=="portfolio" and session.get("portfolio_draft"):
        return done("portfolio.checkout","Review your selected bed and move-in date.")
    if g.portfolio and target=="rooms":
        pid=request.args.get("pg", type=int)
        portfolio.home(pid)
        return done("stay.rooms","Signed in.",pid=pid,unit=request.args.get("unit",type=int),move_in=request.args.get("move_in"))
    if target=="booking" and session.get("draft"):
        return done("stay.checkout","Review your selected bed and move-in date.")
    pid=request.args.get("pg",type=int)
    if pid and target in ("detail","save","visit","question","review"):
        if g.portfolio and target=="save":
            return portfolio.favourite(pid)
        if target=="save" and not (shared_account(one("select * from users where id=?",uid)) and not public_pg(pid)["demo"]):
            public_pg(pid)
            run("insert into favourites(student,pg) values(?,?) on conflict(student,pg) do nothing",uid,pid)
            return done("detail","Saved to your dashboard.",pid=pid)
        if target in ("visit","question"):
            return done("stay.rooms","Signed in.",pid=pid,intent=target,_anchor="enquiry")
        return done("detail","Signed in.",pid=pid,_anchor="residency-request" if target=="review" else "overview")
    return done("dashboard","Signed in.")


def start_session(uid):
    if session.get("uid") not in (None, uid):
        session.clear()
    comparison={key:session[key] for key in ("compare","preferred","priority","compare_rooms","room_filters","search_limits","draft","trial_key","trial_role","space","recent","portfolio_draft","openings","first_look","offer_choices","saved_offers","compared_offers","browse") if key in session}
    session.clear()
    session.update(comparison)
    session["uid"]=uid
    version=one("select epoch from session_epochs where account=?",uid)
    session["epoch"]=version["epoch"] if version else 0


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identity = request.form.get("email","").strip().lower()
        password = request.form.get("password","")
        if not identity or not password:
            return view("auth", signup=False, error="Enter your email or username and password." if DEMO else "Enter your email and password."), 400
        if len(identity)>254 or len(password)>256 or ((not DEMO or "@" in identity) and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",identity)):
            return view("auth", signup=False, error="Enter a valid email address or username." if DEMO else "Enter a valid email address."), 400
        email = identity + DOMAIN if DEMO and identity in ALIASES else identity
        key = opaque_key((request.remote_addr or "") + "|" + email)
        now = int(time.time())
        attempt = one("select * from login_attempts where key=?", key)
        if attempt and now - attempt["started"] < 600 and attempt["attempts"] >= 10:
            return view("auth", signup=False, error="Too many attempts. Try again in ten minutes."), 429
        u = one("select * from users where email=? and active=1 and (demo=0 or ?=1)", email,int(DEMO))
        if not u or not check_password_hash(u["password"], password):
            throttle("failed-login",request.remote_addr,60,600)
            if not attempt or now - attempt["started"] >= 600:
                run("insert into login_attempts values(?,?,1) on conflict(key) do update set started=excluded.started,attempts=1", key, now)
            else:
                run("update login_attempts set attempts=attempts+1 where key=?", key)
            g.db.commit()
            return view("auth", signup=False, error="Incorrect email/username or password. Please try again." if DEMO else "Incorrect email or password. Please try again.")
        run("delete from login_attempts where key=?", key)
        start_session(u["id"])
        if request.args.get("resume"): return resume_student(u["id"],u["role"])
        pid=request.args.get("rooms",type=int)
        if pid and one("select id from pgs where id=? and demo=0 and status='approved'",pid):
            return done("stay.rooms","Welcome back.",pid=pid)
        return redirect(url_for("dashboard"))
    return view("auth", signup=False)


@app.post("/logout")
def logout():
    seen = session.get("first_look")
    session.clear()
    if seen:
        session["first_look"] = True
    return redirect(url_for("home"))


@app.post("/profile/recovery")
@role("student","owner")
def issue_code():
    if g.user["demo"]:
        abort(403)
    uid=g.user["id"]
    throttle("recovery-issue",uid,6,900)
    current=request.form.get("password","")
    stored=one("select password from users where id=?",uid)
    if len(current)>256 or not check_password_hash(stored["password"],current):
        g.db.commit()
        return view("recovery",issue=True,error="Check your current password and try again."),400
    code=secrets.token_hex(16)
    run("""insert into recovery_codes(account,digest,created) values(?,?,?)
           on conflict(account) do update set digest=excluded.digest,created=excluded.created""",
        uid,opaque_key("recovery:"+code),int(time.time()))
    housing.notify(uid,"New recovery code issued. Previous codes no longer work.","/profile")
    g.db.commit()
    return view("recovery",code=code)


@app.route("/recover",methods=["GET","POST"])
def recover():
    if request.method=="GET":
        return view("recovery")
    email=request.form.get("email","").strip().lower()
    code=request.form.get("code","").strip().lower()
    password=request.form.get("password","")
    throttle("recovery-ip",request.remote_addr,25,900)
    throttle("recovery-account",email[:254],8,900)
    row=one("""select u.id from users u join recovery_codes r on u.id=r.account
               where u.active=1 and u.demo=0 and u.role in ('student','owner') and u.email=? and r.digest=?""",
            email[:254],opaque_key("recovery:"+code[:64]))
    if not row or len(email)>254 or len(code)!=32 or not 5<=len(password)<=256:
        g.db.commit()
        return view("recovery",error="Check your email, single-use code and new password (5–256 characters)."),400
    run("delete from recovery_codes where account=?",row["id"])
    run("update users set password=? where id=?",generate_password_hash(password),row["id"])
    invalidate(row["id"])
    housing.notify(row["id"],"Password reset. Create a fresh recovery code in Settings.","/profile")
    session.clear()
    return done("login","Password updated. Log in with your new password.")


@app.route("/profile", methods=["GET","POST"])
@role()
def profile():
    if request.method=="GET": return view("profile")
    if request.form.get("action") == "password":
        if g.user["demo"] or g.user["role"] == "admin": abort(403)
        current = request.form.get("current_password","")
        password = request.form.get("new_password","")
        throttle("password-change",g.user["id"],8,900)
        stored = one("select password from users where id=?",g.user["id"])
        if len(current)>256 or not check_password_hash(stored["password"], current):
            g.db.commit()
            return view("profile",password_error="Your current password is incorrect."),400
        if not 5 <= len(password) <= 256:
            return view("profile",password_error="Use a password between 5 and 256 characters."),400
        run("update users set password=? where id=?",generate_password_hash(password),g.user["id"])
        run("delete from recovery_codes where account=?",g.user["id"])
        invalidate(g.user["id"])
        start_session(g.user["id"])
        housing.notify(g.user["id"],"Your password changed. Other sessions were signed out.","/profile")
        return done("profile","Password updated.")
    run("update users set name=? where id=?", field("name", 80), g.user["id"])
    housing.notify(g.user["id"],"Display name updated.","/profile")
    return done("profile", "Profile updated.")


@app.route("/dashboard")
@role()
def dashboard():
    journey=housing.dashboard_data()
    uid = g.user["id"]
    if g.user["role"] == "admin":
        return view(
            "admin",
            **journey,
            pgs=listing_offers([dict(p,amenities=p["facilities"].split(",")) for p in rows(
                """select p.*,u.name manager,u.email owner_email,c.verified_by,c.publish,l.authority,l.proof,l.rules,l.feedback from pgs p
                   join users u on u.id=p.owner left join contact_settings c on c.pg=p.id left join listing_profiles l on l.pg=p.id
                   where p.demo=0 order by case when p.status='pending' then 0 else 1 end,p.id desc""")]),
            verifies=rows(
               "select v.*,p.name pgname,u.name username from verifications v join pgs p on p.id=v.pg join users u on u.id=v.student where v.status<>'illustrative' and p.demo=0 order by case when v.status='pending' then 0 else 1 end,v.id desc"
            ),
            reviews=rows(
               "select r.*,d.amount,d.refund,d.experience,d.dispute,p.name pgname,u.name username,f.*,s.* from reviews r join deposits d on d.review=r.id join food_ratings f on f.review=r.id join safety_ratings s on s.review=r.id join pgs p on p.id=r.pg join users u on u.id=r.student where r.status<>'illustrative' and p.demo=0 order by case when r.status='pending' then 0 else 1 end,r.id desc"
            ),
            reports=rows(
               "select r.*,p.name pgname,ph.path from reports r join pgs p on p.id=r.pg left join photos ph on ph.id=r.photo where p.demo=0 order by case when r.status='pending' then 0 else 1 end,r.id desc"
            ),
            users=rows("select id,name,email,role,active from users where demo=0"),
        )
    if g.user["role"] == "owner":
        practice=int(shared_account(g.user))
        items=details_for(g.db,rows("select p.*,l.feedback owner_feedback,l.authority,c.verified_by from pgs p left join listing_profiles l on l.pg=p.id left join contact_settings c on c.pg=p.id where p.owner=? and p.demo=? order by p.id desc",uid,practice))
        for p in listing_offers(items):
            p["messages"]=one("select count(*) n from enquiries where pg=?",p["id"])["n"]
            counts={r["event"]:r["quantity"] for r in rows("select event,quantity from pg_activity where pg=? and practice=?",p["id"],practice)}
            p["views"]=counts.get("view",0)
            p["enquiries"]=counts.get("enquiry",0)
            p["saves"]=counts.get("save",0) if practice else one("select count(*) as n from favourites f join users u on u.id=f.student where f.pg=? and u.demo=0",p["id"])["n"]
        return view("owner",items=items,**journey)
    available=visible(keep_unavailable=True)
    saved=portfolio.state()["saved"] if g.portfolio else {row["pg"] for row in rows("select f.pg from favourites f join pgs p on p.id=f.pg where f.student=? and (p.demo=0 or ?=1)",uid,int(DEMO))}
    return view(
        "student",**journey,
        items=sorted(
            (p for p in available if p["display_score"] is not None),
            key=lambda p: p["display_score"],
            reverse=True,
        )[:3],
        saved=sorted((portfolio.saved_home(p["id"]) if g.portfolio else p for p in available if p["id"] in saved),key=lambda p:p["name"]),
        practice_stays=rows(
            """select s.*,p.name,p.locality,p.city,f.id feedback_id,f.body,f.overall,
                      f.created feedback_created
               from practice_stays s join pgs p on p.id=s.pg
               left join preview_feedback f on f.practice_stay=s.id and f.pg=s.pg
               where s.student=? order by s.start_date desc""",
            uid,
        ) if shared_account(g.user) else [],
        own_reviews=rows("select r.body,r.status,r.overall,r.created,p.name from reviews r join pgs p on p.id=r.pg where r.student=? and p.demo=0 and r.status<>'illustrative' order by r.id desc",uid),
        residency_requests=rows(
            "select p.name,p.id,v.status,v.submitted_at,r.status reviewstatus from verifications v join pgs p on p.id=v.pg left join reviews r on r.pg=v.pg and r.student=v.student where v.student=? and p.demo=0 and v.status<>'illustrative'",
            uid,
        ),
    )


def stored_image(folder,name):
    item=one("select content from uploads where name=? and category=?",name,folder)
    if item: return send_file(io.BytesIO(bytes(item["content"])),mimetype="image/jpeg",download_name=name)
    if REMOTE: abort(404)
    return send_from_directory(DATA/folder,name)

@app.route("/media/<name>")
def media(name):
    if not DEMO and not one("""select ph.id from photos ph join pgs p on p.id=ph.pg
            join users u on u.id=ph.uploader where ph.path=? and p.demo=0 and u.demo=0""","/media/"+name):
        abort(404)
    public_photo = one(
        """select ph.id from photos ph join pgs p on p.id=ph.pg
        join users u on u.id=p.owner join users author on author.id=ph.uploader
        where ph.path=? and ph.status='published' and p.status='approved'
        and (ph.source='owner' or (p.demo=0 and author.demo=0))
        and (p.demo=1 or (u.active=1 and author.active=1))
        and (ph.source='owner' or exists(select 1 from verifications v where v.pg=p.id and v.student=ph.uploader and v.status='approved'))""",
        "/media/" + name,
    )
    owner_photo = (
        one(
            """select ph.id from photos ph join pgs p on p.id=ph.pg
               where ph.path=? and ph.source='owner' and p.owner=? and ph.uploader=?""",
            "/media/" + name,
            g.user["id"],
            g.user["id"],
        )
        if g.user and g.user["role"] == "owner"
        else None
    )
    workspace_photo = shared_account(g.user) and one(
        """select ph.id from room_photos rp join photos ph on ph.id=rp.photo
           join pgs p on p.id=ph.pg where ph.path=? and ph.status='published'
           and p.demo=1 and p.status='workspace' and ph.source='owner'""","/media/"+name)
    if not public_photo and not owner_photo and not workspace_photo:
        if not g.user or g.user["role"] != "admin":
            abort(404)
    return stored_image("media", name)


@app.get("/admin/ownership/<int:pid>")
@role("admin")
def ownership_document(pid):
    row=one("""select l.proof from listing_profiles l join pgs p on l.pg=p.id
               where l.pg=? and p.demo=0""",pid)
    if not row or not row["proof"]:
        abort(404)
    return stored_image("ownership",row["proof"])


@app.route("/evidence/<int:vid>")
@role("admin")
def evidence(vid):
    v = one(
        "select v.evidence from verifications v join pgs p on p.id=v.pg where v.id=? and p.demo=0",
        vid,
    )
    if not v or not v["evidence"]:
        abort(404)
    return stored_image("evidence", v["evidence"])


@app.route("/owner/new", methods=["GET", "POST"])
@app.route("/owner/<int:pid>/edit", methods=["GET", "POST"])
@role("owner")
def edit(pid=None):
    p = (
        one("select * from pgs where id=? and owner=? and demo=?", pid, g.user["id"],int(shared_account(g.user)))
        if pid
        else None
    )
    if pid and not p:
        abort(404)
    profile=one("select * from listing_profiles where pg=?",pid) if pid else None
    if request.method == "POST":
        data = {
            k: field(k, 1600 if k in ("description", "food", "safety") else 160)
            for k in (
                "name",
                "city",
                "locality",
                "address",
                "description",
                "food",
                "safety",
                "contact",
            )
        }
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", data["contact"]):
            abort(400, "Provide a contact email.")
        for k, low in [("rent", 1), ("deposit", 0), ("rooms", 0)]:
            data[k] = number(k, low, 10000000)
        data["lat"] = coordinate(request.form.get("lat"), 90)
        data["lon"] = coordinate(request.form.get("lon"), 180)
        if (data["lat"] is None) != (data["lon"] is None):
            abort(400, "Provide both coordinates.")
        data["facilities"] = ",".join(
            k for k in FACILITIES if k in request.form.getlist("facility")
        )
        for key,options in shared()["preferences"].items():
            val=request.form.get(key,"Unspecified")
            if val not in (*options,"Unspecified"): abort(400,"Choose a listed preference.")
            data[key]=val
        data["demo"]=int(shared_account(g.user))
        data["status"]="workspace" if data["demo"] else "pending"
        if data["demo"] and one("select id from pgs where demo=1 and name=? and city=? and locality=? and id<>?",
                                data["name"],data["city"],data["locality"],pid or 0):
            abort(409,"Choose a different listing name for this locality.")
        images = [image for image in request.files.getlist("images") if image.filename]
        if not images and request.files.get("image") and request.files["image"].filename:
            images = [request.files["image"]]
        if len(images) > 8:
            abort(400, "Upload no more than eight photographs at a time.")
        if not pid and not images:
            abort(400, "Choose at least one JPEG, PNG or WebP photograph.")
        caption = request.form.get("photo_caption", "").strip()
        if len(caption) > 160:
            abort(400, "Photo captions must be 160 characters or fewer.")
        if pid:
            run(
                "update pgs set " + ",".join(k + "=?" for k in data) + " where id=?",
                *data.values(),
                pid
            )
        else:
            data["owner"] = g.user["id"]
            pid = insert_id(
                "insert into pgs("
                + ",".join(data)
                + ") values("
                + ",".join("?" for k in data)
                + ")",
                *data.values()
            )
        for image in images:
            name = save_image("media", upload=image)
            is_cover = not one(
                "select id from photos where pg=? and source='owner' and is_cover=1",
                pid,
            )
            run(
                """insert into photos(pg,uploader,path,source,created,caption,is_cover)
                   values(?,?,?,'owner',?,?,?)""",
                pid,
                g.user["id"],
                "/media/" + name,
                TODAY(),
                caption or "Owner accommodation photograph",
                int(is_cover),
            )
        if not data["demo"]:
            authority=request.form.get("authority","Owner")
            if authority not in ("Owner","Authorized manager"):
                abort(400,"Select your relationship to the property.")
            rules=request.form.get("rules","").strip()
            if len(rules)>1200:
                abort(400,"Keep house rules under 1,200 characters.")
            upload=request.files.get("proof")
            proof=profile["proof"] if profile else None
            replacing=bool(upload and upload.filename)
            if replacing:
                proof=save_image("ownership",upload=upload)
            if not DEMO and not proof:
                abort(400,"Add a redacted document showing your authority to list this property.")
            run("""insert into listing_profiles(pg,authority,proof,rules) values(?,?,?,?)
                   on conflict(pg) do update set authority=excluded.authority,proof=excluded.proof,
                   rules=excluded.rules,feedback=''""",pid,authority,proof,rules)
            run("""insert into contact_settings(pg,publish) values(?,?)
                   on conflict(pg) do update set publish=excluded.publish""",pid,int(request.form.get("publish")=="yes"))
            if p and (replacing or not profile or profile["authority"]!=authority or
                     any(p[k]!=data[k] for k in ("name","city","locality","address","contact"))):
                run("update contact_settings set verified_by=null where pg=?",pid)
            housing.alert_admins("Listing awaiting review · "+data["name"],"/dashboard#listings")
        return done("dashboard", "Listing saved." if data["demo"] else "Listing submitted for admin verification.")
    owner_photos = (
        rows(
            """select * from photos where pg=? and source='owner' and uploader=? and status='published'
               order by is_cover desc,id""",
            pid,
            g.user["id"],
        )
        if p
        else []
    )
    return view("edit", p=dict(p) if p else {}, owner_photos=owner_photos, ownership=profile,
                managed=one("select id from rooms where pg=?",pid),
                contact=one("select * from contact_settings where pg=?",pid))


@app.post("/owner/<int:pid>/photos")
@role("owner")
def manage_owner_photos(pid):
    p = one(
        "select id from pgs where id=? and owner=? and demo=?",
        pid,
        g.user["id"],
        int(shared_account(g.user)),
    )
    if not p:
        abort(404)
    action = field("action")
    if action == "add":
        images = [image for image in request.files.getlist("images") if image.filename]
        if not images:
            abort(400, "Choose at least one photograph.")
        if len(images) > 8:
            abort(400, "Upload no more than eight photographs at a time.")
        caption = request.form.get("photo_caption", "").strip()
        if len(caption) > 160:
            abort(400, "Photo captions must be 160 characters or fewer.")
        for image in images:
            name = save_image("media", upload=image)
            has_cover = one(
                "select id from photos where pg=? and source='owner' and is_cover=1",
                pid,
            )
            run(
                """insert into photos(pg,uploader,path,source,created,caption,is_cover)
                   values(?,?,?,'owner',?,?,?)""",
                pid,
                g.user["id"],
                "/media/" + name,
                TODAY(),
                caption or "Owner accommodation photograph",
                int(not has_cover),
            )
        return done("edit", "Photographs added to your gallery.", pid=pid)
    photo_id = number("photo", 1, 2**31)
    photo = one(
        """select id,path,is_cover from photos
           where id=? and pg=? and uploader=? and source='owner'""",
        photo_id,
        pid,
        g.user["id"],
    )
    if not photo:
        abort(404)
    if action == "cover" and not one("select id from photos where id=? and status='published'",photo_id):
        abort(409,"A hidden photo cannot be the cover.")
    if action == "cover":
        run("update photos set is_cover=0 where pg=? and source='owner'", pid)
        run("update photos set is_cover=1 where id=?", photo_id)
        return done("edit", "Cover photograph updated.", pid=pid)
    if action != "remove":
        abort(400, "Choose a valid gallery action.")
    owner_photo_count = one(
        "select count(*) as count from photos where pg=? and source='owner' and uploader=? and status='published'",
        pid,
        g.user["id"],
    )["count"]
    if owner_photo_count < 2:
        abort(400, "Keep at least one owner photograph in the listing gallery.")
    if one("select id from reports where photo=?",photo_id):
        abort(409,"A moderation report references this photograph. Contact the administrator.")
    run("delete from photos where id=? and source='owner' and uploader=?", photo_id, g.user["id"])
    if photo["is_cover"]:
        next_photo = one(
            """select id from photos where pg=? and source='owner' and uploader=? and status='published'
               order by id limit 1""",
            pid,
            g.user["id"],
        )
        run("update photos set is_cover=1 where id=?", next_photo["id"])
    if photo["path"].startswith("/media/"):
        name = photo["path"][len("/media/"):]
        if re.fullmatch(r"[a-f0-9]{32}\.jpg", name):
            run("delete from uploads where name=? and category='media'", name)
            if not REMOTE:
                try:
                    (DATA / "media" / name).unlink(missing_ok=True)
                except FileNotFoundError:
                    pass
    return done("edit", "Owner photograph removed.", pid=pid)


def verified(pid):
    genuine_pg(pid)
    if not one(
        "select id from verifications where pg=? and student=? and status='approved'",
        pid,
        g.user["id"],
    ):
        abort(403, "Approved residency at this PG is required.")


@app.post("/pg/<int:pid>/verify")
@role("student")
def verify(pid):
    genuine_pg(pid)
    prior = one(
        "select status from verifications where pg=? and student=?", pid, g.user["id"]
    )
    if prior and prior["status"] not in ("rejected","illustrative"):
        abort(409, "A request already exists.")
    note = field("note", 800)
    path = save_image("evidence")
    run(
        """insert into verifications(pg,student,note,evidence,submitted_at) values(?,?,?,?,?) on conflict(pg,student) do update set note=excluded.note,evidence=excluded.evidence,submitted_at=excluded.submitted_at,status='pending'""",
        pid,
        g.user["id"],
        note,
        path, TODAY(),
    )
    housing.alert_admins("Residency evidence awaiting review","/dashboard#residency")
    return done("detail", "Evidence submitted for private admin review.", pid=pid)


def checked_stays(pid):
    # This lookup supplies deposit terms only. It never authorizes resident feedback.
    return rows("""select k.id,k.unit,k.deposit,k.checked_in,k.checked_out from bookings k
                   join beds b on b.id=k.bed join rooms r on r.id=b.room
                   where k.student=? and r.pg=? and k.checked_in is not null order by k.id desc""",
                g.user["id"],pid)


@app.post("/pg/<int:pid>/review")
@role("student")
def review(pid):
    verified(pid)
    rc = one(
        "select id,status from reviews where pg=? and student=?", pid, g.user["id"]
    )
    if rc and rc["status"] not in ("rejected","illustrative"):
        abort(409, "You already submitted a review.")
    body, experience = field("body", 2000), field("experience", 800)
    residency_status = request.form.get("residency_status", "")
    if residency_status not in ("currently", "previously"):
        abort(400, "Choose whether you currently stay or stayed previously.")
    rating = {
        k: number(k, 1, 5)
        for k in ("overall", "cleanliness", "management", *FOOD, *SAFETY)
    }
    amt = number("amount", 0, 10000000)
    refund = field("refund")
    if refund not in ("Still resident", "Returned", "Delayed", "Denied"):
        abort(400)
    if (residency_status=="currently") != (refund=="Still resident"):
        abort(400,"Select a refund outcome for a previous stay, or Still resident for a current stay.")
    if rc:
        rid = rc["id"]
        run(
            "update reviews set overall=?,cleanliness=?,management=?,body=?,created=?,status='pending',residency_status=? where id=?",
            rating["overall"],
            rating["cleanliness"],
            rating["management"],
            body,
            TODAY(),
            residency_status,
            rid,
        )
    else:
        rid = insert_id(
            "insert into reviews(pg,student,overall,cleanliness,management,body,created,residency_status) values(?,?,?,?,?,?,?,?)",
            pid,
            g.user["id"],
            rating["overall"],
            rating["cleanliness"],
            rating["management"],
            body,
            TODAY(),
            residency_status,
        )
    for table, keys in [("food_ratings", FOOD), ("safety_ratings", SAFETY)]:
        run(
            "insert into " + table + " values(?,?,?,?,?) on conflict(review) do update set "+",".join(k+"=excluded."+k for k in keys),
            rid,
            *[rating[k] for k in keys]
        )
    run(
        "insert into deposits values(?,?,?,?,?) on conflict(review) do update set amount=excluded.amount,refund=excluded.refund,dispute=excluded.dispute,experience=excluded.experience",
        rid,
        amt,
        refund,
        int("dispute" in request.form),
        experience,
    )
    stays = checked_stays(pid)
    if stays or request.form.get("stay"):
        stay = number("stay", 1, 2**31-1)
        record=next((s for s in stays if s["id"]==stay),None)
        if not record:
            abort(400, "Select your own checked-in stay at this home.")
        if not record["checked_out"] and residency_status!="currently":
            abort(400,"This stay is still active. Choose Currently staying or ask the owner to record checkout.")
        if record["checked_out"] and residency_status=="currently":
            abort(400,"You have checked out of that room. Choose a previous stay.")
        run("""insert into review_stays(review,booking) values(?,?)
               on conflict(review) do update set booking=excluded.booking""",rid,stay)
    housing.alert_admins("Resident review awaiting moderation","/dashboard#reviews")
    return done(
        "detail", "Review and deposit report submitted for moderation.", pid=pid
    )


@app.post("/pg/<int:pid>/practice-review")
@role("student")
def practice_review(pid):
    p = public_pg(pid)
    if not p["demo"] or not shared_account(g.user):
        abort(403, "Feedback is available only for an assigned stay.")
    stay = one(
        """select s.id,s.status,f.id feedback_id from practice_stays s
           left join preview_feedback f on f.practice_stay=s.id and f.pg=s.pg
           where s.pg=? and s.student=? and s.practice_verified=1""",
        pid,
        g.user["id"],
    )
    if not stay:
        abort(403, "You need a stay at this home to submit feedback.")
    if stay["status"] != "current":
        abort(403, "Feedback can only be submitted during a current stay.")
    body, experience = field("body", 2000), field("experience", 800)
    residency_status = request.form.get("residency_status", "")
    if residency_status not in ("currently", "previously"):
        abort(400, "Choose whether you currently stay or stayed previously.")
    rating = {
        key: number(key, 1, 5)
        for key in ("overall", "cleanliness", "management", *FOOD, *SAFETY)
    }
    amount = number("amount", 0, 10000000)
    refund = request.form.get("refund", "")
    if refund not in ("Still resident", "Returned", "Delayed", "Denied"):
        abort(400, "Choose a valid deposit refund status.")
    resident_context = (
        "Practice resident · current Bangalore stay"
        if residency_status == "currently"
        else "Practice resident · previous Bangalore stay"
    )
    values = (
        pid,
        stay["id"],
        body,
        *(rating[key] for key in (
            "overall", "cleanliness", "management", *FOOD, *SAFETY
        )),
        amount,
        refund,
        int("dispute" in request.form),
        experience,
        resident_context,
        TODAY(),
        residency_status,
    )
    if stay["feedback_id"]:
        run(
            """update preview_feedback set body=?,overall=?,cleanliness=?,management=?,
               taste=?,hygiene=?,variety=?,meal_quality=?,security=?,cctv=?,neighborhood=?,
               curfew=?,amount=?,refund=?,dispute=?,experience=?,resident_context=?,created=?,
               residency_status=? where id=? and practice_stay=? and source='practice'""",
            body,
            *(rating[key] for key in (
                "overall", "cleanliness", "management", *FOOD, *SAFETY
            )),
            amount,
            refund,
            int("dispute" in request.form),
            experience,
            resident_context,
            TODAY(),
            residency_status,
            stay["feedback_id"],
            stay["id"],
        )
    else:
        run(
            """insert into preview_feedback(
                pg,practice_stay,source,body,overall,cleanliness,management,taste,hygiene,
                variety,meal_quality,security,cctv,neighborhood,curfew,amount,refund,dispute,
                experience,resident_context,created,residency_status
            ) values(?,?,'practice',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            *values,
        )
    image = request.files.get("image")
    if image and image.filename:
        caption = request.form.get("caption", "").strip()
        if len(caption) > 160:
            abort(400, "Photo captions must be 160 characters or fewer.")
        name = save_image("media", upload=image)
        run(
            """insert into practice_photos(stay,path,caption,created)
               values(?,?,?,?)""",
            stay["id"],
            "/practice-media/" + name,
            caption or "Room photograph",
            TODAY(),
        )
    return done(
        "detail",
        "Feedback saved.",
        pid=pid,
    )


@app.post("/pg/<int:pid>/practice-photo")
@role("student")
def practice_photo(pid):
    p = public_pg(pid)
    if not p["demo"] or not shared_account(g.user):
        abort(403)
    stay = one(
        """select id from practice_stays where pg=? and student=?
           and status='current' and practice_verified=1""",
        pid,
        g.user["id"],
    )
    if not stay:
        abort(403, "A current stay is required.")
    caption = field("caption", 160)
    name = save_image("media")
    run(
        """insert into practice_photos(stay,path,caption,created)
           values(?,?,?,?)""",
        stay["id"],
        "/practice-media/" + name,
        caption,
        TODAY(),
    )
    return done("detail", "Photograph added to the gallery.", pid=pid)


@app.post("/pg/<int:pid>/photo")
@role("student")
def photo(pid):
    verified(pid)
    caption = request.form.get("caption", "").strip()
    if len(caption) > 160:
        abort(400, "Photo captions must be 160 characters or fewer.")
    path = save_image("media")
    run(
        "insert into photos(pg,uploader,path,source,created,caption) values(?,?,?,'resident',?,?)",
        pid,
        g.user["id"],
        "/media/" + path,
        TODAY(),
        caption,
    )
    return done("detail", "Resident photo published.", pid=pid)


@app.route("/practice-media/<name>")
def practice_media(name):
    if not re.fullmatch(r"[a-f0-9]{32}\.jpg", name) or not one(
        "select id from practice_photos where path=?",
        "/practice-media/" + name,
    ):
        abort(404)
    return stored_image("media", name)


@app.post("/pg/<int:pid>/report")
@role()
def report(pid):
    genuine_pg(pid)
    photoid = number("photo",1,2**31-1) if request.form.get("photo") else None
    if photoid and not one(
        "select id from photos where id=? and pg=? and status='published'", photoid, pid
    ):
        abort(400)
    run(
        "insert into reports(pg,photo,reporter,reason) values(?,?,?,?)",
        pid,
        photoid,
        g.user["id"],
        field("reason", 600),
    )
    housing.alert_admins("A listing report needs review","/dashboard#reports")
    return done("detail", "Report submitted to the admin team.", pid=pid)


@app.post("/admin/<kind>/<int:oid>")
@role("admin")
def moderate(kind, oid):
    action = field("action")
    rules = {
        "listing": ("pgs", "status", ("approved", "rejected", "inactive")),
        "verification": ("verifications", "status", ("approved", "rejected")),
        "review": ("reviews", "status", ("approved", "rejected")),
        "feature": ("pgs", "featured", ("0", "1")),
        "user": ("users", "active", ("0", "1")),
        "report": (
            "reports",
            "status",
            ("resolved", "dismissed", "hide photo", "deactivate listing"),
        ),
    }
    if kind not in rules:
        abort(404)
    table, col, allowed = rules[kind]
    if action not in allowed:
        abort(400)
    row = one("select * from " + table + " where id=?", oid)
    if not row:
        abort(404)
    if kind == "user" and row["demo"]:
        abort(404)
    if kind in ("listing", "feature") and row["demo"]:
        abort(404)
    if kind in ("verification", "review", "report") and one(
        "select id from pgs where id=? and demo=1", row["pg"]
    ):
        abort(404)
    if kind == "user" and row["role"] == "admin":
        abort(403)
    if (
        kind == "review"
        and action == "approved"
        and not one(
            "select id from verifications where pg=? and student=? and status='approved'",
            row["pg"],
            row["student"],
        )
    ):
        abort(400, "Approve residency before publishing a review.")
    if kind=="listing" and action=="approved" and not DEMO:
        if not one("""select 1 from listing_profiles l join contact_settings c on c.pg=l.pg
                      where l.pg=? and l.proof is not null and c.verified_by is not null""",oid):
            abort(409,"Check the ownership document and confirm the contact before approving this home.")
    if str(row[col])==action:
        return done("dashboard","That choice is already saved.")
    if kind=="report" and row["status"]!="pending":
        abort(409,"Another moderator handled this report.")
    if kind=="listing":
        feedback=request.form.get("feedback","").strip() if action in ("rejected","inactive") else ""
        if len(feedback)>600 or (not DEMO and action=="rejected" and not feedback):
            abort(400,"Tell the owner what to correct in up to 600 characters.")
        run("update listing_profiles set feedback=? where pg=?",feedback,oid)
    housing.audit(kind,oid,action)
    if kind == "report" and action == "hide photo":
        if not row["photo"]:
            abort(400)
        run("update photos set status='hidden',is_cover=0 where id=?", row["photo"])
        run("""update photos set is_cover=1
               where id=(select min(id) from photos where pg=? and source='owner' and status='published')
               and not exists(select 1 from photos where pg=? and is_cover=1)""",row["pg"],row["pg"])
        action = "resolved"
    if kind == "report" and action == "deactivate listing":
        run("update pgs set status='inactive' where id=?", row["pg"])
        action = "resolved"
    run("update " + table + " set " + col + "=? where id=?", action, oid)
    if kind=="user":
        invalidate(oid)
        housing.notify(oid,"Account "+("reactivated" if action=="1" else "suspended"),"/profile")
    elif kind=="listing":
        housing.notify(row["owner"],row["name"]+" · "+action,"/dashboard")
    elif kind in ("review","verification","report"):
        uid=row["reporter"] if kind=="report" else row["student"]
        home=one("select name from pgs where id=?",row["pg"])
        housing.notify(uid,f'{home["name"]} · {kind.title()} {action}',"/dashboard")
    return done("dashboard", "Moderation decision saved.")


@app.errorhandler(500)
@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(405)
@app.errorhandler(409)
@app.errorhandler(413)
@app.errorhandler(429)
def errors(e):
    if e.code==500:
        # Avoid querying an unavailable database while rendering the error page.
        g.user=None
    return view("error", error=e), e.code


if __name__ == "__main__":
    app.run(port=int(os.getenv("PORT", "5128")), debug=False)
