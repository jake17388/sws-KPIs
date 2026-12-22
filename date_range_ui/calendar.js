const shortDate = new Intl.DateTimeFormat("en-US", {
  weekday: "short", month: "short", day: "numeric", year: "numeric",
});
const fullDate = new Intl.DateTimeFormat("en-US", {
  weekday: "long", month: "long", day: "numeric", year: "numeric",
});
const monthLabel = new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric" });

function localDate(isoDate) {
  return new Date(isoDate + "T00:00:00");
}

function isoDate(date) {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

function firstOfMonth(date, offset = 0) {
  return new Date(date.getFullYear(), date.getMonth() + offset, 1);
}

export default function ({ parentElement, data, setStateValue }) {
  const find = (selector) => parentElement.querySelector(selector);
  const open = find("#open-calendar");
  const previousDay = find("#previous-day");
  const nextDay = find("#next-day");
  const panel = find(".calendar-panel");
  const grid = find(".calendar-grid");
  const { minDate, maxDate } = data;
  let { start, end } = data;
  let visibleMonth = firstOfMonth(localDate(start));
  let firstPick = null;

  function showRange(from, to) {
    const fromLabel = from === to && from === isoDate(new Date())
      ? "Today"
      : shortDate.format(localDate(from));
    const label = from === to ? fromLabel : `${fromLabel} –\n${shortDate.format(localDate(to))}`;
    open.textContent = label;
    open.setAttribute("aria-label", "Date range: " + label.replace("\n", " "));
    previousDay.disabled = from <= minDate;
    nextDay.disabled = from >= maxDate;
  }

  function applyRange(from, to) {
    if (panel.open) panel.close();
    showRange(from, to);
    if (from === start && to === end) return;
    start = from;
    end = to;
    setStateValue("selected", [start, end]);
  }

  function shiftDay(offset) {
    const date = localDate(start);
    date.setDate(date.getDate() + offset);
    const day = isoDate(date);
    if (day >= minDate && day <= maxDate) applyRange(day, day);
  }

  function renderMonth(focusDate) {
    find("#calendar-month").textContent = monthLabel.format(visibleMonth);
    const cells = document.createDocumentFragment();
    const today = isoDate(new Date());
    const from = firstPick ?? start;
    const to = firstPick ?? end;
    const numDays = new Date(visibleMonth.getFullYear(), visibleMonth.getMonth() + 1, 0).getDate();
    let focusButton;

    for (let i = 0; i < visibleMonth.getDay(); i++) {
      cells.append(document.createElement("span"));
    }
    for (let day = 1; day <= numDays; day++) {
      const date = new Date(visibleMonth.getFullYear(), visibleMonth.getMonth(), day);
      const value = isoDate(date);
      const button = document.createElement("button");
      button.type = "button";
      button.className = "calendar-day";
      button.textContent = day;
      button.disabled = value < minDate || value > maxDate;
      button.setAttribute("aria-label", fullDate.format(date));
      button.setAttribute("aria-pressed", String(value >= from && value <= to));
      if (value === today) {
        button.classList.add("today");
        button.setAttribute("aria-current", "date");
      }
      if (value === from) button.classList.add("range-start");
      if (value === to) button.classList.add("range-end");
      if (from < value && value < to) button.classList.add("in-range");
      if (value === focusDate) focusButton = button;
      button.onclick = () => {
        if (!firstPick) {
          firstPick = value;
          renderMonth(value);
          return;
        }
        applyRange(...[firstPick, value].sort());
      };
      cells.append(button);
    }
    grid.replaceChildren(cells);
    if (focusButton) focusButton.focus();
  }

  showRange(start, end);
  open.onclick = () => {
    firstPick = null;
    visibleMonth = firstOfMonth(localDate(start));
    renderMonth();
    panel.showModal();
  };
  find("#close-calendar").onclick = () => panel.close();
  panel.onclick = (event) => {
    if (event.target !== panel) return;
    const bounds = panel.getBoundingClientRect();
    if (event.clientX < bounds.left || event.clientX > bounds.right ||
        event.clientY < bounds.top || event.clientY > bounds.bottom) panel.close();
  };
  find("#previous-month").onclick = () => {
    visibleMonth = firstOfMonth(visibleMonth, -1);
    renderMonth();
  };
  find("#next-month").onclick = () => {
    visibleMonth = firstOfMonth(visibleMonth, 1);
    renderMonth();
  };
  find("#jump-today").onclick = () => {
    visibleMonth = firstOfMonth(new Date());
    renderMonth();
  };
  previousDay.onclick = () => shiftDay(-1);
  nextDay.onclick = () => shiftDay(1);
  return () => {
    if (panel.open) panel.close();
  };
}
