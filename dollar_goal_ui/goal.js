const wholeDollars = new Intl.NumberFormat("en-US");

export default function ({ parentElement, data, setStateValue }) {
  const goal = parentElement.querySelector(".goal");
  const input = goal.querySelector("input");
  const decrease = goal.querySelector(".goal-decrease");
  const increase = goal.querySelector(".goal-increase");
  const { label, help, max, step } = data;
  let value = data.value;

  goal.querySelector("label").textContent = label;
  goal.querySelector(".goal-help").hidden = !help;
  goal.querySelector("#goal-help-text").textContent = help;
  input.setAttribute("aria-valuemax", max);
  decrease.setAttribute("aria-label", `Decrease ${label}`);
  increase.setAttribute("aria-label", `Increase ${label}`);

  function readInput() {
    const text = input.value.trim();
    if (!/^(?:\d+|\d{1,3}(?:,\d{3})+)$/.test(text)) return value;
    const amount = Number(text.replaceAll(",", ""));
    return Number.isSafeInteger(amount) && amount >= 1 ? amount : value;
  }

  function commit(amount) {
    input.value = wholeDollars.format(amount);
    input.setAttribute("aria-valuenow", amount);
    input.setAttribute("aria-valuetext", input.value);
    decrease.disabled = amount === 1;
    increase.disabled = amount === max;
    if (amount === value) return;
    value = amount;
    setStateValue("value", value);
  }

  function stepBy(offset) {
    commit(Math.max(1, Math.min(max, readInput() + offset)));
  }

  commit(value);
  function commitOnFocusExit(event) {
    if (!goal.contains(event.relatedTarget)) commit(readInput());
  }
  goal.addEventListener("focusout", commitOnFocusExit);
  input.onkeydown = (event) => {
    if (event.key === "Enter") commit(readInput());
    else if (event.key === "Escape") commit(value);
    else if (event.key === "ArrowUp") stepBy(step);
    else if (event.key === "ArrowDown") stepBy(-step);
    else return;
    event.preventDefault();
  };
  decrease.onclick = () => stepBy(-step);
  increase.onclick = () => stepBy(step);
  return () => goal.removeEventListener("focusout", commitOnFocusExit);
}
