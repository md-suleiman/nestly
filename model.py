import math
import os
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from statistics import mean
from werkzeug.security import generate_password_hash

FOOD = ("taste", "hygiene", "variety", "meal_quality")
SAFETY = ("security", "cctv", "neighborhood", "curfew")
FACILITIES = (
    "Wi-Fi",
    "Meals",
    "Laundry",
    "Housekeeping",
    "CCTV",
    "Power backup",
    "Parking",
    "Gym",
)
LOCALITIES = ("Koramangala", "Whitefield", "Electronic City", "Peenya", "Yeshwanthpur")
COORDS = dict(
    zip(
        LOCALITIES,
        [
            (12.9352, 77.6245),
            (12.9698, 77.7500),
            (12.8452, 77.6602),
            (13.0285, 77.5197),
            (13.0250, 77.5380),
        ],
    )
)
TODAY = lambda: date.today().isoformat()


def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def init(db, demo, preview_password=None):
    db.executescript(Path(__file__).with_name("schema.sql").read_text())
    with db:
        db.execute("BEGIN IMMEDIATE")
        columns = {row["name"] for row in db.execute("pragma table_info(pgs)")}
        for field in ("sharing", "gender"):
            if field not in columns:
                db.execute("alter table pgs add column " + field + " text not null default 'Unspecified'")
        if db.execute("select 1 from users limit 1").fetchone():
            if (
                not demo
                and db.execute("select 1 from users where demo=1 limit 1").fetchone()
            ):
                raise RuntimeError(
                    "Production mode needs a separate data directory without demo accounts."
                )
            if demo and not db.execute("select 1 from schema_updates where version=2").fetchone():
                # Only retire provenance unique to the original, bundled fixtures.
                db.execute("""update reviews set status='illustrative' where exists
                    (select 1 from verifications v join users u on u.id=v.student join pgs p on p.id=v.pg
                     where v.pg=reviews.pg and v.student=reviews.student and v.evidence='' and
                     v.note='Illustrative residency fixture' and p.demo=1 and u.demo=1)""")
                db.execute("update verifications set status='illustrative' where evidence='' and note='Illustrative residency fixture' and pg in (select id from pgs where demo=1) and student in (select id from users where demo=1)")
                db.execute("update photos set status='illustrative' where source='resident' and path like '/static/images/update%.jpg' and pg in (select id from pgs where demo=1) and uploader in (select id from users where demo=1)")
                db.execute("update users set password=? where demo=1",(generate_password_hash(preview_password),))
                db.execute("insert into schema_updates values(2)")
            return
        if not demo:
            email, password = os.getenv("NESTLY_ADMIN_EMAIL"), os.getenv(
                "NESTLY_ADMIN_PASSWORD", ""
            )
            if not email or len(password) < 12:
                raise RuntimeError(
                    "Supply NESTLY_ADMIN_EMAIL and a 12-character NESTLY_ADMIN_PASSWORD for first setup."
                )
            db.execute(
                "insert into users(name,email,password,role) values(?,?,?,'admin')",
                ("Administrator", email, generate_password_hash(password)),
            )
            return
        db.execute("insert into schema_updates values(2)")
        pw = generate_password_hash(preview_password)
        for name, role, alias in [
            ("Ananya Rao", "student", "student"),
            ("Arun Shah", "owner", "owner"),
            ("Workspace administrator", "admin", "admin"),
            ("Riya Nair", "student", "riya"),
        ]:
            db.execute(
                "insert into users(name,role,email,password,demo) values(?,?,?,?,1)",
                (name, role, alias + "@nestly.example", pw),
            )
        names = [
            "Aster House",
            "The Maple Residence",
            "Olive Grove PG",
            "Campus Corner",
            "Cedar House",
        ]
        for i, (name, locality) in enumerate(zip(names, LOCALITIES), 1):
            rent = [9500, 11500, 8200, 6800, 8900][i - 1]
            coords = COORDS[locality]
            db.execute(
                """insert into pgs(owner,name,description,address,city,locality,rent,deposit,facilities,food,safety,contact,rooms,lat,lon,status,featured,demo)
            values(2,?,?,?,'Bangalore',?,?,?,?,?,?,?,?,?,?,'approved',?,1)""",
                (
                    name,
                    "A student residence in "
                    + locality
                    + " with furnished shared rooms, study desks and a communal dining space.",
                    str(12 + i) + " Garden Lane",
                    locality,
                    rent,
                    rent * 2,
                    ",".join(FACILITIES[: 5 + (i % 3)]),
                    "Three meals daily with vegetarian options.",
                    "Staffed entrance and CCTV in common areas.",
                    "owner@nestly.example",
                    i + 1,
                    *coords,
                    int(i in (1, 3)),
                ),
            )
            path = "/static/images/room" + str(i) + ".jpg"
            db.execute(
                "insert into photos(pg,uploader,path,source,created) values(?,2,?,'owner',?)",
                (i, path, TODAY()),
            )


def reviews(db, pg):
    return db.execute(
        """select r.*,u.name,f.taste,f.hygiene,f.variety,f.meal_quality,s.security,s.cctv,s.neighborhood,s.curfew,d.amount,d.refund,d.dispute,d.experience
    from reviews r join users u on u.id=r.student and u.active=1 join verifications v on v.student=r.student and v.pg=r.pg and v.status='approved'
    join food_ratings f on f.review=r.id join safety_ratings s on s.review=r.id join deposits d on d.review=r.id
    where r.pg=? and r.status='approved' order by r.id desc""",
        (pg,),
    ).fetchall()


def details(db, row):
    p = dict(row)
    p["reviews"] = rs = reviews(db, p["id"])
    p["photos"] = [
        dict(r)
        for r in db.execute(
            """select ph.* from photos ph join users u on u.id=ph.uploader and u.active=1
    where ph.pg=? and ph.status='published' and (ph.source='owner' or exists(select 1 from verifications v where v.pg=ph.pg and v.student=ph.uploader and v.status='approved')) order by ph.id desc""",
            (p["id"],),
        )
    ]
    p["cover"] = next(
        (ph["path"] for ph in p["photos"] if ph["source"] == "owner"), None
    )
    p["amenities"] = p["facilities"].split(",") if p["facilities"] else []
    p["stats"] = {
        k: round(mean(r[k] for r in rs), 2) if rs else None
        for k in (*FOOD, *SAFETY, "overall", "cleanliness", "management")
    }
    p["food_score"] = round(mean(p["stats"][k] for k in FOOD), 1) if rs else None
    p["safety_score"] = round(mean(p["stats"][k] for k in SAFETY), 1) if rs else None
    recent = any(
        ph["source"] == "resident"
        and ph["created"] >= (date.today() - timedelta(days=30)).isoformat()
        for ph in p["photos"]
    )
    p["parts"] = {
        "Food quality": (
            round(20 * mean(p["stats"][k] for k in FOOD), 1) if rs else None
        ),
        "Safety": round(20 * mean(p["stats"][k] for k in SAFETY), 1) if rs else None,
        "Deposit transparency": (
            round(
                100
                * mean(
                    r["amount"] == p["deposit"]
                    and not r["dispute"]
                    and r["refund"] not in ("Delayed", "Denied")
                    for r in rs
                ),
                1,
            )
            if rs
            else None
        ),
        "Verified reviews": min(100, 50 * len(rs)),
        "Recent resident photos": 100 if recent else 0,
    }
    p["score"] = round(mean(p["parts"].values())) if len(rs) >= 2 else None
    p["last_review"] = max((r["created"] for r in rs), default=None)
    p["last_photo"] = max((ph["created"] for ph in p["photos"] if ph["source"]=="resident"), default=None)
    return p


def km(lat, lon, p):
    if p["lat"] is None:
        return None
    a, b, c, d = map(math.radians, (lat, lon, p["lat"], p["lon"]))
    return (
        6371
        * 2
        * math.asin(
            min(
                1,
                math.sqrt(
                    math.sin((c - a) / 2) ** 2
                    + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
                ),
            )
        )
    )
