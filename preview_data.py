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
        "room6.jpg",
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
        "room7.jpg",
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
        "room8.jpg",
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
        "room9.jpg",
    ),
)
EXTRA_GALLERIES = (
    ("Juniper Courtyard", "update1.jpg", "Study area"),
    ("Brook Lane Studios", "update2.jpg", "Shared common area"),
    ("Metro Study House", "update5.jpg", "Dining area"),
    ("Fern Terrace", "update1.jpg", "Study area"),
)

FEEDBACK = {
    "Aster House": (
        ("The shared room stays quiet after dinner, and there is enough wardrobe space for a semester's things.", "Double-sharing resident; stayed through a term", (5, 4, 4, 4, 5, 4, 4, 5, 4, 5, 4), "Returned", 0, "The listed deposit was returned after the room check; the timeline was explained up front."),
        ("Dinner is comforting and the caretaker sorts small repairs quickly. The bathroom could use a more regular deep clean.", "Student in a shared room, returning home on weekends", (4, 3, 4, 4, 4, 4, 4, 4, 4, 4, 3), "Returned", 0, "Refund arrived in two weeks, as the manager had said."),
        ("Good desks and reliable entry checks, though the weekday menu repeats more than I would like.", "Resident preparing for campus placements", (4, 4, 3, 3, 5, 3, 4, 5, 4, 4, 4), "Delayed", 1, "I had to follow up twice about the deposit deduction and did not get a clear itemised note."),
    ),
    "The Maple Residence": (
        ("The kitchenette is useful when my lab runs late. The room is bright and the building feels calm at night.", "Single-room resident with late campus hours", (5, 5, 4, 4, 5, 3, 4, 4, 3, 5, 4), "Still resident", 0, "I am still staying here; the deposit terms were written clearly."),
        ("Friendly manager and good laundry access. Wi-Fi slowed down during evening calls, but meals were fresh.", "Resident sharing a floor with postgraduate students", (4, 4, 4, 4, 4, 4, 4, 4, 3, 5, 4), "Returned", 0, "The refund matched the receipt and came a little after checkout."),
        ("The security desk is attentive and the room was clean on arrival. I wanted more variety at breakfast.", "Student who stayed for an internship", (4, 5, 3, 3, 5, 3, 3, 5, 4, 5, 3), "Returned", 0, "No dispute; the manager confirmed the amount before I moved out."),
    ),
    "Olive Grove PG": (
        ("The dinner menu changes through the week and the shared study corner is handy before exams.", "Triple-sharing resident; stayed for two semesters", (5, 4, 4, 5, 4, 5, 5, 4, 3, 4, 4), "Returned", 0, "The full deposit came back after I handed over the keys."),
        ("Staff at the entrance are reassuring. A leaking tap took several reminders to fix.", "Resident in a room near the common washroom", (3, 3, 2, 4, 4, 4, 3, 4, 4, 4, 3), "Delayed", 1, "A repair deduction was unclear and the final refund took longer than expected."),
        ("Meals are simple and filling; the room gets warm in the afternoon and needs better ventilation.", "Student who commuted to an Electronic City campus", (4, 3, 4, 4, 4, 3, 4, 5, 4, 4, 4), "Still resident", 0, "I have not moved out yet, but the terms and amount were clear."),
    ),
    "Campus Corner": (
        ("The short walk to the bus stop saves time, and the shared room has a useful desk for each bed.", "Budget-conscious student in a triple room", (4, 4, 4, 3, 4, 4, 4, 4, 3, 4, 4), "Returned", 0, "The manager shared a checkout list and returned the deposit promptly."),
        ("Good value for the rent and a quiet floor. The food is hygienic, though the menu is quite basic.", "Resident attending morning classes", (4, 4, 3, 3, 5, 3, 3, 4, 3, 4, 4), "Returned", 0, "No deduction was made and the final amount matched the receipt."),
        ("Common areas are checked regularly, but I had to chase a cupboard repair and a deposit question.", "Student who stayed during a summer course", (3, 3, 2, 3, 4, 3, 3, 4, 4, 4, 3), "Delayed", 1, "The refund was eventually paid; communication about the delay could have been better."),
    ),
    "Cedar House": (
        ("The room has good natural light and the manager shared clear visitor and quiet-hour rules.", "Double-sharing resident; stayed for a project term", (5, 5, 4, 4, 5, 4, 4, 5, 4, 5, 4), "Returned", 0, "The deposit was settled in the week after checkout."),
        ("The washrooms were kept tidy and the gate staff knew residents by name. Dinner portions varied by day.", "Student living near the Yeshwanthpur transit links", (4, 4, 4, 3, 4, 4, 4, 5, 3, 5, 4), "Still resident", 0, "I am still here; I have had no deposit issue so far."),
        ("Management responded quickly to a power issue. The refund note could have explained one small deduction better.", "Resident in a shared room for one semester", (4, 4, 3, 4, 5, 3, 4, 4, 4, 4, 3), "Returned", 1, "The refund was received, but the reason for the deduction was not itemised."),
    ),
    "Juniper Courtyard": (
        ("Breakfast is fresh, the courtyard gives everyone space to study, and the caretaker notices maintenance issues.", "Single-room resident; lived here for a semester", (5, 5, 5, 5, 5, 4, 5, 4, 3, 5, 4), "Returned", 0, "Checkout was straightforward and the deposit reached my account on time."),
        ("The common area is welcoming and entry feels controlled. Dinner can be late on busy weekdays.", "Resident who often studies in the shared courtyard", (4, 4, 4, 4, 5, 4, 4, 5, 4, 5, 4), "Still resident", 0, "I am staying currently; the written deposit terms were easy to understand."),
        ("Meals are homely, but a bathroom fixture stayed loose for several days after I reported it.", "Student in a single room near the courtyard", (3, 3, 2, 5, 4, 4, 4, 4, 3, 4, 4), "Delayed", 1, "The final refund came after follow-up and the repair deduction was not fully explained."),
    ),
    "Brook Lane Studios": (
        ("The kitchenette and power backup are practical for project deadlines, and my room had good storage.", "Single-room resident who cooks some weekday meals", (5, 4, 4, 4, 5, 3, 4, 4, 3, 5, 4), "Still resident", 0, "I am still staying; the deposit amount was confirmed in writing."),
        ("A quiet building with helpful laundry access. The first maintenance request took a few days.", "Resident working from home two days a week", (4, 3, 3, 4, 4, 4, 4, 4, 3, 5, 4), "Returned", 0, "The refund was complete after the room inspection."),
        ("I like having a small cooking area, but the evening Wi-Fi is not always steady.", "Student with an irregular class and lab schedule", (4, 4, 3, 3, 5, 3, 4, 5, 3, 4, 4), "Delayed", 0, "The manager explained the delay and sent the deposit a few days later."),
    ),
    "Metro Study House": (
        ("The meal timings suit early lectures, and the desk space is enough for books and a laptop.", "Triple-sharing resident commuting to morning classes", (4, 4, 4, 4, 4, 3, 4, 5, 4, 4, 4), "Returned", 0, "The amount was returned after checkout with no disagreement."),
        ("CCTV near the entry and a staffed reception are reassuring. The room is busy at exam time.", "Resident in a shared hostel-style room", (4, 3, 3, 3, 4, 3, 3, 5, 5, 4, 3), "Still resident", 0, "I am currently staying; no refund is due yet."),
        ("Vegetarian meals are consistent and the manager responds to messages. Washroom cleaning could be more frequent.", "Student sharing with two classmates", (3, 2, 3, 4, 4, 3, 3, 4, 4, 4, 3), "Delayed", 1, "I needed an extra follow-up to understand a cleaning-related deduction."),
    ),
    "Fern Terrace": (
        ("The rotating dinner menu is a nice change and the laundry area is easy to use.", "Double-sharing resident who stayed for a semester", (5, 4, 4, 5, 4, 5, 5, 4, 3, 4, 4), "Returned", 0, "The deposit was returned in full after the room inspection."),
        ("Packed lunches help on long workdays. Management is polite, though a window latch needed repeated attention.", "Resident with a long weekday commute", (4, 3, 3, 4, 4, 4, 4, 4, 3, 4, 3), "Delayed", 0, "I received the refund after a short delay and a reminder."),
        ("The room is comfortable and the common spaces are bright. I would like clearer updates about deposit deductions.", "Student in a double room near the dining area", (4, 4, 2, 4, 5, 4, 4, 4, 3, 4, 4), "Returned", 1, "The final amount arrived, but the deduction explanation was not specific."),
    ),
}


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
        """insert into photos(pg,uploader,path,source,created,caption,is_cover)
           values(?,?,?,'owner',?,?,1)""",
        (pid, owner, "/static/images/" + image, date.today().isoformat(), "Shared room and sleeping area"),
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
    if not db.execute("select 1 from schema_updates where version=4").fetchone():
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

    if not db.execute("select 1 from schema_updates where version=5").fetchone():
        listings = db.execute(
            "select id,name,deposit from pgs where demo=1 and status='approved'"
        ).fetchall()
        for pg in listings:
            for index, feedback in enumerate(FEEDBACK[pg["name"]]):
                body, context, ratings, refund, dispute, experience = feedback
                db.execute(
                    """insert into preview_feedback(
                        pg,source,body,overall,cleanliness,management,taste,hygiene,variety,
                        meal_quality,security,cctv,neighborhood,curfew,amount,refund,dispute,
                        experience,resident_context,created
                    ) values(?,'sample',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        pg["id"], body, *ratings, pg["deposit"], refund, dispute, experience,
                        context, (date.today() - timedelta(days=8 + index * 19)).isoformat(),
                    ),
                )
        db.execute("insert into schema_updates values(5)")

    if not db.execute("select 1 from schema_updates where version=6").fetchone():
        student = users["student"]
        previous_pg = db.execute(
            "select id,deposit from pgs where demo=1 and name='Juniper Courtyard'"
        ).fetchone()
        current_pg = db.execute(
            "select id from pgs where demo=1 and name='Brook Lane Studios'"
        ).fetchone()
        start = date.today() - timedelta(days=86)
        end = date.today() - timedelta(days=21)
        db.execute(
            """insert into practice_stays(student,pg,start_date,end_date,status)
               values(?,?,?,?, 'completed')""",
            (student, previous_pg["id"], start.isoformat(), end.isoformat()),
        )
        previous = db.execute(
            "select id from practice_stays where student=? and pg=?",
            (student, previous_pg["id"]),
        ).fetchone()["id"]
        db.execute(
            """insert into preview_feedback(
                pg,practice_stay,source,body,overall,cleanliness,management,taste,hygiene,
                variety,meal_quality,security,cctv,neighborhood,curfew,amount,refund,dispute,
                experience,resident_context,created
            ) values(?,?,'practice',?,4,4,4,5,4,4,4,4,3,5,4,?,'Returned',0,?,?,?)""",
            (
                previous_pg["id"], previous,
                "The courtyard was a comfortable place to revise, and dinner was usually fresh. One bathroom fixture took a few days to repair.",
                previous_pg["deposit"],
                "The deposit was returned after checkout, with a clear handover.",
                "Practice resident · previous Bangalore stay",
                end.isoformat(),
            ),
        )
        db.execute(
            """insert into practice_photos(stay,path,caption,created)
               values(?,?,?,?)""",
            (previous, "/static/images/update1.jpg", "Sample update: the quiet study corner I used after class.", (end - timedelta(days=8)).isoformat()),
        )
        db.execute(
            """insert into practice_stays(student,pg,start_date,end_date,status)
               values(?,?,?,?,'current')""",
            (
                student, current_pg["id"],
                (date.today() - timedelta(days=17)).isoformat(),
                (date.today() + timedelta(days=73)).isoformat(),
            ),
        )
        db.execute("insert into schema_updates values(6)")

    if not db.execute("select 1 from schema_updates where version=7").fetchone():
        for name, image, caption in EXTRA_GALLERIES:
            pg = db.execute(
                "select id,owner from pgs where name=? and city='Bangalore' and demo=1",
                (name,),
            ).fetchone()
            if not pg or pg["owner"] != catalogue_owner:
                raise RuntimeError("The Preview photo gallery does not match its listing owner.")
            path = "/static/images/" + image
            db.execute(
                """insert into photos(pg,uploader,path,source,created,status,caption,is_cover)
                   select ?,?,?,'owner',?,'published',?,0
                   where not exists(select 1 from photos where pg=? and path=? and source='owner')""",
                (
                    pg["id"], catalogue_owner, path, date.today().isoformat(), caption,
                    pg["id"], path,
                ),
            )
        db.execute("insert into schema_updates values(7)")

    if not db.execute("select 1 from schema_updates where version=8").fetchone():
        albums = {
            "Aster House": ("room3", "update1", "30096344"),
            "The Maple Residence": ("31944373", "update4", "34968154"),
            "Olive Grove PG": ("room4", "34316837", "5147366"),
            "Campus Corner": ("room5", "6549865", "13120918"),
            "Cedar House": ("room6", "35545651", "20200756"),
            "Juniper Courtyard": ("room2", "5373256", "update2"),
            "Brook Lane Studios": ("31976026", "update1", "5147364"),
            "Metro Study House": ("update3", "34316837", "30096344"),
            "Fern Terrace": ("room7", "update4", "update5"),
        }
        captions = {"update1":"Study desk","update2":"Shared lounge","update4":"Common room","update5":"Dining area",
                    "30096344":"Covered walkway","34316837":"Study hall","35545651":"Shared study space",
                    "6549865":"Indoor seating","5373256":"Courtyard seating"}
        for name, images in albums.items():
            pg = db.execute("select id from pgs where demo=1 and owner=? and name=? and status='approved'", (catalogue_owner,name)).fetchone()
            if not pg: raise ValueError("Catalogue gallery has no matching property.")
            pid = pg["id"]
            db.execute("delete from photos where pg=? and uploader=? and source='owner' and path like ?",(pid,catalogue_owner,"/static/images/%"))
            for index,image in enumerate(images):
                db.execute("""insert into photos(pg,uploader,path,source,created,caption,is_cover)
                           values(?,?,?,'owner',?,?,?)""",(pid,catalogue_owner,"/static/images/"+image+".jpg",
                           date.today().isoformat(), "Bedroom" if index==0 else captions.get(image,"Building exterior"),int(index==0)))
        workspace=db.execute("select id,deposit from pgs where owner=? and status='workspace' and demo=1 order by id limit 1",(users["owner"],)).fetchone()
        if workspace:
            for image,caption in (("30096344","Courtyard walkway"),("update4","Common room")):
                path="/static/images/"+image+".jpg"
                db.execute("""insert into photos(pg,uploader,path,source,created,caption,is_cover)
                              select ?,?,?,'owner',?,?,0 where not exists(select 1 from photos where pg=? and path=?)""",
                           (workspace["id"],users["owner"],path,date.today().isoformat(),caption,workspace["id"],path))
            db.execute("update pgs set contact=? where id=? and contact=?",("office@courtyard.invalid",workspace["id"],"pgowner"+DOMAIN))
            db.execute("""insert into preview_feedback(pg,source,body,overall,cleanliness,management,taste,hygiene,variety,
                        meal_quality,security,cctv,neighborhood,curfew,amount,refund,dispute,experience,resident_context,created)
                        values(?,'sample',?,4,4,4,4,4,3,4,4,4,4,4,?,'Still resident',0,?,?,?)""",
                       (workspace["id"],"The desk overlooks the courtyard. More lighting near the wardrobes would help in the evenings.",
                        workspace["deposit"],"Deposit terms are available at move-in.","Room layout",date.today().isoformat()))
        db.execute("update practice_photos set caption='Study corner' where caption=?",
                   ("Sample update: the quiet study corner I used after class.",))
        db.execute("insert into schema_updates values(8)")

    migrate_presentation_feedback(db,catalogue_owner,users["student"])


def migrate_presentation_feedback(db,catalogue_owner,student):
    if not db.execute("select 1 from schema_updates where version=9").fetchone():
        extend_catalogue_feedback(db, catalogue_owner)
        db.execute("delete from practice_reviews where student=?", (student,))
        db.execute("insert into schema_updates values(9)")


# Each entry describes a distinct fictional stay. Baseline feedback and any
# student-authored stay feedback are retained when upgrading an active database.
ADDITIONAL_FEEDBACK = {
    "The Maple Residence": [
        (5, "The kitchenette meant I could make dinner after the Whitefield labs closed."),
    ],
    "Olive Grove PG": [
        (2, "Coming back from Electronic City after class, I often missed the dinner window."),
        (4, "I could leave my notes on the shared study desk while my roommates used the dining room."),
    ],
    "Campus Corner": [
        (5, "The short Peenya commute kept my travel costs low even on six-day weeks."),
        (3, "In the triple room the middle desk is tight when all three chairs are pulled out."),
        (4, "Breakfast was ready before my first bus, although the same dishes came around often."),
    ],
    "Cedar House": [
        (4, "I could reach the Yeshwanthpur station without changing buses."),
        (5, "Afternoon light at the window desk made it a good spot for drawing assignments."),
        (2, "The quiet-hour rule helped inside, but traffic still carried up from the road."),
        (4, "The caretaker explained the visitor register before my parents came over."),
    ],
    "Juniper Courtyard": [
        (5, "My Koramangala single room had enough space for a drafting board beside the bed."),
        (4, "The courtyard breakfast tables stayed shaded until my first class."),
        (3, "Laundry pickup worked on weekdays; I had to wait until Monday after a weekend trip."),
        (5, "Housekeeping coordinated with my timetable instead of interrupting lectures."),
    ],
    "Brook Lane Studios": [
        (5, "Power backup kept the desk lamp on through my online viva in Whitefield."),
        (3, "The kitchenette counter fits one pan comfortably, but batch cooking takes planning."),
        (4, "Parking my scooter downstairs made the late commute easier."),
        (5, "Having my own room made night shifts and morning sleep manageable."),
        (2, "The laundry queue after office hours was longer than I expected."),
        (4, "I liked cooking on weekdays and keeping leftovers in the studio."),
    ],
    "Metro Study House": [
        (5, "The Yeshwanthpur metro connection saved me a change on my college route."),
        (3, "With three desks in use, video calls worked better in the common area."),
        (2, "I missed the vegetarian dinner after my evening practicals twice."),
        (4, "The entry camera and staffed reception made late arrivals straightforward."),
        (3, "Wi-Fi held up for notes but slowed when all three roommates streamed lectures."),
        (4, "Meal costs were predictable, which helped with my internship budget."),
        (5, "The early breakfast slot worked well on days I took the first metro."),
    ],
    "Fern Terrace": [
        (4, "The packed lunch travelled well on my Electronic City shuttle."),
        (3, "My roommate and I had to plan laundry around the busiest evening slot."),
        (5, "Regional dinner nights were a welcome change from canteen food."),
        (2, "I could hear the dining area from my bed during the second dinner sitting."),
        (4, "A double room gave me enough desk space for my electronics kit."),
        (3, "The packed lunch was handy, although the portions varied through the week."),
        (5, "The manager kept our room together when my roommate extended her stay."),
        (4, "Wi-Fi reached the terrace seating, so I could revise there before dinner."),
    ],
}


def extend_catalogue_feedback(db, owner):
    for name, notes in ADDITIONAL_FEEDBACK.items():
        pg = db.execute("select id,deposit,locality from pgs where owner=? and demo=1 and name=?",
                        (owner,name)).fetchone()
        for index, (stars, body) in enumerate(notes):
            # Use the recorded stay rating as the baseline for category ratings.
            # The remaining fields describe this fictional deposit and stay.
            delayed = stars <= 2
            db.execute("""insert into preview_feedback(pg,source,body,overall,cleanliness,management,
                taste,hygiene,variety,meal_quality,security,cctv,neighborhood,curfew,amount,refund,
                dispute,experience,resident_context,created) values(?,'sample',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (pg["id"],body,stars,stars,stars,stars,min(5,stars+1),max(1,stars-1),stars,
                 min(5,stars+1),stars,stars,stars,pg["deposit"],"Delayed" if delayed else "Returned",
                 int(delayed),"The refund needed a follow-up." if delayed else "The listed deposit was returned.",
                 pg["locality"]+" stay",(date.today()-timedelta(days=15+index*9)).isoformat()))
