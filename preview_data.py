"""Public illustrations and private practice accounts, isolated from resident evidence."""

import os
from datetime import date, timedelta
from werkzeug.security import generate_password_hash

ALIASES = {
    "student": ("student", "NESTLY_PREVIEW_STUDENT_PASSWORD"),
    "pgowner": ("owner", "NESTLY_PREVIEW_OWNER_PASSWORD"),
}
DOMAIN = "@practice.nestly.invalid"
EXTRA = (
    (
        "Juniper Courtyard",
        "Koramangala",
        12800,
        19000,
        "Single",
        "All genders",
        "Wi-Fi,Laundry,Housekeeping",
        "Breakfast and dinner in the courtyard dining room.",
        3,
        12.924,
        77.638,
        "update1.jpg",
    ),
    (
        "Brook Lane Studios",
        "Whitefield",
        16200,
        24000,
        "Single",
        "Women",
        "Wi-Fi,Power backup,Parking",
        "Kitchenettes for self-catering.",
        2,
        12.981,
        77.738,
        "update2.jpg",
    ),
    (
        "Metro Study House",
        "Yeshwanthpur",
        7400,
        8500,
        "Triple",
        "Men",
        "Wi-Fi,Meals,CCTV",
        "Vegetarian meals served twice daily.",
        4,
        13.035,
        77.545,
        "update3.jpg",
    ),
    (
        "Fern Terrace",
        "Electronic City",
        10200,
        12000,
        "Double",
        "All genders",
        "Wi-Fi,Laundry,Meals",
        "Rotating regional dinner menu and packed lunches.",
        0,
        12.849,
        77.673,
        "update4.jpg",
    ),
)


def shared_account(user):
    return bool(
        user and user["demo"] and user["email"] in {alias + DOMAIN for alias in ALIASES}
    )


def listing(db, owner, row, private=False):
    (
        name,
        area,
        rent,
        deposit,
        sharing,
        gender,
        facilities,
        food,
        rooms,
        lat,
        lon,
        image,
    ) = row
    pid = db.execute(
        """insert into pgs(owner,name,description,address,city,locality,rent,deposit,sharing,gender,
      facilities,food,safety,contact,rooms,lat,lon,status,demo) values(?,?,?,?,'Bangalore',?,?,?,?,?,?,?,?,?,?,?,?,?,1) returning id""",
        (
            owner,
            name,
            f"{sharing} occupancy in {area}, with {facilities.lower().replace(',', ', ')}.",
            "Garden Road, " + area,
            area,
            rent,
            deposit,
            sharing,
            gender,
            facilities,
            food,
            "Controlled entry and a staffed reception.",
            "pgowner" + DOMAIN,
            rooms,
            lat,
            lon,
            "workspace" if private else "approved",
        ),
    ).fetchone()["id"]
    db.execute(
        "insert into photos(pg,uploader,path,source,created) values(?,?,?,'owner',?)",
        (pid, owner, "/static/images/" + image, date.today().isoformat()),
    )
    return pid


def seed(db, catalogue_owner, hosted=False):
    users = {}
    for alias, (role, setting) in ALIASES.items():
        email = alias + DOMAIN
        user = db.execute(
            "select id,demo,role from users where email=?", (email,)
        ).fetchone()
        if not user:
            secret = os.environ[setting] if hosted else os.getenv(setting, alias)
            if len(secret) < 5:
                raise ValueError("Preview account configuration is incomplete.")
            db.execute(
                "insert into users(name,email,password,role,demo) values(?,?,?,?,1)",
                (
                    "Ananya" if role == "student" else "Courtyard Living",
                    email,
                    generate_password_hash(secret),
                    role,
                ),
            )
            user = db.execute(
                "select id,demo,role from users where email=?", (email,)
            ).fetchone()
        if not user["demo"] or user["role"] != role:
            raise ValueError(
                "Reserved preview account conflicts with an existing user."
            )
        users[role] = user["id"]
    if db.execute("select 1 from schema_updates where version=4").fetchone():
        return
    for index, row in enumerate(EXTRA):
        pid = listing(db, catalogue_owner, row)
        if index < 3:
            db.execute(
                "insert into practice_reviews(student,pg,body,stars,created) values(?,?,?,?,?)",
                (
                    users["student"],
                    pid,
                    (
                        "My desk had room for both books and a monitor.",
                        "The kitchenette worked well for late classes.",
                        "The short trip to the metro made early lectures easier.",
                    )[index],
                    (4, 5, 4)[index],
                    (date.today() - timedelta(days=12 + index * 18)).isoformat(),
                ),
            )
        if index < 2:
            db.execute("insert into favourites values(?,?)", (users["student"], pid))
    private = list(EXTRA[0])
    private[0] = "Courtyard Study Residence"
    pid = listing(db, users["owner"], private, True)
    for event, count in (("view", 37), ("enquiry", 6), ("save", 9)):
        db.execute(
            "insert into pg_activity(pg,event,quantity,practice) values(?,?,?,1)",
            (pid, event, count),
        )
    db.execute("insert into schema_updates values(4)")
