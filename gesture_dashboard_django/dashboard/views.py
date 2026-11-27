"""
dashboard/views.py

Django replacement for gesture_dashboard.py (which used Streamlit).
Same analysis, served as a normal Django page + a small JSON API that the
page polls every few seconds so the charts update live while
gesture_control.py / presentation.py are running and writing to the CSV.
"""

import os

import pandas as pd
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render

LOG_PATH = settings.GESTURE_LOG_PATH


def _load_dataframe():
    """Read the CSV fresh every call — it's small and this keeps the
    dashboard trivially "live" with no caching bugs during a demo."""
    if not os.path.exists(LOG_PATH):
        return None
    try:
        df = pd.read_csv(LOG_PATH, parse_dates=["timestamp"])
    except (pd.errors.EmptyDataError, ValueError):
        return None
    if df.empty:
        return None
    return df


def index(request):
    """Renders the dashboard shell. All numbers are filled in by JS calling
    /api/data/ so the page can auto-refresh without a full reload."""
    return render(request, "dashboard/index.html", {
        "log_path": str(LOG_PATH),
    })


def api_data(request):
    df = _load_dataframe()

    if df is None:
        return JsonResponse({
            "has_data": False,
            "log_path": str(LOG_PATH),
        })

    total_events = int(len(df))
    unique_gestures = int(df["gesture"].nunique())
    session_minutes = (df["timestamp"].max() - df["timestamp"].min()).total_seconds() / 60

    gesture_counts = df["gesture"].value_counts()
    action_counts = df["action"].value_counts()
    mode_counts = df["mode"].value_counts()

    df["minute"] = df["timestamp"].dt.floor("min")
    timeline = df.groupby("minute").size()

    def series_for(action_name):
        sub = df[df["action"] == action_name].copy()
        if sub.empty:
            return {"labels": [], "values": []}
        sub["value"] = pd.to_numeric(sub["value"], errors="coerce")
        sub = sub.dropna(subset=["value"]).sort_values("timestamp")
        return {
            "labels": sub["timestamp"].dt.strftime("%H:%M:%S").tolist(),
            "values": sub["value"].tolist(),
        }

    recent = df.sort_values("timestamp", ascending=False).head(50)
    recent_rows = [
        {
            "timestamp": row["timestamp"].strftime("%Y-%m-%d %H:%M:%S"),
            "mode": row["mode"],
            "gesture": row["gesture"],
            "action": row["action"],
            "value": "" if pd.isna(row["value"]) else str(row["value"]),
        }
        for _, row in recent.iterrows()
    ]

    return JsonResponse({
        "has_data": True,
        "log_path": str(LOG_PATH),
        "total_events": total_events,
        "unique_gestures": unique_gestures,
        "session_minutes": round(session_minutes, 1),
        "gesture_counts": {
            "labels": gesture_counts.index.tolist(),
            "values": gesture_counts.values.tolist(),
        },
        "action_counts": {
            "labels": action_counts.index.tolist(),
            "values": action_counts.values.tolist(),
        },
        "mode_counts": {
            "labels": mode_counts.index.tolist(),
            "values": mode_counts.values.tolist(),
        },
        "timeline": {
            "labels": [t.strftime("%H:%M") for t in timeline.index],
            "values": timeline.values.tolist(),
        },
        "volume_series": series_for("volume"),
        "brightness_series": series_for("brightness"),
        "recent_rows": recent_rows,
    })
