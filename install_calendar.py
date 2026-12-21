"""Monthly calendar of credited and projected install dollars."""
from calendar import Calendar, SATURDAY, SUNDAY, THURSDAY, day_abbr
from collections import defaultdict
from collections.abc import Iterable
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
DEFAULT_WEEKLY_GOAL = 120_000
DEFAULT_MONTHLY_GOAL = 500_000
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


def company_holiday(day: date) -> str | None:
    if (day.month, day.day) == (1, 1):
        return "New Year’s Day"
    if (day.month, day.day) == (12, 25):
        return "Christmas Day"
    if day.month == 11:
        earliest = date(day.year, 11, 22)
        thanksgiving = earliest + timedelta(days=(THURSDAY - earliest.weekday()) % 7)
        if day == thanksgiving:
            return "Thanksgiving"
        if day == thanksgiving + timedelta(days=1):
            return "Black Friday"
    return None


def sum_credits(credit_sets: Iterable[dict[str, Decimal]]) -> dict[str, Decimal]:
    """Roll up daily credits by installer."""
    combined = defaultdict(Decimal)
    for credits in credit_sets:
        for name, amount in credits.items():
            combined[name] += amount
    return dict(combined)


def bar_scale(credit_sets: Iterable[dict[str, Decimal]],
              goal: Decimal | None = None) -> tuple[Decimal, Decimal]:
    """Find the dollar range for one or more credit bars."""
    low, high = ZERO, goal or ZERO
    for credits in credit_sets:
        low = min(low, sum((amount for amount in credits.values() if amount < ZERO), ZERO))
        high = max(high, sum((amount for amount in credits.values() if amount > ZERO), ZERO))
    # Leave space for the goal marker when it sits at the end of the range.
    if goal is not None:
        high += (high - low) * Decimal("0.03")
    return low, high if high > low else Decimal(1)


def credit_bar(installers: dict[str, Decimal], bounds: tuple[Decimal, Decimal],
               *, goal: Decimal | None = None) -> str:
    """Draw dollars on the shared scale, with negative adjustments left of zero."""
    scale_min, scale_max = bounds
    scale = scale_max - scale_min
    marks = ""
    if goal is not None:
        marks = f'<i class="goal-marker" style="left:{(goal - scale_min) / scale:.4%}"></i>'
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
        bar.append(f'<span class="goal-segment" style="background:{color};left:{left:.4%};'
                   f'width:{width:.4%}"></span>'
                   f'<span class="segment-tooltip">{name} · ${amount:,.2f}</span>')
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


def goal_progress(total: Decimal, goal: Decimal, period: str) -> str:
    percent = f"{total / goal:.0%}"
    return (f'<span class="goal-progress" aria-label="{percent} of {period} goal">'
            f'{percent}</span>')


def calendar_html(month: date, today: date, credits: dict[date, dict[str, Decimal]],
                  weekly_goal: int = DEFAULT_WEEKLY_GOAL,
                  monthly_goal: int = DEFAULT_MONTHLY_GOAL) -> str:
    week_target = Decimal(weekly_goal)
    day_target = week_target / 5
    month_target = Decimal(monthly_goal)
    day_format = ",.0f" if day_target == day_target.to_integral_value() else ",.2f"
    legend = "".join(
        f'<span><i style="background:{color}"></i>{name}</span>'
        for name, color in INSTALLERS.items()
    )
    calendar = Calendar(firstweekday=SUNDAY)
    headers = "".join(f'<th scope="col">{day_abbr[day]}</th>' for day in calendar.iterweekdays())
    month_weeks = calendar.monthdatescalendar(month.year, month.month)
    day_bounds = bar_scale((credits.get(day, {}) for week in month_weeks for day in week),
                           day_target)
    week_credits = [sum_credits(credits.get(day, {}) for day in week) for week in month_weeks]
    week_bounds = bar_scale(week_credits, week_target)

    month_days = {day: values for day, values in credits.items()
                  if (day.year, day.month) == (month.year, month.month)}
    month_credits = sum_credits(month_days.values())
    month_total = sum(month_credits.values(), ZERO)
    month_bounds = bar_scale([month_credits], month_target)
    month_projected = any(day > today and any(values.values()) for day, values in month_days.items())
    month_outlook = '<span class="projection">Includes projected</span>' if month_projected else ""

    weeks = []
    for week, combined in zip(month_weeks, week_credits):
        cells = []
        projected_week = False
        for day in week:
            installers = credits.get(day, {})
            day_total = sum(installers.values(), ZERO)
            holiday = company_holiday(day)
            has_daily_goal = not holiday and day.weekday() not in (SATURDAY, SUNDAY)
            has_credit = any(installers.values())
            future = day > today and (not holiday or has_credit)
            projected_week |= future and has_credit
            classes = " projected" if future else ""
            if day.month != month.month:
                classes += " adjacent"
            if holiday:
                classes += " holiday"
            current = ' aria-current="date"' if day == today else ""
            date_label = str(day.day)
            if day.month != month.month and day.weekday() != SUNDAY:
                date_label = f'<span class="date-month">{day:%b} </span>{date_label}'
            progress = (goal_progress(day_total, day_target, "daily")
                        if has_daily_goal and has_credit else "")
            projected = '<span class="projection">Projected</span>' if future else ""
            holiday_label = (f'<span class="holiday-name" title="Company holiday">{holiday}</span>'
                             if holiday else "")
            details = holiday_label + projected + progress
            status = f'<div class="day-status">{details}</div>' if details else ""
            bar = credit_bar(installers, day_bounds, goal=day_target if has_daily_goal else None)
            cells.append(
                f'<td class="day{classes}"><div class="day-heading">'
                f'<time datetime="{day.isoformat()}"{current} '
                f'title="{day:%B} {day.day}, {day.year}">{date_label}</time>'
                f'<strong class="day-total" title="${day_total:,.2f}" '
                f'aria-label="Day total ${day_total:,.2f}">${day_total:,.2f}</strong></div>'
                f'{bar}{status}</td>'
            )
        week_total = sum(combined.values(), ZERO)
        outlook = '<span class="projection">Includes projected</span>' if projected_week else ""
        progress = goal_progress(week_total, week_target, "weekly") if any(combined.values()) else ""
        status = f'<div class="day-status">{outlook}{progress}</div>' if outlook or progress else ""
        cells.append(
            f'<td class="week-total"><strong class="week-amount">${week_total:,.2f}</strong>'
            f'{credit_bar(combined, week_bounds, goal=week_target)}{status}</td>'
        )
        weeks.append(f'<tr>{"".join(cells)}</tr>')

    return (
        f'<style>{CSS}</style><div class="install-calendar">'
        f'<div class="legend" aria-label="Installers and goal">{legend}'
        f'<span><i class="goal-key"></i>${day_target:{day_format}} daily goal</span>'
        f'<span><i class="goal-key"></i>${week_target:,.0f} weekly goal</span></div>'
        f'<section class="month-summary" aria-label="{month:%B %Y} total">'
        f'<div class="month-heading"><span>{month:%B} total</span>'
        f'<strong class="month-amount">${month_total:,.2f}</strong></div>'
        f'{credit_bar(month_credits, month_bounds, goal=month_target)}'
        f'<div class="day-status"><span class="month-goal">${month_target:,.0f} monthly goal</span>'
        f'{month_outlook}{goal_progress(month_total, month_target, "monthly")}</div></section>'
        f'<div class="calendar-scroll" role="region" aria-label="{month:%B %Y} calendar" tabindex="0">'
        f'<table aria-label="{month:%B %Y} install credits"><thead><tr>{headers}'
        f'<th scope="col">Week Total</th></tr></thead><tbody>{"".join(weeks)}</tbody></table>'
        '</div></div>'
    )


def render(credits: dict[date, dict[str, Decimal]], weekly_goal: int, monthly_goal: int) -> None:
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
    st.html(calendar_html(month, today, credits, weekly_goal, monthly_goal))
