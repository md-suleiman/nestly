"""Read-only portfolio. Never create owners, resident identities or public PG rows."""
from datetime import date, timedelta
from functools import lru_cache

from model import FOOD, SAFETY, aggregate
from preview_data import FEEDBACK, ADDITIONAL_FEEDBACK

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
     "All genders", 11500, 23000, 750, 1, 1, "31944373 update4 34968154",
     "Wi-Fi,Meals,Laundry,Housekeeping,CCTV,Power backup,Parking",
     "Private rooms for late schedules with a shared kitchenette, a reading lounge and space for scooters.",
     "Three meals, with a vegetarian counter and self-service pantry.", "Reception desk and cameras at both entrances.", "Label food in the shared fridge. Register vehicles on arrival."),
    (3, "Olive Grove PG", "Electronic City", "15 Garden Lane", 12.8452, 77.6602,
     "Men", 8200, 16400, 300, 3, 2, "room4 34316837 5147366",
     "Wi-Fi,Meals,Laundry,Housekeeping,CCTV",
     "Compact shared rooms for Phase I commuters. A separate study area stays open after dinner.",
     "Vegetarian and non-vegetarian menus rotate through the week.", "Staffed gate and corridor cameras.", "Keep calls outside the study area."),
    (4, "Campus Corner", "Peenya", "16 Garden Lane", 13.0285, 77.5197,
     "All genders", 6800, 13600, 0, 3, 2, "room5 6549865 13120918",
     "Wi-Fi,Meals,Laundry,Housekeeping,CCTV,Power backup",
     "A short walk from the bus stop, with shared desks, a ground-floor lounge and early breakfast.",
     "Breakfast from 6 am, lunch and a vegetarian dinner.", "Visitor register and CCTV in common areas.", "No visitors on the sleeping floors."),
    (5, "Cedar House", "Yeshwanthpur", "17 Garden Lane", 13.025, 77.538,
     "Women", 8900, 17800, 400, 1, 1, "35419458 35545651 20200756",
     "Wi-Fi,Meals,Laundry,Housekeeping,CCTV,Power backup,Parking",
     "Window desks, a quiet reading room and two-wheeler parking near the station.",
     "Three meals including a packed lunch on weekdays.", "Front desk and monitored parking entrance.", "Quiet hours from 10 pm to 7 am."),
    (6, "Juniper Courtyard", "Koramangala", "Garden Road", 12.924, 77.638,
     "All genders", 12800, 19000, 650, 1, 1, "4682137 30871307 update2",
     "Wi-Fi,Laundry,Housekeeping,Meals",
     "Single occupancy with an open courtyard for breakfast, a common lounge and weekday laundry pickup.",
     "Breakfast and dinner in the courtyard dining room.", "Controlled entry and staffed reception.", "Leave the courtyard clear after 10 pm."),
    (7, "Brook Lane Studios", "Whitefield", "Garden Road", 12.981, 77.738,
     "Women", 16200, 24000, 900, 1, 1, "31976026 7587744 5147364",
     "Wi-Fi,Power backup,Parking,Laundry",
     "Self-contained studios with a kitchenette, backup power for the desk and reserved scooter parking.",
     "Kitchenettes for self-catering.", "Controlled entry and a staffed reception.", "Use induction hobs only. Overnight guests are not permitted."),
    (8, "Metro Study House", "Yeshwanthpur", "Garden Road", 13.035, 77.545,
     "Men", 7400, 8500, 250, 3, 2, "update3 6980997 11213210",
     "Wi-Fi,Meals,CCTV,Laundry",
     "Simple rooms near the metro, individual desks and a library for group assignments.",
     "Early breakfast and vegetarian dinner.", "Staff at reception and CCTV by the lift.", "Reserve library tables for group work."),
    (9, "Fern Terrace", "Electronic City", "Garden Road", 12.849, 77.673,
     "All genders", 10200, 12000, 350, 2, 1, "room7 17154532 update5",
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
AREAS = {row[2]: row[4:6] for row in LISTINGS}

# Additional editorial feedback. One line per stay, with the overall rating first.
NOTES = {
    1: """4 I cycle to 5th Block for tuition. The lane is a bit dark on the way back but the guard waits by the door.
5 My roommate had a morning batch and I had evening classes. Having two proper desks meant we rarely got in each other’s way.
3 The router near the stairs drops out on video calls. Switched to the dining room for my interviews.
4 They kept dinner aside twice when my lab finished after nine. Really appreciated that.
2 Our cupboard lock took three reminders to fix and the laundry lost one of my towels.
5 The poha and coconut chutney on Fridays were my favourite. They also pack breakfast if you tell them the night before.
4 Hot water even at six in the morning. Bring a clothes stand if you wash things yourself.""",
    2: """4 I could get to the metro by feeder bus without crossing the big junction. The last bus back was inconvenient.
3 Two plug points near my bed but neither next to the table. An extension cord sorted it.
5 I booked a single for entrance prep. The lounge was usually empty in the afternoon and the desk chair was comfortable enough for a full mock test.
4 The manager arranged a shelf for my pressure cooker. Would have liked another sink in the pantry.
2 The parking ramp flooded twice in the rains and my scooter had to stay out for the night.
4 The rice gets over early on Sundays. On weekdays I could choose between chapatis and rice.""",
    3: """3 Wi-Fi was fine in the study room, patchy on the top bunk.
5 Got a place on the same floor as two classmates. The staff helped us move our boxes upstairs after the bus arrived late.
2 We ran short of water on three mornings during exams. The tanker arrived around ten which was too late for my first paper.
4 The mess started serving eggs again after a few of us asked. The walk to Phase I is manageable before traffic picks up.""",
    4: """4 I spent less on autos because the college bus picks up just down the road.
2 We had to take turns to dry clothes inside during the rains. Three people in that room felt cramped.
5 Even during the power cuts before finals I could charge my laptop in the lounge. The caretaker kept it open a little later for us.""",
    5: """4 I kept my scooter here for eight months. Never had trouble getting it out for early classes.
3 Good food most days except for the packed lunch. I started carrying my own box so the dal wouldn’t leak.
5 I moved in a week before term. The warden helped me find a tailor and a place to print notes nearby.
4 The washroom on our floor got a new geyser in August and the queues disappeared.
5 The reading room is the reason I renewed. Not having to pack up my books every time someone needed the dining table made a surprising difference.""",
    6: """4 My window faced the courtyard so I woke up with the breakfast crowd. Nice place to sit with friends though.
5 I worked nights during my internship. Housekeeping came after lunch instead of waking me up.
3 Great dosas, but I wish they served lunch on weekends too.
4 Entry works late if you let reception know. Our cab from the airport reached well past midnight.
5 The upstairs lounge was quiet enough to record my portfolio presentation in one take.
4 A little expensive for a student, but walking to the design studio saved me two auto rides a day.""",
    7: """4 The induction plate and a shelf for spices were enough for one person. I brought my own utensils.
3 The window in my studio faced a wall. Ask for an upper floor if daylight matters.""",
    8: """3 Worth it for the metro. Not much space between the beds to keep a big suitcase.""",
    9: """4 Fresh air on the terrace after a day in the lab was exactly what I needed.""",
    10: """5 My roommate and I could walk to the Rajajinagar platform in time for the first train. The warden packed idlis for the ride.
4 Two separate cupboards and enough space between beds for a yoga mat.
3 The market road gets noisy around seven. I had better luck studying after dinner.
4 I liked that the cook made a small batch without onions for a few of us.
2 Water pressure on the second floor was poor until the motor was replaced. Took most of a month.
4 Clean sheets on arrival and the bathroom was freshly scrubbed. Bring your own bucket.
5 We could leave our helmets downstairs and pick them up after class. Very patient staff.
3 Curd rice every day got boring. I ate near the market most afternoons.
4 Wi-Fi held up during my coding round. The power went for five minutes but the router stayed on.""",
    11: """5 My laptop and drawing tablet fit side by side. I practically lived at that desk during submissions.
4 Cycling to Sector 5 is easy from here. The bike stand is covered but gets crowded after eight.
4 Sharing the oven was easier than expected. People write their cooking times on the fridge.
3 One washer for our whole row meant doing laundry before breakfast or waiting until Sunday.
5 I could come back from late rehearsals without calling someone to open the gate.
2 I had to follow up for the spare key when the keypad battery died. Waited nearly an hour outside.
4 The cleaner leaves the kitchen spotless in the morning. By dinner the sink fills up again.
5 The backup ran both my monitor and the fan through a two-hour outage.
4 Good place if you cook. I split groceries with the person next door and barely ordered in.
4 My room ran warm in April but the cross breeze after sunset helped.""",
    12: """4 It’s a busy area but the rear wing is quiet. I slept through most of the weekend traffic.
5 The air conditioner made a huge difference in May when both of us were studying in the room all day.
3 Gym is a treadmill, a bench and a few dumbbells. Fine for a quick workout between lectures.
4 They serve tea just as I get back from class. No dinner here, so budget for groceries.
2 We reported a drip from the AC on Monday. A technician finally came on Saturday.
5 Both beds had reading lights. My roommate could sleep while I finished my thesis.
4 Nice to have a visitor intercom instead of walking down each time a delivery comes.
4 The caretaker fixed the loose bolt on my cupboard the same evening.""",
    13: """3 Close to my shuttle stop but crossing the service road takes patience.
4 I finish practicals after the mess closes. They kept two rotis and sabzi aside whenever I called.
5 Both wardrobes have keys and a shelf high enough for a trekking bag.
2 Wi-Fi barely reached the corner desk. The technician moved the repeater after two weeks.
4 The guard recognised my late cab and opened the gate before I reached it. Felt safe getting in.
3 Parking is fine for bikes. Cars block the entrance on rainy evenings.
4 Fluffy idlis and good filter coffee. Dinner portions could be bigger.
5 A new mattress was ready when I moved in and the water heater worked every day.
3 Our desk is next to the passage so phone calls carry. Earphones helped.
4 Shared a room with my project partner. Being able to walk to the pickup point saved us a lot of time.
4 Laundry came back folded the next day except on public holidays.
3 Morning traffic is loud with the windows open. Pick a room facing away from the bridge.""",
    14: """4 The curtains on the bunks give us some privacy even with four sharing.
3 I needed a small lock for my cupboard. There’s a stationery shop at the end of the lane that sells them.
4 The thali is simple but you can ask for more rice without paying extra.
2 Both washers were in use every evening and one stopped draining during internals.
5 My college library is a short walk away so I could stay till closing and still make dinner.
3 Top bunk gets warm in summer. A clip fan helped me sleep.
4 The warden keeps a spare desk lamp downstairs. Borrowed it for my last two papers.
3 Good rent for Mathikere. Storage is tight if you bring more than one trolley.
4 Clean bathrooms when I left for morning rounds. There was a queue by eight.
5 I arrived alone with two bags. The girls on my floor helped me settle in and showed me the cheapest way to get to campus.""",
    15: """5 Sunlight in the mornings, a wide windowsill for plants and enough cupboard space for all my books.
4 I could walk to the fourth block market after class. The lane itself is peaceful.
4 The cook remembered I don’t take sugar. Small thing but it made breakfast feel like home.
3 Rain came in through the wooden window frame. They sealed it the next time I was at college.
5 I spent Sundays reading on the landing with a cup of tea. The brunch was worth staying in for.
4 Room keys are individual and the guard checks visitors even on weekends.
3 My phone signal is weak indoors. Calls over Wi-Fi are fine most nights.
5 The manager showed me the electricity meter reading on arrival and again when I left.
4 Easy scooter parking. The walk from the bus stop is a bit long with luggage.""",
}

FIRST = ("Aditi Rohan Meera Karthik Nisha Dev Priya Rahul Shreya Vikram Neha Arjun "
         "Vivek Sana Ishaan Jyoti Riya Kabir Abhinav Tanvi Ananya Harish Kavya Aman "
         "Anjali Nikhil Keerthi Tejas Nandini Faiz Pooja Aditya Isha Roshan Sanya "
         "Dhruv Krithika Zoya Sneha Aravind Deepa Suraj Akhil Sahana Ashwin").split()
NAMES = {
    "Men": "Rohan Karthik Dev Rahul Vikram Arjun Vivek Ishaan Kabir Abhinav Harish Aman Nikhil Tejas Faiz Aditya Roshan Dhruv Aravind Suraj Akhil Ashwin".split(),
    "Women": "Aditi Meera Nisha Priya Shreya Neha Sana Jyoti Riya Tanvi Ananya Kavya Anjali Keerthi Nandini Pooja Isha Sanya Krithika Zoya Sneha Deepa Sahana".split(),
    "All genders": FIRST,
}
LAST = "Rao Kumar Nair Iyer Das Kulkarni Reddy Jain Patil Menon Shah Hegde Shetty Gupta Sharma Pillai Sinha Roy Naidu".split()
FIELDS = ("overall", "cleanliness", "management", *FOOD, *SAFETY)
PUBLICATION = date(2026, 12, 16)


def feedback(key, name, deposit, gender):
    pool = NAMES[gender]
    entries = list(FEEDBACK.get(name, ()))
    additions = list(ADDITIONAL_FEEDBACK.get(name, ()))
    additions += [(int(line[0]), line[2:]) for line in NOTES[key].splitlines()]
    for i, (stars, body) in enumerate(additions):
        # Fixed editorial records, independent of visitors, traffic and promotion.
        ratings = [stars] + [min(5, max(1, stars + (key+i+2*j) % 3 - 1)) for j in range(10)]
        refund = "Delayed" if stars <= 2 else "Returned" if (key+i)%3 else "Still resident"
        entries.append((body, "", ratings, refund, int(stars == 2 and key%2 == 0), ""))
    for i, (body, _, ratings, refund, dispute, experience) in enumerate(entries):
        n = 13*key+i
        yield dict(zip(FIELDS, ratings),
                   name=f"{pool[n%len(pool)]} {LAST[n%len(LAST)]}",
                   created=(PUBLICATION-timedelta(days=key%6+i*(8+key%9))).isoformat(),
                   body=body, refund=refund, dispute=dispute, experience=experience,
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
                   demo=1, portfolio=True, owner=None, status="approved", featured=key in (1, 7, 13))
        photos = [dict(path=f"/static/images/{file}.jpg", is_cover=i==0, source="owner",
                       created=(PUBLICATION-timedelta(days=key*2+i)).isoformat())
                  for i,file in enumerate(album.split())]
        notes = list(feedback(key, name, deposit, gender))
        # The final image belongs only to the fictional feedback collection.
        update = dict(photos.pop(), source="portfolio")
        notes[2]["photo"] = update
        result[pid] = aggregate(row, dict(reviews=[], photos=photos, sample_reviews=notes,
                                          sample_photos=[update]))
    return result
