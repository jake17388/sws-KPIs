from datetime import date
from decimal import Decimal
from io import BytesIO
import os
import unittest
from unittest.mock import patch

import pandas as pd

import google_sheet
import install_calendar


class InstallCalendarTests(unittest.TestCase):
    def test_public_export_preserves_credit_precision_and_week_boundaries(self):
        sheet = pd.DataFrame(
            [
                [date(2026, 12, 31), "Johnny", "A", 3000],
                [date(2026, 12, 31), "Eli", "A", 3000],
                [date(2026, 12, 31), "Randy", "A", 3000],
                [date(2027, 1, 1), "Johnny", "A", 1000.004],
                [date(2027, 1, 1), "Johnny", "B", 0.004],
                [date(2027, 1, 1), "Caden", "B", None],
                [date(2027, 1, 1), "Gio", "B", 400],
                [date(2027, 1, 1), "Jake", "B", 500],
            ],
            columns=["Date", "Crew member", "Job number", " Daily Job Cost "],
        )
        workbook = BytesIO()
        sheet.to_excel(workbook, sheet_name="Install Log", index=False, engine="openpyxl")
        with patch.dict(os.environ, {}, clear=True), patch("google_sheet.read_public_export") as export:
            export.return_value.content = workbook.getvalue()
            rows = google_sheet.read_calendar_rows(pd.DataFrame())
            self.assertIn("format=xlsx", export.call_args.args[0])

        credits = install_calendar.daily_credits(rows)
        self.assertEqual(sum(credits[date(2026, 12, 31)].values()), 9000)
        self.assertEqual(credits[date(2027, 1, 1)],
                         {"Johnny": Decimal("1000.008"), "Gio": Decimal("400")})

        html = install_calendar.calendar_html(date(2027, 1, 1), date(2026, 12, 31), credits)
        self.assertIn('<tr><th scope="col">Sun</th><th scope="col">Mon</th>', html)
        self.assertIn('<th scope="col">Sat</th><th scope="col">Week Total</th>', html)
        self.assertIn('<time datetime="2026-12-31" aria-current="date" '
                      'title="December 31, 2026"><span class="date-month">Dec </span>31</time>'
                      '<strong class="day-total" title="$9,000.00"', html)
        self.assertIn('class="day projected"><div class="day-heading">'
                      '<time datetime="2027-01-01"', html)
        self.assertIn('<i style="background:#CCCCCC"></i>Gio</span>', html)
        self.assertRegex(html, r'background:#CCCCCC;[^"]*"></span>'
                               r'<span class="segment-tooltip">Gio · \$400\.00</span>')
        self.assertIn('<li><i style="background:#CCCCCC"></i>Gio<span>$400.00</span></li>', html)
        self.assertIn('aria-label="Day total $1,400.01"', html)
        self.assertIn('class="week-total"><strong class="week-amount">$10,400.01</strong>', html)
        self.assertIn('class="segment-tooltip">Johnny · $4,000.01</span>', html)
        self.assertNotIn("Jake", html)

    def test_goal_bar_keeps_segment_widths_in_dollars_and_allows_over_goal_amounts(self):
        html = install_calendar.goal_bar(
            {"Johnny": Decimal(18_000), "Eli": Decimal(12_000), "Jerry": Decimal(-1000)},
            Decimal(24_000), (Decimal(-1000), Decimal(39_000)))
        self.assertIn('left:0.0000%;width:2.5000%"></span>'
                      '<span class="segment-tooltip">Jerry · $-1,000.00</span>', html)
        self.assertIn('left:2.5000%;width:45.0000%"></span>'
                      '<span class="segment-tooltip">Johnny · $18,000.00</span>', html)
        self.assertIn('left:47.5000%;width:30.0000%"></span>'
                      '<span class="segment-tooltip">Eli · $12,000.00</span>', html)
        self.assertIn('class="goal-marker" style="left:62.5000%"', html)

    def test_weekly_goal_controls_both_progress_bars(self):
        month = date(2027, 1, 1)
        credits = {date(2026, 12, 31): {"Eli": Decimal(20_000)},
                   month: {"Eli": Decimal(10_000), "Gio": Decimal(10_000)}}
        original = install_calendar.calendar_html(month, month, credits)
        self.assertIn("$24,000 daily goal", original)
        self.assertIn("$120,000 weekly goal", original)
        self.assertIn('aria-label="83% of daily goal"', original)
        self.assertIn('aria-label="33% of weekly goal"', original)

        revised = install_calendar.calendar_html(month, month, credits, weekly_goal=100_000)
        self.assertIn("$20,000 daily goal", revised)
        self.assertIn("$100,000 weekly goal", revised)
        self.assertIn('aria-label="100% of daily goal"', revised)
        self.assertIn('aria-label="40% of weekly goal"', revised)
        self.assertIn('class="segment-tooltip">Eli · $30,000.00</span>', revised)
        self.assertIn('class="segment-tooltip">Gio · $10,000.00</span>', revised)

    def test_service_account_requests_unformatted_values(self):
        values = [["Job number", "Daily Job Cost", "Crew member", "Date"],
                  ["001A", 541.671875, "Jerry", 46328]]
        with patch.dict(os.environ, {}, clear=True), patch("google_sheet.install_log_worksheet") as open_sheet:
            worksheet = open_sheet.return_value
            worksheet.get_all_values.return_value = values
            rows = google_sheet.read_calendar_rows(pd.DataFrame(), {"client_email": "example"})
        worksheet.get_all_values.assert_called_once_with(value_render_option="UNFORMATTED_VALUE")
        self.assertEqual(install_calendar.daily_credits(rows),
                         {date(2026, 11, 2): {"Jerry": Decimal("541.671875")}})
