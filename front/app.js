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

const $ = (id) => document.getElementById(id);

function rangeMessage(name) {
  const { min, max } = NUMBER_FIELDS[name];
  return `Use um número inteiro entre ${min} e ${max}.`;
}

function choiceMessage() {
  return "Escolha time azul, time vermelho ou ninguém.";
}

function percent(value) {
  return Math.round(value * 100) + "%";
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

function showResult(data) {
  const blue = Number(data.blue_win_probability);
  const red = Number(data.red_win_probability);
  $("result-main").textContent = `${percent(blue)} de chance de vitória do time azul`;
  $("bar-blue").style.width = (blue * 100) + "%";
  $("bar-red").style.width = (red * 100) + "%";
  $("legend-blue").textContent = `Azul ${percent(blue)}`;
  $("legend-red").textContent = `Vermelho ${percent(red)}`;
  $("result-explanation").textContent = String(data.explanation || "");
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
    showResult(data);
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
