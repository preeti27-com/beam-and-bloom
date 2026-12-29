# Beam & Bloom

Coffee • Brownies • Waffles • Good Moments

A desktop café app in Python: animated menu, smart table booking, a live crowd indicator and an admin dashboard.
Built with CustomTkinter, Tkinter Canvas, Pillow and SQLite.

## Run it

You need Python 3.10 or newer. In PowerShell, inside this folder:

```powershell
python -m pip install -r requirements.txt
python main.py
```

If Windows answers "Python was not found", use the full path instead:

```powershell
& "$env:LOCALAPPDATA\Python\bin\python.exe" -m pip install -r requirements.txt
& "$env:LOCALAPPDATA\Python\bin\python.exe" main.py
```

The database `beam_and_bloom.db` is created on the first start, with the menu, tables and offers already in it.
Delete that file to start again from zero.

## Staff dashboard

Click **Staff** at the top right. The first time, you choose the owner's username and password yourself; there is no
default password. Passwords are stored only as salted hashes, so a forgotten one can't be recovered.

## How the crowd indicator works

Nothing is random. `app/services/crowd.py` adds up:

- guests who are checked in and not yet checked out,
- the admin's manual head-count correction, which only lasts for the day it was made,
- seats held for bookings that are due now (30 minutes before the slot, until 20 minutes after it).

Below 45% is green, 45 to 79% orange, 80% and above red. A new café therefore starts at 0%.
The waiting time comes from how long guests usually stay (60 minutes until five visits are recorded).

## How double bookings are prevented

The booking service checks the table inside a transaction, and a unique index in SQLite refuses a second live booking for
the same table, date and slot. When a booking is cancelled, the first party on the waiting list that fits gets the table.

## Project structure

```
main.py                 starts the app
app/config.py           colours, opening hours, slots, crowd limits
app/data/               SQLite schema and starter data
app/services/           business logic: booking, crowd, menu, accounts, validation
app/anim/               animation engine: stages, layers, frames, drawing helpers
app/ui/                 customer screens, dialogs, floor plan
app/ui/admin/           admin sign-in and dashboard
assets/                 pre-rendered food frames and pictures
tools/                  the ray tracer that made the assets (not needed to run the app)
tests/                  python -m unittest discover tests
website/                showcase website for Vercel (set the root directory to `website`)
```

The website's download button uses `BeamAndBloom.exe` from the `download` branch. To build it again:
`pip install pyinstaller`, then `python tools/build_exe.py`. The .exe keeps its data in `%LOCALAPPDATA%\BeamAndBloom`.

## Easy things to change

- Opening hours, slots, colours, crowd limits: `app/config.py`
- Tables and starter menu: `app/data/seed.py` (before the first start), or the dashboard for the menu
- How the food looks: `tools/scene_shader.glsl`, then `python tools/render_assets.py` (needs `pip install moderngl numpy`)

## Good to know

- The three reviews you see at first are labelled samples. They disappear once three real reviews exist.
- Data lives on this computer. Customers on other devices can't book unless they use this app and database.
