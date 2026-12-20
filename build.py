"""Prepare CDN assets and apply production migrations with a transaction lock."""
import os
import shutil
import re
from pathlib import Path

from portfolio_data import PHOTOS

published = PHOTOS if os.getenv("NESTLY_PORTFOLIO","1")=="1" else set()
root = Path(__file__).resolve().parent
def public_assets(path, names):
    if Path(path).name=="images":
        return [n for n in names if n!="hero.jpg" and n not in published]
    return []

# The Vercel build runs on a disposable checkout. Stamp the three nested CSS
# URLs too, so the font and hero preloads share the same URL as the stylesheet.
revision = os.getenv("VERCEL_GIT_COMMIT_SHA", "")[:12]
if os.getenv("VERCEL") == "1" and re.fullmatch("[0-9a-f]{12}", revision):
    style = root / "static" / "style.css"
    css = style.read_text(encoding="utf8")
    css = re.sub(r'url\("(/static/[^"?]+)(?:\?v=[a-f0-9]+)?"\)',
                 lambda m: f'url("{m[1]}?v={revision}")', css)
    style.write_text(css, encoding="utf8")

shutil.copytree(root/"static", root/"public"/"static", dirs_exist_ok=True, ignore=public_assets)
if os.getenv("VERCEL_ENV")=="production":
    from postgres import migrate
    migrate()
print("Nestly build completed.")
