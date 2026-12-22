"""Sidebar dollar goal input with thousands separators."""
from pathlib import Path

import streamlit as st

_ASSETS = Path(__file__).with_name("dollar_goal_ui")
_MAX_GOAL = 2**53 - 1  # Largest safe JavaScript integer.
_input = st.components.v2.component(
    "dollar_goal",
    html=(_ASSETS / "goal.html").read_text(encoding="utf-8"),
    css=(_ASSETS / "goal.css").read_text(encoding="utf-8"),
    js=(_ASSETS / "goal.js").read_text(encoding="utf-8"),
)


def dollar_goal(label: str, default: int, *, key: str, help: str = "") -> int:
    value = getattr(st.session_state.get(key), "value", None)
    if type(value) is not int or not 1 <= value <= _MAX_GOAL:
        value = default
    _input(
        key=key,
        default={"value": default},
        data={"label": label, "value": value, "help": help, "max": _MAX_GOAL, "step": 1_000},
        on_value_change=lambda: None,
    )
    return value
