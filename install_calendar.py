"""Monthly calendar of credited and projected install dollars."""
from calendar import Calendar, SUNDAY, day_abbr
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
    "Gio": "#CCCCCC",
}
NAMES = {name.casefold(): name for name in INSTALLERS}
ZERO = Decimal(0)
DAILY_GOAL = Decimal(24_000)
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


def goal_bar(installers: dict[str, Decimal], scale_min: Decimal, scale_max: Decimal) -> str:
    """Draw dollars on the shared scale, with negative adjustments left of zero."""
    scale = scale_max - scale_min
    marks = f'<i class="goal-marker" style="left:{(DAILY_GOAL - scale_min) / scale:.4%}"></i>'
    if scale_min < ZERO:
        marks += f'<i class="zero-marker" style="left:{-scale_min / scale:.4%}"></i>'
    start = ZERO
    segments = []
    for name, color in INSTALLERS.items():
        amount = installers.get(name, ZERO)
        start += min(amount, ZERO)
        if amount:
            segments.append((name, color, amount))
    ordered = [segment for segment in reversed(segments) if segment[2] < ZERO]
    ordered.extend(segment for segment in segments if segment[2] > ZERO)
    bar = []
    for name, color, amount in ordered:
        left = (start - scale_min) / scale
        width = abs(amount) / scale
        bar.append(f'<span style="background:{color};left:{left:.4%};width:{width:.4%}" '
                   f'title="{name} ${amount:,.2f}"></span>')
        start += abs(amount)
    track = f'<span class="goal-track" aria-hidden="true">{"".join(bar)}{marks}</span>'
    if not segments:
        return track

    breakdown = "".join(
        f'<li><i style="background:{color}"></i>{name}<span>${amount:,.2f}</span></li>'
        for name, color, amount in segments
    )
    return (f'<details class="credit-details"><summary>{track}'
            '<span class="visually-hidden">Installer credit breakdown</span></summary>'
            f'<ul>{breakdown}</ul></details>')


def calendar_html(month: date, today: date, credits: dict[date, dict[str, Decimal]]) -> str:
    legend = "".join(
        f'<span><i style="background:{color}"></i>{name}</span>'
        for name, color in INSTALLERS.items()
    )
    calendar = Calendar(firstweekday=SUNDAY)
    headers = "".join(f'<th scope="col">{day_abbr[day]}</th>' for day in calendar.iterweekdays())
    month_weeks = calendar.monthdatescalendar(month.year, month.month)
    visible_credits = [credits.get(day, {}).values() for week in month_weeks for day in week]
    scale_min = min(sum((amount for amount in day if amount < ZERO), ZERO) for day in visible_credits)
    scale_max = max(DAILY_GOAL, *(sum((amount for amount in day if amount > ZERO), ZERO)
                                  for day in visible_credits))
    # Leave space for the goal marker when it sits at the end of the range.
    scale_max += (scale_max - scale_min) * Decimal("0.03")
    weeks = []
    for week in month_weeks:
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
            date_label = str(day.day)
            if day.month != month.month and day.weekday() != SUNDAY:
                date_label = f'<span class="date-month">{day:%b} </span>{date_label}'
            progress = (f'<span class="goal-progress" aria-label="{day_total / DAILY_GOAL:.0%} of '
                        f'daily goal">{day_total / DAILY_GOAL:.0%}</span>'
                        if any(installers.values()) else "")
            projected = '<span class="projection">Projected</span>' if future else ""
            status = f'<div class="day-status">{projected}{progress}</div>' if projected or progress else ""
            cells.append(
                f'<td class="day{classes}"><div class="day-heading">'
                f'<time datetime="{day.isoformat()}"{current} '
                f'title="{day:%B} {day.day}, {day.year}">{date_label}</time>'
                f'<strong class="day-total" title="${day_total:,.2f}" '
                f'aria-label="Day total ${day_total:,.2f}">${day_total:,.2f}</strong></div>'
                f'{goal_bar(installers, scale_min, scale_max)}{status}</td>'
            )
        outlook = '<span class="projection">Includes projected</span>' if projected_week else ""
        cells.append(f'<td class="week-total"><strong>${week_total:,.2f}</strong>{outlook}</td>')
        weeks.append(f'<tr>{"".join(cells)}</tr>')

    return (
        f'<style>{CSS}</style><div class="install-calendar">'
        f'<div class="legend" aria-label="Installers and goal">{legend}'
        f'<span><i class="goal-key"></i>${DAILY_GOAL:,.0f} daily goal</span></div>'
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
