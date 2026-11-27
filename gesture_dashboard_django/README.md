# Gesture Share — Touchless HCI

This replaces `gesture_dashboard.py` (Streamlit) with a Django web app.
Same analysis — total events, most-used gesture, action breakdown,
desktop vs presentation split, usage over time, volume/brightness trend,
raw log — but served as a normal website that auto-refreshes every 2
seconds, so it stays live while `gesture_control.py` / `presentation.py`
is running and writing to `gesture_log.csv`.

## 1. Install

```
pip install -r requirements.txt
```

## 2. Point it at your live log file

By default it looks for `gesture_log.csv` sitting right next to
`manage.py` (a copy of yours is already included so it works immediately).

For your real demo, `gesture_control.py` writes `gesture_log.csv` into
whatever folder you launch **it** from. Easiest options:

- **Simplest:** run `gesture_control.py` from inside this same
  `gesture_dashboard_django` folder, so both scripts share one
  `gesture_log.csv`.
- **Or:** set an environment variable before starting the server:
  - Windows CMD: `set GESTURE_LOG_PATH=C:\path\to\gesture_log.csv`
  - PowerShell: `$env:GESTURE_LOG_PATH="C:\path\to\gesture_log.csv"`

## 3. Run the live server

```
python manage.py runserver 0.0.0.0:8000
```

Then open `http://127.0.0.1:8000/` on the same machine, or
`http://<your-laptop-ip>:8000/` from any other device on the same wifi
(useful for showing it on a projector or letting a professor check it on
their own phone/laptop).

To find your IP on Windows: `ipconfig` → look for "IPv4 Address".

## 4. Run everything together for the demo

Open two terminals in this project folder:

```
# Terminal 1 — the gesture controller
python gesture_control.py

# Terminal 2 — the live dashboard
python manage.py runserver 0.0.0.0:8000
```

Gesture in front of the webcam, then flip to the browser tab — the
charts and table update automatically every 2 seconds with no refresh
needed.

## What changed vs. the Streamlit version

- `gesture_dashboard.py` (Streamlit script) → replaced by a proper
  Django project: `config/` (settings/urls) + `dashboard/` (the app).
- `dashboard/views.py` does the same pandas analysis the Streamlit
  script did (`value_counts`, `groupby("minute")`, numeric volume/
  brightness series) and returns it as JSON from `/api/data/`.
- `dashboard/templates/dashboard/index.html` is the page: metric cards,
  Chart.js charts, and the raw log table — all populated by JS polling
  `/api/data/` every 2 seconds.
- Nothing in `gesture_control.py`, `presentation.py`, `gesture_logger.py`,
  or `gesture_osd.py` needs to change — they still just write to
  `gesture_log.csv` exactly as before.
