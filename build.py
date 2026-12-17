"""Prepare CDN assets and apply production migrations with a transaction lock."""
import os
import shutil
from pathlib import Path

from portfolio_data import PHOTOS

published = PHOTOS if os.getenv("NESTLY_PORTFOLIO","1")=="1" else set()
root = Path(__file__).resolve().parent
def public_assets(path, names):
    if Path(path).name=="images":
        return [n for n in names if n!="hero.jpg" and n not in published]
    return []

shutil.copytree(root/"static", root/"public"/"static", dirs_exist_ok=True, ignore=public_assets)
if os.getenv("VERCEL_ENV")=="production":
    from postgres import migrate
    migrate()
print("Nestly build completed.")
