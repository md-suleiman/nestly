"""Read-only portfolio. Never create owners, resident identities or public PG rows."""
from datetime import date, timedelta
from functools import lru_cache

from model import COORDS, FOOD, SAFETY, aggregate
from portfolio_reviews import REVIEWS

BASE = 900000
SHARING = {1: "Single", 2: "Double", 3: "Triple", 4: "Four or more"}

# Stable id, title, locality, street, coordinates, audience, base rent, deposit,
# joining fee, primary and alternate capacity, album, services and house details.
LISTINGS = (
    (1, "Aster House", "Koramangala", "13 Garden Lane", 12.9352, 77.6245,
     "Women", 9500, 19000, 500, 2, 1, "room3 update1 30096344",
     "Wi-Fi,Meals,Laundry,Housekeeping,CCTV,Power backup",
     "Furnished twin rooms with individual study desks and a communal dining space off the main road.",
     "Three meals daily with vegetarian options.", "Staffed entrance and CCTV in common areas.", "Use headphones in the study room after 9 pm."),
    (2, "The Maple Residence", "Whitefield", "14 Garden Lane", 12.9698, 77.75,
     "All genders", 11500, 23000, 750, 1, 1, "35618225 update4 34968154",
     "Wi-Fi,Meals,Laundry,Housekeeping,CCTV,Power backup,Parking",
     "Private rooms for late schedules with a shared kitchenette, a reading lounge and space for scooters.",
     "Three meals, with a vegetarian counter and self-service pantry.", "Reception desk and cameras at both entrances.", "Label food in the shared fridge. Register vehicles on arrival."),
    (3, "Olive Grove PG", "Electronic City", "15 Garden Lane", 12.8452, 77.6602,
     "Men", 8200, 16400, 300, 3, 2, "room4 6180740 5147366",
     "Wi-Fi,Meals,Laundry,Housekeeping,CCTV",
     "Compact shared rooms for Phase I commuters. A separate study area stays open after dinner.",
     "Vegetarian and non-vegetarian menus rotate through the week.", "Staffed gate and corridor cameras.", "Keep calls outside the study area."),
    (4, "Campus Corner", "Peenya", "16 Garden Lane", 13.0285, 77.5197,
     "All genders", 6800, 13600, 0, 3, 2, "room5 17154532 13120918",
     "Wi-Fi,Meals,Laundry,Housekeeping,CCTV,Power backup",
     "A short walk from the bus stop, with shared desks, a ground-floor lounge and early breakfast.",
     "Breakfast from 6 am, lunch and a vegetarian dinner.", "Visitor register and CCTV in common areas.", "No visitors on the sleeping floors."),
    (5, "Cedar House", "Yeshwanthpur", "17 Garden Lane", 13.025, 77.538,
     "Women", 8900, 17800, 400, 1, 1, "35419458 6899357 20200756",
     "Wi-Fi,Meals,Laundry,Housekeeping,CCTV,Power backup,Parking",
     "Window desks, a quiet reading room and two-wheeler parking near the station.",
     "Three meals including a packed lunch on weekdays.", "Front desk and monitored parking entrance.", "Quiet hours from 10 pm to 7 am."),
    (6, "Juniper Courtyard", "Koramangala", "Garden Road", 12.924, 77.638,
     "All genders", 12800, 19000, 650, 1, 1, "4682137 30871307 update2",
     "Wi-Fi,Laundry,Housekeeping,Meals",
     "Single occupancy with an open courtyard for breakfast, a common lounge and weekday laundry pickup.",
     "Breakfast and dinner in the courtyard dining room.", "Controlled entry and staffed reception.", "Leave the courtyard clear after 10 pm."),
    (7, "Brook Lane Studios", "Whitefield", "Garden Road", 12.981, 77.738,
     "Women", 16200, 24000, 900, 1, 1, "7546279 7587744 5147364",
     "Wi-Fi,Power backup,Parking,Laundry",
     "Self-contained studios with a kitchenette, backup power for the desk and reserved scooter parking.",
     "Kitchenettes for self-catering.", "Controlled entry and a staffed reception.", "Use induction hobs only. Overnight guests are not permitted."),
    (8, "Metro Study House", "Yeshwanthpur", "Garden Road", 13.035, 77.545,
     "Men", 7400, 8500, 250, 3, 2, "room2 6980997 11213210",
     "Wi-Fi,Meals,CCTV,Laundry",
     "Simple rooms near the metro, individual desks and a library for group assignments.",
     "Early breakfast and vegetarian dinner.", "Staff at reception and CCTV by the lift.", "Reserve library tables for group work."),
    (9, "Fern Terrace", "Electronic City", "Garden Road", 12.849, 77.673,
     "All genders", 10200, 12000, 350, 2, 1, "26859040 16436954 update5",
     "Wi-Fi,Laundry,Meals",
     "Bright doubles with a shared terrace, a dining hall and lunch boxes for long days on campus.",
     "Rotating regional dinner menu and packed lunches.", "Access cards and a staffed reception.", "Order packed lunches by 9 pm the evening before."),
    (10, "Sampige House", "Rajajinagar", "21 West Cross", 12.992, 77.552,
     "Women", 8650, 10500, 200, 2, 1, "20200292 6758351 7533929",
     "Wi-Fi,Meals,Laundry,Housekeeping,CCTV",
     "Light-filled twin rooms above a small dining hall between the market and metro.",
     "Vegetarian breakfast, curd rice at lunch and a full dinner.", "Gate cameras and a live-in warden.", "Visitors can meet in the dining hall until 8 pm."),
    (11, "Lakeview Nook", "HSR Layout", "44 Sector 2", 12.908, 77.646,
     "All genders", 13800, 18000, 600, 1, 1, "20725943 11076074 19916725",
     "Wi-Fi,Power backup,Laundry,Housekeeping,Parking",
     "A small row of private rooms off the cycle route. Each has a work desk and access to a shared kitchen.",
     "Self-catering with a shared oven and two refrigerators.", "Keypad entry and night watch.", "Keep bicycles in the covered stand. Clean the hob after use."),
    (12, "Copper Leaf", "Indiranagar", "32 Seventh Cross", 12.974, 77.641,
     "All genders", 14750, 24500, 800, 2, 1, "11671086 6758773 12870169",
     "Wi-Fi,Meals,Power backup,Gym,CCTV,Housekeeping",
     "A pair of low-rise wings with air-conditioned rooms, a communal kitchen and a compact gym.",
     "South Indian breakfast and evening tea. Shared hob for dinner.", "Video intercom and monitored gates.", "Gym hours are 6 am to 9 pm. No parties."),
    (13, "Bridgeway Rooms", "Marathahalli", "8 Brook Cross", 12.959, 77.699,
     "Men", 9250, 11500, 450, 2, 1, "29000012 6934240 6436774",
     "Wi-Fi,Laundry,Meals,Power backup,Parking",
     "Twin beds, generous wardrobes and separate study nooks just off the Outer Ring Road shuttle route.",
     "Early tea, breakfast and dinner held for late shifts on request.", "Round-the-clock guard and key fobs.", "Notify reception about late shifts in advance."),
    (14, "Paper Kite Hostel", "Mathikere", "6 Library Lane", 13.034, 77.563,
     "Women", 5750, 6000, 150, 4, 3, "5137981 36894979 4700415",
     "Wi-Fi,Meals,Laundry,CCTV",
     "Budget bunks with curtains and individual lockers. A small mess and laundry share the ground floor.",
     "Vegetarian thali for lunch and dinner. Tea from 7 am.", "Warden on site and cameras by the stairs.", "Lights out at 11 pm. Desk lamps are welcome."),
    (15, "Mango Tree Rooms", "Jayanagar", "27 Rose Street", 12.93, 77.586,
     "All genders", 11900, 15500, 0, 1, 1, "13871332 16889725 15591111",
     "Wi-Fi,Meals,Housekeeping,Parking,Power backup",
     "Quiet single rooms with timber furniture, street-facing windows and a sunny shared landing.",
     "Home-style breakfast and dinner. Optional Sunday brunch.", "Night guard and individual room keys.", "Remove footwear at the entrance. Quiet after 10 pm."),
)
PHOTOS = {f"{name}.jpg" for row in LISTINGS for name in row[12].split()}
# Locality centres are independent of individual addresses and listing order.
AREAS = {**COORDS, "Rajajinagar": (12.992,77.552), "HSR Layout": (12.908,77.646),
         "Indiranagar": (12.974,77.641), "Marathahalli": (12.959,77.699),
         "Mathikere": (13.034,77.563), "Jayanagar": (12.93,77.586)}
PUBLICATION = date(2026, 12, 16)
PHOTO_REVIEW = {1: 1, 2: 3, 3: 0, 4: 5, 5: 4, 6: 0, 7: 2, 8: 1,
                9: 6, 10: 0, 11: 3, 12: 1, 13: 5, 14: 4, 15: 2}


def feedback(key, deposit):
    for name, created, stars, clean, management, food, safety, refund, dispute, note, body in REVIEWS[key]:
        yield dict(zip(SAFETY, safety), **dict(zip(FOOD, food or ())),
                   name=name, created=created, overall=stars, cleanliness=clean, management=management,
                   body=body, refund=refund, dispute=dispute, experience=note,
                   amount=deposit, source="portfolio",
                   residency_status="current" if refund=="Still resident" else "previously")


@lru_cache(maxsize=1)
def homes(day):
    """Cache only immutable inputs to offer selection. Re-evaluate recency daily."""
    result = {}
    for (key, name, locality, address, lat, lon, gender, rent, deposit, fees, capacity,
         alternative, album, facilities, description, food, safety, rules) in LISTINGS:
        pid = BASE + key
        row = dict(id=pid, name=name, locality=locality, city="Bengaluru" if key%2 else "Bangalore",
                   address=address, lat=lat, lon=lon, gender=gender, rent=rent, deposit=deposit,
                   joining_fee=fees, sizes=(capacity, alternative), sharing=SHARING[capacity],
                   facilities=facilities, description=description, food=food, safety=safety, rules=rules,
                   demo=1, portfolio=True, self_catering=key in (7,11), owner=None, status="approved", featured=key in (1, 7, 13))
        photos = [dict(path=f"/static/images/{file}.jpg", is_cover=i==0, source="owner",
                       created=(PUBLICATION-timedelta(days=key*2+i)).isoformat())
                  for i,file in enumerate(album.split())]
        notes = list(feedback(key, deposit))
        # The final image belongs only to the fictional feedback collection.
        update = dict(photos.pop(), source="portfolio")
        notes[PHOTO_REVIEW[key]]["photo"] = update
        result[pid] = aggregate(row, dict(reviews=[], photos=photos, sample_reviews=notes,
                                          sample_photos=[update]))
    return result
