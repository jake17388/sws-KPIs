"""Job Map-style calendar for the dashboard's Install Log filter."""
from datetime import date
from pathlib import Path

import streamlit as st

_ASSETS = Path(__file__).with_name("date_range_ui")
_KEY = "install_log_date_range"

_calendar = st.components.v2.component(
    "install_log_calendar",
    html=(_ASSETS / "calendar.html").read_text(encoding="utf-8"),
    css=(_ASSETS / "calendar.css").read_text(encoding="utf-8"),
    js=(_ASSETS / "calendar.js").read_text(encoding="utf-8"),
)


def date_range(min_date: date, max_date: date) -> tuple[date, date]:
    selection = getattr(st.session_state.get(_KEY), "selected", None)
    start, end = min_date, max_date
    if isinstance(selection, list) and len(selection) == 2:
        try:
            first, last = sorted(date.fromisoformat(value) for value in selection)
        except (TypeError, ValueError):
            pass
        else:
            start = min(max(first, min_date), max_date)
            end = min(max(last, min_date), max_date)

    _calendar(
        key=_KEY,
        data={
            "start": start.isoformat(),
            "end": end.isoformat(),
            "minDate": min_date.isoformat(),
            "maxDate": max_date.isoformat(),
        },
        on_selected_change=lambda: None,
    )
    return start, end
