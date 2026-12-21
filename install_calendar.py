"""Monthly calendar of credited and projected install dollars."""
from calendar import Calendar, day_abbr
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

INSTALLERS = {
    "Johnny": "#F46A21",
    "Eli": "#5719A5",
    "Jerry": "#FBBC22",
    "Jonathan": "#5989F2",
    "Randy": "#36A765",
    "Caden": "#813927",
}
NAMES = {name.casefold(): name for name in INSTALLERS}
ZERO = Decimal(0)
CSS = Path(__file__).with_suffix(".css").read_text(encoding="utf-8")


def assignment_date(value) -> date | None:
    if pd.isna(value) or value == "":
        return None
    # Spreadsheet exports can represent dates as serial numbers.
    if isinstance(value, (int, float)):
        return date(1899, 12, 30) + timedelta(days=int(value))
    parsed = pd.to_datetime(value, errors="coerce")
    return None if pd.isna(parsed) else parsed.date()


def daily_credits(rows: pd.DataFrame) -> dict[date, dict[str, Decimal]]:
    """Sum the source credits per installer and day without allocating jobs again."""
    totals = defaultdict(dict)
    for raw_date, crew, job, cost in rows.itertuples(index=False, name=None):
        name = NAMES.get(str(crew).strip().casefold())
        if name is None or pd.isna(job) or not str(job).strip() or pd.isna(cost):
            continue
        day = assignment_date(raw_date)
        if day is None:
            continue
        text = str(cost).strip().replace("$", "").replace(",", "").strip()
        if text.startswith("(") and text.endswith(")"):
            text = "-" + text[1:-1].strip()
        try:
            amount = Decimal(text)
        except InvalidOperation:
            continue
        if amount.is_finite() and amount:
            totals[day][name] = totals[day].get(name, ZERO) + amount
    return dict(totals)


def shift_month(month: date, offset: int) -> date:
    year, month_index = divmod(month.year * 12 + month.month - 1 + offset, 12)
    return date(year, month_index + 1, 1)


def calendar_html(month: date, today: date, credits: dict[date, dict[str, Decimal]]) -> str:
    legend = "".join(
        f'<span><i style="background:{color}"></i>{name}</span>'
        for name, color in INSTALLERS.items()
    )
    headers = "".join(f'<th scope="col">{day}</th>' for day in day_abbr)
    weeks = []
    for week in Calendar().monthdatescalendar(month.year, month.month):
        cells = []
        week_total = ZERO
        projected_week = False
        for day in week:
            installers = credits.get(day, {})
            day_total = sum(installers.values(), ZERO)
            week_total += day_total
            future = day > today
            projected_week |= future and any(installers.values())
            classes = " projected" if future else ""
            if day.month != month.month:
                classes += " adjacent"
            current = ' aria-current="date"' if day == today else ""
            date_label = f"{day:%b} {day.day}" if day.month != month.month else str(day.day)
            rows = "".join(
                f'<div class="installer"><i style="background:{color}"></i>'
                f'<span>{name}</span><span class="amount">${installers[name]:,.2f}</span></div>'
                for name, color in INSTALLERS.items() if installers.get(name)
            )
            projected = '<span class="projection">Projected</span>' if future else ""
            cells.append(
                f'<td class="day{classes}"><time datetime="{day.isoformat()}"{current}>'
                f'{date_label}</time>{projected}'
                f'<strong class="day-total" aria-label="Day total ${day_total:,.2f}">'
                f'${day_total:,.2f}</strong>{rows}</td>'
            )
        outlook = '<span class="projection">Includes projected</span>' if projected_week else ""
        cells.append(f'<td class="week-total"><strong>${week_total:,.2f}</strong>{outlook}</td>')
        weeks.append(f'<tr>{"".join(cells)}</tr>')

    return (
        f'<style>{CSS}</style><div class="install-calendar">'
        f'<div class="legend" aria-label="Installers">{legend}</div>'
        f'<div class="calendar-scroll" role="region" aria-label="{month:%B %Y} calendar" tabindex="0">'
        f'<table aria-label="{month:%B %Y} install credits"><thead><tr>{headers}'
        f'<th scope="col">Week Total</th></tr></thead><tbody>{"".join(weeks)}</tbody></table>'
        '</div></div>'
    )


def render(credits: dict[date, dict[str, Decimal]]) -> None:
    today = datetime.now(ZoneInfo("America/Phoenix")).date()
    current_month = today.replace(day=1)
    month = st.session_state.get("install_calendar_month", current_month)
    st.subheader(f"{month:%B %Y}")

    def select_month(value: date) -> None:
        st.session_state.install_calendar_month = value

    with st.container(horizontal=True):
        st.button("Previous", on_click=select_month, args=(shift_month(month, -1),))
        st.button("Today", on_click=select_month, args=(current_month,))
        st.button("Next", on_click=select_month, args=(shift_month(month, 1),))
    st.html(calendar_html(month, today, credits))
