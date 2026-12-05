"""API contract (docs/contrato.md): valid input, refused input, errors and headers.

Skipped while api/app.py is not available.
"""
import logging

import pytest

import config
from model_loader import ModelIntegrityError

app_module = pytest.importorskip("app")

VALID_BODY = {"gold_diff": 1500, "xp_diff": 800, "blue_kills": 6, "red_kills": 4,
              "blue_towers": 1, "red_towers": 0, "dragon": "blue", "herald": "none"}

NUMERIC_RANGES = {
    "gold_diff": (config.GOLD_DIFF_MIN, config.GOLD_DIFF_MAX),
    "xp_diff": (config.XP_DIFF_MIN, config.XP_DIFF_MAX),
    "blue_kills": (config.KILLS_MIN, config.KILLS_MAX),
    "red_kills": (config.KILLS_MIN, config.KILLS_MAX),
    "blue_towers": (config.TOWERS_MIN, config.TOWERS_MAX),
    "red_towers": (config.TOWERS_MIN, config.TOWERS_MAX),
}

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cross-Origin-Resource-Policy": "same-site",
}


@pytest.fixture(scope="module")
def client():
    return app_module.create_app(config.MODEL_PATH, config.MODEL_SHA256).test_client()


def invalid_fields(response):
    body = response.get_json()
    assert body["message"] == "Entrada inválida."
    return {error["field"] for error in body["errors"]}


def assert_no_internal_details(response):
    text = response.get_data(as_text=True)
    assert "Traceback" not in text
    assert 'File "' not in text


def test_predict_returns_the_contract_body(client):
    response = client.post("/predict", json=VALID_BODY)
    assert response.status_code == 200
    body = response.get_json()
    blue, red = body["blue_win_probability"], body["red_win_probability"]
    assert 0 <= blue <= 1 and 0 <= red <= 1
    assert blue + red == pytest.approx(1, abs=0.0002)
    assert body["top_factor"]["feature"] in config.FEATURES
    assert 0 <= body["top_factor"]["impact"] <= 1
    assert body["top_factor"]["label"]
    assert body["explanation"]
    assert body["disclaimer"] == config.DISCLAIMER


@pytest.mark.parametrize("field", NUMERIC_RANGES)
@pytest.mark.parametrize("limit", [0, 1], ids=["minimum", "maximum"])
def test_predict_accepts_the_exact_limits(client, field, limit):
    value = NUMERIC_RANGES[field][limit]
    response = client.post("/predict", json={**VALID_BODY, field: value})
    assert response.status_code == 200


@pytest.mark.parametrize("field", NUMERIC_RANGES)
@pytest.mark.parametrize("limit", [0, 1], ids=["below_minimum", "above_maximum"])
def test_predict_refuses_values_just_outside_the_range(client, field, limit):
    value = NUMERIC_RANGES[field][limit] + (-1 if limit == 0 else 1)
    response = client.post("/predict", json={**VALID_BODY, field: value})
    assert response.status_code == 422
    assert field in invalid_fields(response)


@pytest.mark.parametrize("field", ["dragon", "herald"])
@pytest.mark.parametrize("value", ["purple", "", "BLUE", 1, None])
def test_predict_refuses_an_unknown_objective_owner(client, field, value):
    response = client.post("/predict", json={**VALID_BODY, field: value})
    assert response.status_code == 422
    assert field in invalid_fields(response)


@pytest.mark.parametrize("field", VALID_BODY)
def test_predict_refuses_a_missing_field(client, field):
    body = {key: value for key, value in VALID_BODY.items() if key != field}
    response = client.post("/predict", json=body)
    assert response.status_code == 422
    assert field in invalid_fields(response)


def test_predict_refuses_an_extra_field(client):
    response = client.post("/predict", json={**VALID_BODY, "blue_wins": 1})
    assert response.status_code == 422


@pytest.mark.parametrize("value", ["abc", 1500.5, True, [1500], {"value": 1500}])
def test_predict_refuses_a_wrong_type(client, value):
    response = client.post("/predict", json={**VALID_BODY, "gold_diff": value})
    assert response.status_code == 422
    assert "gold_diff" in invalid_fields(response)


@pytest.mark.parametrize("data", ["{\"gold_diff\": ", "not json", "[1, 2"])
def test_predict_refuses_malformed_json_without_internal_details(client, data):
    response = client.post("/predict", data=data, content_type="application/json")
    assert 400 <= response.status_code < 500
    assert_no_internal_details(response)


def test_predict_refuses_an_oversized_body(client):
    response = client.post("/predict", data="x" * (config.MAX_REQUEST_BYTES + 1),
                           content_type="application/json")
    assert response.status_code == 413
    assert_no_internal_details(response)


def test_get_on_predict_is_not_allowed(client):
    response = client.get("/predict")
    assert response.status_code == 405
    assert_no_internal_details(response)


def test_unknown_route_answers_with_a_generic_error(client):
    response = client.get("/admin")
    assert response.status_code == 404
    assert_no_internal_details(response)


@pytest.mark.parametrize("method, path, body", [
    ("post", "/predict", VALID_BODY),
    ("post", "/predict", {**VALID_BODY, "gold_diff": "abc"}),
    ("get", "/admin", None),
    ("get", "/predict", None),
])
def test_security_headers_are_present(client, method, path, body):
    response = getattr(client, method)(path, json=body)
    for name, value in SECURITY_HEADERS.items():
        assert response.headers.get(name) == value, name


def test_api_does_not_start_with_a_wrong_model_hash():
    with pytest.raises(ModelIntegrityError):
        app_module.create_app(config.MODEL_PATH, "0" * 64)


def test_request_body_is_not_logged(client, caplog):
    body = {**VALID_BODY, "gold_diff": 4321, "xp_diff": -2345}
    with caplog.at_level(logging.DEBUG):
        client.post("/predict", json=body)
        client.post("/predict", json={**body, "blue_kills": 31})
    assert "4321" not in caplog.text
    assert "-2345" not in caplog.text
