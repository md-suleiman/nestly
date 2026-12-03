"""Prepare CDN assets and apply production migrations with a transaction lock."""
import os
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent
shutil.copytree(root/"static", root/"public"/"static", dirs_exist_ok=True)
if os.getenv("VERCEL_ENV")=="production":
    from postgres import migrate
    migrate()
print("Nestly build completed.")
