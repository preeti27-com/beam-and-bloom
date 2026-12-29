"""Every setting a beginner may want to change lives in this file."""
import os
import sys
from pathlib import Path

APP_NAME = "Beam & Bloom"
TAGLINE = "Coffee  •  Brownies  •  Waffles  •  Good Moments"

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
# The .exe unpacks into a temporary folder, so its database lives in the user's own app folder instead.
DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "BeamAndBloom" if getattr(sys, "frozen", False) else ROOT
# BEAM_BLOOM_DB lets the tests use a throw-away database file.
DB_PATH = Path(os.environ.get("BEAM_BLOOM_DB", DATA_DIR / "beam_and_bloom.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

CURRENCY = "₹"

# ---- café rules --------------------------------------------------------------
OPEN_TIME, CLOSE_TIME = "09:00", "22:30"
SLOTS = ["09:00", "10:30", "12:00", "13:30", "15:00", "16:30", "18:00", "19:30", "21:00"]
SLOT_MINUTES = 90
BOOKING_DAYS_AHEAD = 14
MAX_PARTY = 6
ARRIVAL_WINDOW = 30      # minutes before a slot when its seats start counting as "held"
NO_SHOW_GRACE = 20       # minutes after a slot when un-arrived seats are released
DEFAULT_STAY = 60        # minutes; replaced by the real average once 5 visits are recorded

# Crowd levels: below 45% green, below 80% orange, otherwise red
MODERATE_FROM, HIGH_FROM = 45, 80

# ---- palette -------------------------------------------------------------------
ESPRESSO = "#1C0F0A"
COCOA = "#2B1810"
MOCHA = "#3D251A"
BARK = "#5B3A29"
LATTE = "#8A6A53"
CREAM = "#F6ECDD"
FOAM = "#FFFAF2"
BEIGE = "#EADBC5"
SAND = "#D9C3A5"
CARAMEL = "#B8722C"
GOLD = "#E3AE62"
BERRY = "#B3322B"

GREEN, ORANGE, RED = "#5E9C52", "#E08A2B", "#C8412F"
LEVEL_COLORS = {"LOW": GREEN, "MODERATE": ORANGE, "HIGH": RED}

CATEGORIES = {"coffee": "Coffee", "brownie": "Brownies", "waffle": "Waffles"}
