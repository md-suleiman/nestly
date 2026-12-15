"""One availability calculation for search, comparison, room selection and management."""

from datetime import datetime, timedelta, timezone
import time

from flask import abort, g
from preview_data import shared_account
from web import rows, one

IST = timezone(timedelta(hours=5, minutes=30))


def today():
    return datetime.now(IST).date().isoformat()


def timestamp(epoch):
    return datetime.fromtimestamp(epoch, IST).strftime("%d %b %Y, %H:%M IST")


def property_for(pid, *, manage=False):
    p = one(
        """select p.*,u.active from pgs p join users u on u.id=p.owner
               where p.id=?""",
        pid,
    )
    user = g.user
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


def offer(p, rooms, sharing="", facilities=(), move_in=""):
    """Choose one matching unit. Never combine one room's price with another's amenities."""
    p.update(
        managed=bool(rooms), fees=0, bookable=False, initial=p["rent"] + p["deposit"]
    )
    if not rooms:
        return (
            (not sharing or p["sharing"] == sharing)
            and not move_in
            and set(facilities) <= set(p["amenities"])
        )
    matches = []
    for room in rooms:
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
        if openings:
            matches.append((room, openings, extras))
    p["rooms"] = len(matches)
    p["free_beds"] = sum(len(entry[1]) for entry in matches)
    p["types"] = ", ".join(dict.fromkeys(r["sharing"] for r in rooms))
    if matches:
        unit, beds, extras = matches[0]
        p.update(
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
    return not (sharing or facilities or move_in)


def listing_offers(properties, **filters):
    grouped = room_data()
    return [p for p in properties if offer(p, grouped.get(p["id"], []), **filters)]
