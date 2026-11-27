"""
Django settings for the Gesture Control Analytics Dashboard.

This replaces gesture_dashboard.py (Streamlit) with a Django app that
reads the same gesture_log.csv file and serves a live-updating dashboard
in the browser. Point GESTURE_LOG_PATH below at wherever
gesture_control.py / presentation.py are writing the CSV.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# --------------------------------------------------------------------
# IMPORTANT FOR YOUR DEMO:
# gesture_control.py writes gesture_log.csv into whatever folder you run
# IT from. Point this at that same file so the dashboard reads live data.
# You can either:
#   (a) copy/move gesture_log.csv next to manage.py, or
#   (b) set an environment variable GESTURE_LOG_PATH to the full path, e.g.
#       (Windows CMD)  set GESTURE_LOG_PATH=C:\path\to\gesture_log.csv
#       (PowerShell)   $env:GESTURE_LOG_PATH="C:\path\to\gesture_log.csv"
# --------------------------------------------------------------------
GESTURE_LOG_PATH = Path(os.environ.get("GESTURE_LOG_PATH", BASE_DIR / "gesture_log.csv"))

SECRET_KEY = "django-insecure-demo-key-change-me-for-real-deployments"

# DEBUG = True is fine for a local college demo. Turn off for real deployment.
DEBUG = True

# "*" keeps this simple for a live demo (e.g. presenting from a laptop on
# the classroom wifi so classmates/professors can open it on their phones
# via your IP). Tighten this for anything beyond a demo.
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "dashboard",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# No database needed — all data comes from the CSV log file.
DATABASES = {}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "dashboard" / "static"]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
