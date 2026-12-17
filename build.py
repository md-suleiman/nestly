"""Prepare CDN assets and apply production migrations with a transaction lock."""
import os
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent
def public_assets(path, names):
    if Path(path).name=="images":
        return [n for n in names if n!="hero.jpg"]
    return []

shutil.copytree(root/"static", root/"public"/"static", dirs_exist_ok=True, ignore=public_assets)
if os.getenv("VERCEL_ENV")=="production":
    from postgres import migrate
    migrate()
print("Nestly build completed.")
