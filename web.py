"""Request helpers shared by the catalogue and accommodation routes."""

import io
import uuid
import warnings
from functools import wraps

from flask import abort, flash, g, redirect, render_template, request, url_for
from PIL import Image, ImageOps, UnidentifiedImageError


def rupees(amount):
    """Format whole rupees using Indian digit groups for UI and statements."""
    digits = str(abs(int(amount)))
    groups = [digits[-3:]]
    rest = digits[:-3]
    while rest:
        groups.append(rest[-2:])
        rest = rest[:-2]
    return ("-" if int(amount) < 0 else "") + ",".join(reversed(groups))


def rows(sql, *args):
    return g.db.execute(sql, args).fetchall()


def one(sql, *args):
    return g.db.execute(sql, args).fetchone()


def run(sql, *args):
    return g.db.execute(sql, args)


def insert_id(sql, *args):
    return run(sql + " returning id", *args).fetchone()["id"]


def view(name, **kw):
    return render_template(name + ".html", **kw)


def done(endpoint, message, **kw):
    g.db.commit()
    flash(message)
    return redirect(url_for(endpoint, **kw))


def role(*roles):
    def decorate(f):
        @wraps(f)
        def inner(*a, **kw):
            if not g.user:
                return redirect(url_for("login"))
            if roles and g.user["role"] not in roles:
                abort(403)
            return f(*a, **kw)

        return inner

    return decorate


def field(k, limit=160):
    s = request.form.get(k, "").strip()
    if not s or len(s) > limit:
        abort(400, "Enter a valid " + k.replace("_", " ") + ".")
    return s


def number(k, low, high):
    try:
        n = int(request.form.get(k, ""))
    except ValueError:
        abort(400, "Enter a number for " + k + ".")
    if not low <= n <= high:
        abort(400, "Check the range for " + k + ".")
    return n


def save_image(folder, required=True, upload=None):
    f = upload if upload is not None else request.files.get("image")
    if not f or not f.filename:
        if required:
            abort(400, "Choose a JPEG, PNG or WebP image.")
        return None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(f.stream) as im:
                if (
                    im.format not in ("JPEG", "PNG", "WEBP")
                    or im.width * im.height > 16000000
                ):
                    abort(400, "Use a JPEG, PNG or WebP under 16 megapixels.")
                im.load()
                pic = ImageOps.exif_transpose(im).convert("RGB")
                pic.thumbnail((1800, 1800))
                name = uuid.uuid4().hex + ".jpg"
                payload = io.BytesIO()
                pic.save(payload, "JPEG", quality=85)
                run(
                    "insert into uploads(name,category,content) values(?,?,?)",
                    name,
                    folder,
                    payload.getvalue(),
                )
                return name
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        abort(400, "Invalid or oversized image.")
