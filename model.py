from preview_data import ALIASES, DOMAIN, EXTRA, seed
import math
import os
import secrets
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
SAMPLE_OWNER_EMAIL = "sample-catalogue@nestly.example"
SAMPLE_LISTINGS = (
    ("Aster House", "Koramangala", 9500),
    ("The Maple Residence", "Whitefield", 11500),
    ("Olive Grove PG", "Electronic City", 8200),
    ("Campus Corner", "Peenya", 6800),
    ("Cedar House", "Yeshwanthpur", 8900),
)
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
        photo_columns = {row["name"] for row in db.execute("pragma table_info(photos)")}
        for field, declaration in (
            ("caption", "text not null default ''"),
            ("is_cover", "integer not null default 0 check(is_cover in (0,1))"),
        ):
            if field not in photo_columns:
                db.execute("alter table photos add column " + field + " " + declaration)
        review_columns = {row["name"] for row in db.execute("pragma table_info(reviews)")}
        if "residency_status" not in review_columns:
            db.execute(
                """alter table reviews add column residency_status text not null
                   default 'previously' check(residency_status in ('currently','previously'))"""
            )
        db.execute(
            """update photos set is_cover=1 where source='owner'
               and id in (select min(id) from photos where source='owner' group by pg)
               and not exists(select 1 from photos cover where cover.pg=photos.pg
                              and cover.source='owner' and cover.is_cover=1)"""
        )
        db.execute(
            "create unique index if not exists owner_cover_per_pg on photos(pg) where source='owner' and is_cover=1"
        )
        if db.execute("select 1 from users limit 1").fetchone():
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
            if demo:
                owner = db.execute(
                    "select id from users where email='owner@nestly.example' and role='owner' and demo=1"
                ).fetchone()
                if owner:
                    seed_sample_listings(db, owner["id"])
                    seed(db,owner["id"])
            else:
                seed_production_sample_catalogue(db)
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
            seed_production_sample_catalogue(db)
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
        seed_sample_listings(db, 2)
        seed(db,2)


def seed_sample_listings(db, owner_id):
    cover_images = {
        "Aster House": "room3.jpg",
        "The Maple Residence": "room2.jpg",
        "Olive Grove PG": "room4.jpg",
        "Campus Corner": "room5.jpg",
        "Cedar House": "update3.jpg",
    }
    gallery_images = {
        "Aster House": ("update1.jpg", "Study area"),
        "The Maple Residence": ("update2.jpg", "Shared common area"),
        "Olive Grove PG": ("update5.jpg", "Dining area"),
        "Campus Corner": ("update1.jpg", "Study area"),
        "Cedar House": ("update2.jpg", "Shared common area"),
        "Juniper Courtyard": ("update1.jpg", "Sample study-area photograph"),
        "Brook Lane Studios": ("update2.jpg", "Sample shared-area photograph"),
        "Metro Study House": ("update5.jpg", "Sample dining-area photograph"),
        "Fern Terrace": ("update5.jpg", "Sample dining-area photograph"),
    }
    for i, (name, locality, rent) in enumerate(SAMPLE_LISTINGS, 1):
        coords = COORDS[locality]
        db.execute(
            """insert into pgs(owner,name,description,address,city,locality,rent,deposit,facilities,food,safety,contact,rooms,lat,lon,status,featured,demo)
            values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'approved',?,1)
            on conflict(name,city,locality) where demo=1 do nothing""",
            (
                owner_id,
                name,
                "A student residence in "
                + locality
                + " with furnished shared rooms, study desks and a communal dining space.",
                str(12 + i) + " Garden Lane",
                "Bangalore",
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
        listing = db.execute(
            "select id,owner from pgs where name=? and city='Bangalore' and locality=? and demo=1",
            (name, locality),
        ).fetchone()
        if not listing or listing["owner"] != owner_id:
            raise RuntimeError("An illustrative PG is already associated with a different owner.")
        path = "/static/images/" + cover_images[name]
        cover = db.execute(
            """select id from photos where pg=? and source='owner'
               order by is_cover desc,id limit 1""",
            (listing["id"],),
        ).fetchone()
        if cover:
            db.execute(
                "update photos set is_cover=0 where pg=? and source='owner'",
                (listing["id"],),
            )
            db.execute(
                """update photos set path=?,caption='Shared student accommodation room',
                   is_cover=1 where id=?""",
                (path, cover["id"]),
            )
        else:
            db.execute(
                """insert into photos(pg,uploader,path,source,created,status,caption,is_cover)
                   values(?,?,?,'owner',?,'published','Shared student accommodation room',1)""",
                (listing["id"], owner_id, path, TODAY()),
            )
        gallery_image, caption = gallery_images[name]
        gallery_path = "/static/images/" + gallery_image
        db.execute(
            """insert into photos(pg,uploader,path,source,created,status,caption,is_cover)
               select ?,?,?,'owner',?,'published',?,0
               where not exists(select 1 from photos where pg=? and path=? and source='owner')""",
            (
                listing["id"], owner_id, gallery_path, TODAY(), caption,
                listing["id"], gallery_path,
            ),
        )


def seed_production_sample_catalogue(db):
    demo_users = db.execute(
        "select id,email,role,active from users where demo=1"
    ).fetchall()
    demo_users=[u for u in demo_users if u["email"] not in {a+DOMAIN for a in ALIASES}]
    if any(user["email"].casefold() != SAMPLE_OWNER_EMAIL for user in demo_users):
        raise RuntimeError("Production contains unapproved demo accounts; sample data was not changed.")
    if len(demo_users) > 1:
        raise RuntimeError("Production contains duplicate sample-owner accounts.")

    owner = demo_users[0] if demo_users else None
    expected = {(name, "Bangalore", locality) for name, locality, _ in SAMPLE_LISTINGS}
    existing_samples = db.execute(
        "select id,owner,name,city,locality from pgs where demo=1"
    ).fetchall()
    expected.update((row[0],"Bangalore",row[1]) for row in EXTRA)
    private_owner=db.execute("select id from users where email=? and demo=1 and role='owner'",("pgowner"+DOMAIN,)).fetchone()
    if private_owner: existing_samples=[p for p in existing_samples if p["owner"]!=private_owner["id"]]
    if any(
        (pg["name"], pg["city"], pg["locality"]) not in expected
        or (owner and pg["owner"] != owner["id"])
        for pg in existing_samples
    ):
        raise RuntimeError("Production contains unapproved illustrative listings; sample data was not changed.")
    if existing_samples and not owner:
        raise RuntimeError("Illustrative listings exist without their reserved sample owner.")

    if owner:
        if owner["role"] != "owner":
            raise RuntimeError("The reserved sample-catalogue account has an unexpected role.")
        if owner["active"]:
            db.execute("update users set active=0 where id=? and demo=1", (owner["id"],))
            owner = db.execute(
                "select id,email,role,active,demo from users where id=?",
                (owner["id"],),
            ).fetchone()
    else:
        db.execute(
            """insert into users(name,email,password,role,active,demo)
            values(?,?,?,?,0,1) on conflict do nothing""",
            (
                "Illustrative catalogue (disabled)",
                SAMPLE_OWNER_EMAIL,
                generate_password_hash(secrets.token_urlsafe(48)),
                "owner",
            ),
        )
        owner = db.execute(
            "select id,email,role,active,demo from users where email=?",
            (SAMPLE_OWNER_EMAIL,),
        ).fetchone()
        if (
            not owner
            or owner["role"] != "owner"
            or owner["demo"] != 1
            or owner["active"]
        ):
            raise RuntimeError("The reserved sample-catalogue account could not be created safely.")

    if owner["active"]:
        raise RuntimeError("The sample-catalogue account must remain disabled.")
    if any(
        db.execute(
            "select 1 from " + table + " r join pgs p on p.id=r.pg where p.demo=1 limit 1"
        ).fetchone()
        for table in ("verifications", "reviews")
    ) or db.execute(
        "select 1 from photos ph join pgs p on p.id=ph.pg where p.demo=1 and ph.source='resident' limit 1"
    ).fetchone():
        raise RuntimeError("Illustrative PGs must not contain resident evidence or reviews.")

    seed_sample_listings(db, owner["id"])
    seed(db,owner["id"],hosted=bool(os.getenv("VERCEL") or os.getenv("DATABASE_URL")))
    seeded = db.execute(
        "select count(*) as count from pgs where demo=1 and owner=?",
        (owner["id"],),
    ).fetchone()["count"]
    if seeded != len(SAMPLE_LISTINGS)+len(EXTRA):
        raise RuntimeError("The complete illustrative PG catalogue could not be seeded.")


def reviews(db, pg):
    return db.execute(
        """select r.*,u.name,f.taste,f.hygiene,f.variety,f.meal_quality,s.security,s.cctv,s.neighborhood,s.curfew,d.amount,d.refund,d.dispute,d.experience
    from reviews r join users u on u.id=r.student and u.active=1 and u.demo=0 join verifications v on v.student=r.student and v.pg=r.pg and v.status='approved'
    join food_ratings f on f.review=r.id join safety_ratings s on s.review=r.id join deposits d on d.review=r.id
    join pgs p on p.id=r.pg
    where r.pg=? and r.status='approved' and p.demo=0 order by r.id desc""",
        (pg,),
    ).fetchall()


def details(db, row):
    p = dict(row)
    p["reviews"] = rs = reviews(db, p["id"])
    p["photos"] = [
        dict(r)
        for r in db.execute(
            """select ph.* from photos ph join users u on u.id=ph.uploader
    join pgs p on p.id=ph.pg
    where ph.pg=? and ph.status='published' and
    (ph.source='owner' or (p.demo=0 and u.demo=0)) and
    (u.active=1 or (p.demo=1 and ph.source='owner')) and
    (ph.source='owner' or exists(select 1 from verifications v where v.pg=ph.pg and v.student=ph.uploader and v.status='approved')) order by ph.id desc""",
            (p["id"],),
        )
    ]
    p["cover"] = next(
        (
            ph["path"]
            for ph in p["photos"]
            if ph["source"] == "owner" and ph["is_cover"]
        ),
        next((ph["path"] for ph in p["photos"] if ph["source"] == "owner"), None),
    )
    p["amenities"] = p["facilities"].split(",") if p["facilities"] else []
    p["stats"] = {
        k: round(mean(r[k] for r in rs), 2) if rs else None
        for k in (*FOOD, *SAFETY, "overall", "cleanliness", "management")
    }
    p["sample_reviews"] = (
        [
            dict(review)
            for review in db.execute(
                """select * from preview_feedback where pg=?
                   order by created desc,id desc""",
                (p["id"],),
            )
        ]
        if p["demo"]
        else []
    )
    p["sample_count"] = len(p["sample_reviews"])
    p["sample_stats"] = {
        key: round(mean(review[key] for review in p["sample_reviews"]), 1)
        if p["sample_reviews"]
        else None
        for key in ("overall", "cleanliness", "management", *FOOD, *SAFETY)
    }
    p["sample_food_score"] = (
        round(mean(p["sample_stats"][key] for key in FOOD), 1)
        if p["sample_reviews"]
        else None
    )
    p["sample_safety_score"] = (
        round(mean(p["sample_stats"][key] for key in SAFETY), 1)
        if p["sample_reviews"]
        else None
    )
    p["display_stats"] = p["sample_stats"] if p["demo"] else p["stats"]
    p["sample_photos"] = (
        [
            dict(photo)
            for photo in db.execute(
                """select ph.* from practice_photos ph
                   join practice_stays s on s.id=ph.stay
                   where s.pg=? order by ph.id desc""",
                (p["id"],),
            )
        ]
        if p["demo"]
        else []
    )
    p["food_score"] = round(mean(p["stats"][k] for k in FOOD), 1) if rs else None
    p["safety_score"] = round(mean(p["stats"][k] for k in SAFETY), 1) if rs else None
    p["display_food_score"] = p["sample_food_score"] if p["demo"] else p["food_score"]
    p["display_safety_score"] = p["sample_safety_score"] if p["demo"] else p["safety_score"]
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
    if p["demo"]:
        p["parts"] = {key: None for key in p["parts"]}
    p["score"] = (
        None
        if p["demo"]
        else round(mean(p["parts"].values()))
        if len(rs) >= 2
        else None
    )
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
