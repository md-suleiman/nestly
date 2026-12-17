"""One availability calculation for search, comparison, room selection and management."""

from datetime import datetime, timedelta, timezone
import time

from flask import abort, g
from preview_data import shared_account
from catalogue import example, simulated_room
from web import rows, one

IST = timezone(timedelta(hours=5, minutes=30))


def today():
    return datetime.now(IST).date().isoformat()


def timestamp(epoch):
    return datetime.fromtimestamp(epoch, IST).strftime("%d %b %Y, %H:%M IST")


def property_for(pid, *, manage=False):
    p = one(
        """select p.*,u.active,u.demo owner_fixture from pgs p join users u on u.id=p.owner
               where p.id=?""",
        pid,
    )
    user = g.user
    if p and not g.get("fixtures") and (p["demo"] or p["owner_fixture"]):
        abort(404)
    if p and example(p) and not manage:
        return p
    if not p or not p["active"]:
        abort(404)
    if manage and (p["owner"] != user["id"] or bool(p["demo"]) != shared_account(user)):
        abort(404)
    if p["demo"]:
        if p["status"] != "workspace" or not shared_account(user):
            abort(404)
    elif not manage and p["status"] != "approved":
        abort(404)
    return p


def room_data(pid=None, photos=False):
    """Group the live bed join once per catalogue request, including future openings."""
    where = " where r.pg=?" if pid is not None else ""
    if not g.get("fixtures"):
        where += (" and " if where else " where ")+"exists (select 1 from pgs pg where pg.id=r.pg and pg.demo=0)"
    args = (pid,) if pid is not None else ()
    units = {}
    homes = {}
    for row in rows(
        """select r.*,b.id bed,b.label,b.state,b.available_from,
                k.id held,k.checked_in from rooms r join beds b on b.room=r.id
                left join bookings k on k.bed=b.id and k.status in ('pending','accepted','confirmed')
                and (k.expires is null or k.expires>?)"""
        + where
        + " order by r.rent,r.deposit+r.fees,r.id,b.id",
        int(time.time()),
        *args
    ):
        rid = row["id"]
        if rid not in units:
            room = units[rid] = dict(
                row,
                beds=[],
                photos=[],
                open=0,
                total=row["rent"] + row["deposit"] + row["fees"],
            )
            homes.setdefault(row["pg"], []).append(room)
        room = units[rid]
        state = (
            ("occupied" if row["checked_in"] else "reserved")
            if row["held"]
            else row["state"]
        )
        room["beds"].append(
            dict(
                id=row["bed"],
                label=row["label"],
                state=state,
                held=row["held"],
                available_from=row["available_from"],
            )
        )
        room["open"] += int(state == "available")
        room["sharing"] = {1: "Single", 2: "Double", 3: "Triple"}.get(
            len(room["beds"]), "Four or more"
        )
    if photos and pid is not None:
        for ph in rows(
            """select rp.room,ph.path,ph.caption from room_photos rp
                    join photos ph on ph.id=rp.photo where ph.pg=? and ph.status='published'""",
            pid,
        ):
            if ph["room"] in units:
                units[ph["room"]]["photos"].append(ph)
    return homes


def offer(p, rooms, sharing="", facilities=(), move_in="", budget=None, order="price"):
    """Choose one matching unit. Never combine one room's price with another's amenities."""
    p['units']=rooms
    if example(p) and not p.get('portfolio'):
        unit=simulated_room(p)
        p.update(simulated=True, managed=False, fees=0, bookable=False, sharing=unit["sharing"],
                 initial=unit["total"], rooms=int(bool(unit["open"])), free_beds=unit["open"],
                 trial=unit["current"], types=unit["sharing"], next_date=today())
        return ((not sharing or sharing==unit["sharing"]) and set(facilities)<=set(p["amenities"])
                and (not move_in or bool(unit["open"])))
    p.update(managed=bool(rooms),fees=0,bookable=False,initial=p["rent"]+p["deposit"])
    if not rooms:
        return (
            (not sharing or p["sharing"] == sharing)
            and not move_in
            and set(facilities) <= set(p["amenities"])
        )
    matches = []
    dates = [max(today(), b["available_from"]) for r in rooms for b in r["beds"] if b["state"]=="available"]
    p["first_opening"] = min(dates, default=None)
    for room in rooms:
        room["matching_beds"] = 0
        if budget is not None and room["rent"] > budget:
            continue
        if sharing and room["sharing"] != sharing:
            continue
        extras = room["facilities"].split(",") if room["facilities"] else []
        if not set(facilities) <= set(p["amenities"] + extras):
            continue
        openings = [
            b
            for b in room["beds"]
            if b["state"] == "available"
            and (not move_in or b["available_from"] <= move_in)
        ]
        room["matching_beds"] = len(openings)
        if openings:
            matches.append((room, openings, extras))
    p["occupied"]=sum(b["state"]=="occupied" for r in rooms for b in r["beds"])
    p["capacity"]=sum(len(r["beds"]) for r in rooms)
    p["rooms"] = len(matches)
    p["free_beds"] = sum(len(entry[1]) for entry in matches)
    p["types"] = ", ".join(dict.fromkeys(r["sharing"] for r,_,_ in matches))
    if matches:
        def price_key(match):
            room = match[0]
            if order == "initial":
                return room["total"], room["rent"], room["id"]
            return (-room["rent"] if order=="price_desc" else room["rent"]), room["total"], room["id"]
        preferred = p.get("preferred_room")
        selected = next((m for m in matches if m[0]["id"]==preferred), None)
        p["changed_offer"] = bool(preferred and not selected)
        unit, beds, extras = selected or min(matches,key=price_key)
        p.update(
            offer_id=unit["id"],
            selected_unit=unit,
            selected_beds=len(beds),
            rent=unit["rent"],
            deposit=unit["deposit"],
            fees=unit["fees"],
            initial=unit["total"],
            sharing=unit["sharing"],
            bookable=True,
            amenities=list(dict.fromkeys(p["amenities"] + extras)),
            next_date=min(b["available_from"] for b in beds),
        )
        return True
    return not (sharing or facilities or move_in or budget is not None)


def listing_offers(properties, preferred=None, keep_unavailable=False, constraints=None, **filters):
    if g.get("portfolio") and all(p.get("portfolio") for p in properties):
        from portfolio import units
        grouped = {p["id"]: units(p) for p in properties}
    else:
        grouped = room_data()
    if preferred:
        for p in properties:
            p["preferred_room"]=preferred.get(str(p["id"]))
    results = []
    for p in properties:
        limits = (constraints or {}).get(str(p["id"]), {})
        fits = offer(p, grouped.get(p["id"], []), **filters, **limits)
        if fits or keep_unavailable:
            p["outside_filters"] = not fits and bool(limits)
            results.append(p)
    return results
