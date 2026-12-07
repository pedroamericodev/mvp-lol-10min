"use strict";

const API_URL = "http://127.0.0.1:5000";

// Same ranges as api/config.py; the API checks them again and answers 422 outside them.
const NUMBER_FIELDS = {
  gold_diff: { min: -12000, max: 12000 },
  xp_diff: { min: -10000, max: 10000 },
  blue_kills: { min: 0, max: 30 },
  red_kills: { min: 0, max: 30 },
  blue_towers: { min: 0, max: 4 },
  red_towers: { min: 0, max: 4 },
};
const CHOICE_FIELDS = ["dragon", "herald"];
const OWNERS = ["blue", "red", "none"];
const ALL_FIELDS = Object.keys(NUMBER_FIELDS).concat(CHOICE_FIELDS);
const SLIDER_FIELDS = ["gold_diff", "xp_diff"];
const SLIDER_UNITS = { gold_diff: "de ouro", xp_diff: "de experiência" };
const STEPPER_FIELDS = ["blue_kills", "red_kills", "blue_towers", "red_towers"];

// One mouse-wheel notch moves a slider this much (5 keyboard steps).
const WHEEL_SLIDER_STEP = 500;
// Pixels of wheel delta that count as one notch (Chrome and Edge send 100 per notch).
const WHEEL_NOTCH_PX = 100;

// Rare-scenario rule, measured on api/model/golden_test.csv (1,976 games):
// gold and XP point to opposite teams and both differences are at least 750.
// It matches 25 games (1.27%). For comparison: 500 -> 60 (3.04%), 700 -> 32 (1.62%),
// 1000 -> 6 (0.30%), 1500 -> 0.
const RARE_OPPOSITE_MIN = 750;

const FACTORS_SHOWN = 3;
const SIDE_NAMES = { blue: "azul", red: "vermelho" };
// Short names shown in the result; the API labels are longer ("diferença de ...").
const FACTOR_NAMES = {
  gold_diff: "Ouro",
  xp_diff: "Experiência",
  kills_diff: "Abates",
  towers_diff: "Torres",
  dragons_diff: "Dragão",
  heralds_diff: "Arauto",
};

const $ = (id) => document.getElementById(id);

function rangeMessage(name) {
  const { min, max } = NUMBER_FIELDS[name];
  return `Use um número inteiro entre ${min} e ${max}.`;
}

function choiceMessage() {
  return "Escolha azul, ninguém ou vermelho.";
}

function percent(value) {
  return Math.round(value * 100) + "%";
}

function thousands(value) {
  return String(value).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
}

/* ---------- tug-of-war sliders ---------- */

// The slider runs right-to-left (CSS direction: rtl), so a positive value
// (blue ahead) sits on the left, on the blue side of the screen.
function updateSlider(name) {
  const input = $(name);
  const { min, max } = NUMBER_FIELDS[name];
  const value = Number(input.value);
  const position = ((max - value) / (max - min)) * 100;
  const side = value > 0 ? "blue" : value < 0 ? "red" : "";
  input.style.setProperty("--from", Math.min(position, 50) + "%");
  input.style.setProperty("--to", Math.max(position, 50) + "%");
  input.style.setProperty("--fill", side ? `var(--${side})` : "var(--line)");
  const readout = $("readout-" + name);
  readout.dataset.side = side;
  readout.textContent = side
    ? `${side === "blue" ? "Azul" : "Vermelho"} +${thousands(Math.abs(value))} ${SLIDER_UNITS[name]}`
    : "Empate";
}

/* ---------- steppers (kills and towers) ---------- */

function step(name, delta) {
  const input = $(name);
  const { min, max } = NUMBER_FIELDS[name];
  const current = /^\d+$/.test(input.value.trim()) ? Number(input.value) : 0;
  input.value = Math.min(max, Math.max(min, current + delta));
  setFieldError(name, "");
}

/* ---------- mouse wheel (sliders and scoreboards) ---------- */

// Scrolling up increases the value: on a slider that pulls towards blue, on a
// scoreboard it adds one. The page only stops scrolling while the pointer is
// over the control.
function wheelNotches(event, control) {
  if (event.deltaMode !== 0) return -Math.sign(event.deltaY); // lines or pages: one notch per event
  control.wheelRest = (control.wheelRest || 0) - event.deltaY;
  const notches = Math.trunc(control.wheelRest / WHEEL_NOTCH_PX);
  control.wheelRest -= notches * WHEEL_NOTCH_PX;
  return notches;
}

function onSliderWheel(event) {
  if (event.deltaY === 0) return;
  event.preventDefault();
  const input = event.currentTarget;
  const notches = wheelNotches(event, input);
  if (!notches) return;
  const { min, max } = NUMBER_FIELDS[input.id];
  const next = Math.min(max, Math.max(min, Number(input.value) + notches * WHEEL_SLIDER_STEP));
  if (next === Number(input.value)) return;
  input.value = next;
  input.dispatchEvent(new Event("input", { bubbles: true }));
}

function onStepperWheel(event) {
  if (event.deltaY === 0) return;
  event.preventDefault();
  const group = event.currentTarget;
  const notches = wheelNotches(event, group);
  if (notches) step(group.id.replace("group-", ""), notches);
}

/* ---------- field errors ---------- */

function setFieldError(name, message) {
  const error = $("error-" + name);
  error.textContent = message || "";
  error.hidden = !message;
  $("group-" + name).classList.toggle("group-error", Boolean(message));
  const input = $(name);
  if (input) input.setAttribute("aria-invalid", message ? "true" : "false");
}

function setFormError(message) {
  const error = $("form-error");
  error.textContent = message || "";
  error.hidden = !message;
}

function clearErrors() {
  ALL_FIELDS.forEach((name) => setFieldError(name, ""));
  setFormError("");
}

function focusFirstError() {
  const name = ALL_FIELDS.find((field) => !$("error-" + field).hidden);
  if (!name) return;
  const target = $(name) || document.querySelector(`input[name="${name}"]:checked`)
    || document.querySelector(`input[name="${name}"]`);
  target.focus();
}

/* ---------- reading the form ---------- */

function readNumber(name) {
  const raw = $(name).value.trim();
  const { min, max } = NUMBER_FIELDS[name];
  const value = Number(raw);
  if (!/^-?\d+$/.test(raw) || value < min || value > max) {
    setFieldError(name, rangeMessage(name));
    return null;
  }
  return value;
}

function readChoice(name) {
  const checked = document.querySelector(`input[name="${name}"]:checked`);
  if (!checked || !OWNERS.includes(checked.value)) {
    setFieldError(name, choiceMessage());
    return null;
  }
  return checked.value;
}

/** The request body, or null when some field is invalid (its message is already shown). */
function readForm() {
  const body = {};
  let valid = true;
  for (const name of Object.keys(NUMBER_FIELDS)) {
    body[name] = readNumber(name);
    valid = valid && body[name] !== null;
  }
  for (const name of CHOICE_FIELDS) {
    body[name] = readChoice(name);
    valid = valid && body[name] !== null;
  }
  return valid ? body : null;
}

/* ---------- talking to the API ---------- */

function showServerErrors(body) {
  const errors = (body && Array.isArray(body.errors)) ? body.errors : [];
  let shown = false;
  for (const item of errors) {
    if (NUMBER_FIELDS[item.field]) {
      setFieldError(item.field, rangeMessage(item.field));
      shown = true;
    } else if (CHOICE_FIELDS.includes(item.field)) {
      setFieldError(item.field, choiceMessage());
      shown = true;
    }
  }
  if (!shown) setFormError("Entrada inválida. Confira os valores e tente de novo.");
}

/* ---------- result details ---------- */

function isRareScenario(body) {
  const gold = body.gold_diff;
  const xp = body.xp_diff;
  return gold * xp < 0 && Math.abs(gold) >= RARE_OPPOSITE_MIN && Math.abs(xp) >= RARE_OPPOSITE_MIN;
}

function points(impact) {
  return (impact * 100).toFixed(1).replace(".", ",") + " p.p.";
}

/** Team ahead on each feature in the scenario sent ("blue", "red" or "" when tied). */
function aheadSides(body) {
  const sign = (value) => (value > 0 ? "blue" : value < 0 ? "red" : "");
  const owner = (value) => (value === "none" ? "" : value);
  return {
    gold_diff: sign(body.gold_diff),
    xp_diff: sign(body.xp_diff),
    kills_diff: sign(body.blue_kills - body.red_kills),
    towers_diff: sign(body.blue_towers - body.red_towers),
    dragons_diff: owner(body.dragon),
    heralds_diff: owner(body.herald),
  };
}

/**
 * The factors that favour a team, largest first, at most FACTORS_SHOWN; null when the API
 * sends none (older API). A factor whose weight points to the team that is behind on it
 * (kills and towers, once gold is counted, can carry a slightly negative weight) is left
 * out: it is a side effect of correlated features, not something a reader can act on.
 */
function pickFactors(data, body) {
  if (!data || !Array.isArray(data.factors)) return null;
  const ahead = body ? aheadSides(body) : {};
  return data.factors
    .filter((item) => item && SIDE_NAMES[item.favors] && Number.isFinite(Number(item.impact)))
    .filter((item) => !ahead[item.feature] || ahead[item.feature] === item.favors)
    .sort((a, b) => Number(b.impact) - Number(a.impact))
    .slice(0, FACTORS_SHOWN);
}

function factorName(item) {
  if (FACTOR_NAMES[item.feature]) return FACTOR_NAMES[item.feature];
  const label = String(item.label || item.feature || "");
  return label.charAt(0).toUpperCase() + label.slice(1);
}

function span(className, text) {
  const element = document.createElement("span");
  element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function factorItem(item, rank, largest) {
  const li = document.createElement("li");
  li.className = "factor";
  li.dataset.side = item.favors;
  const name = span("factor-name", factorName(item) + " ");
  name.append(span("factor-side", "a favor do " + SIDE_NAMES[item.favors]));
  const bar = span("factor-bar");
  bar.setAttribute("aria-hidden", "true");
  const fill = span("");
  const share = largest > 0 ? (Number(item.impact) / largest) * 100 : 0;
  fill.style.setProperty("--share", share + "%");
  bar.append(fill);
  li.append(span("factor-rank", String(rank)), name, span("factor-points", points(Number(item.impact))), bar);
  return li;
}

function showFactors(data, body) {
  const factors = pickFactors(data, body);
  $("factors").hidden = factors === null;
  if (factors === null) return;
  const largest = factors.length ? Number(factors[0].impact) : 0;
  $("factor-list").replaceChildren(...factors.map((item, index) => factorItem(item, index + 1, largest)));
  $("factor-list").hidden = factors.length === 0;
  $("factors-empty").hidden = factors.length > 0;
}

function showResult(data, body) {
  const blue = Number(data.blue_win_probability);
  const red = Number(data.red_win_probability);
  let headline = "Jogo aberto: nenhum time é favorito";
  if (percent(blue) !== percent(red)) {
    const leader = blue > red ? "azul" : "vermelho";
    headline = `Time ${leader} favorito, com ${percent(Math.max(blue, red))} de chance de vitória`;
  }
  $("result-main").textContent = headline;
  $("bar-blue").style.width = (blue * 100) + "%";
  $("bar-red").style.width = (red * 100) + "%";
  $("legend-blue").textContent = percent(blue);
  $("legend-red").textContent = percent(red);
  $("result-explanation").textContent = String(data.explanation || "");
  showFactors(data, body);
  $("rare-note").hidden = !isRareScenario(body);
  $("result-content").hidden = false;
}

async function predict(body) {
  let response;
  try {
    response = await fetch(API_URL + "/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch (error) {
    setFormError("Não foi possível falar com a API em 127.0.0.1:5000. Confira se ela está rodando e tente de novo.");
    return;
  }
  const data = await response.json().catch(() => null);
  if (response.ok && data) {
    showResult(data, body);
  } else if (response.status === 422) {
    showServerErrors(data);
    focusFirstError();
  } else {
    setFormError("A API não conseguiu calcular a chance agora. Tente de novo.");
  }
}

/* ---------- wiring ---------- */

async function onSubmit(event) {
  event.preventDefault();
  clearErrors();
  const body = readForm();
  if (!body) {
    focusFirstError();
    return;
  }
  const button = $("submit");
  button.disabled = true;
  button.textContent = "Calculando...";
  try {
    await predict(body);
  } finally {
    button.disabled = false;
    button.textContent = "Calcular chance";
  }
}

$("predict-form").addEventListener("submit", onSubmit);

SLIDER_FIELDS.forEach((name) => {
  $(name).addEventListener("input", () => {
    setFieldError(name, "");
    updateSlider(name);
  });
  updateSlider(name);
});

SLIDER_FIELDS.forEach((name) => {
  $(name).addEventListener("wheel", onSliderWheel, { passive: false });
});

STEPPER_FIELDS.forEach((name) => {
  $("group-" + name).addEventListener("wheel", onStepperWheel, { passive: false });
});

document.querySelectorAll(".step").forEach((button) => {
  button.addEventListener("click", () => step(button.dataset.target, Number(button.dataset.delta)));
});
