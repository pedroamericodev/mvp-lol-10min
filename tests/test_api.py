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


RED_AHEAD_BODY = {"gold_diff": -1500, "xp_diff": -800, "blue_kills": 4, "red_kills": 6,
                  "blue_towers": 0, "red_towers": 1, "dragon": "red", "herald": "none"}
TIED_BODY = {"gold_diff": 0, "xp_diff": 0, "blue_kills": 3, "red_kills": 3,
             "blue_towers": 0, "red_towers": 0, "dragon": "none", "herald": "none"}
MIXED_BODY = {**TIED_BODY, "gold_diff": 12000, "xp_diff": -10000}


def predict_factors(client, body):
    response = client.post("/predict", json=body)
    assert response.status_code == 200
    data = response.get_json()
    return data, {item["feature"]: item for item in data["factors"]}


def test_factors_cover_every_feature_in_decreasing_impact(client):
    body, _ = predict_factors(client, VALID_BODY)
    items = body["factors"]
    assert sorted(item["feature"] for item in items) == sorted(config.FEATURES)
    impacts = [item["impact"] for item in items]
    assert impacts == sorted(impacts, reverse=True)
    for item in items:
        assert set(item) == {"feature", "label", "impact", "favors"}
        assert item["label"] and 0 <= item["impact"] <= 1


@pytest.mark.parametrize("request_body", [VALID_BODY, RED_AHEAD_BODY, TIED_BODY, MIXED_BODY])
def test_top_factor_is_the_first_factor_without_favors(client, request_body):
    body, _ = predict_factors(client, request_body)
    first = dict(body["factors"][0])
    del first["favors"]
    assert body["top_factor"] == first


# Gold, experience and dragon have positive weights in the trained model; kills and towers
# have small negative ones (they overlap with gold), so their side is not asserted here.
@pytest.mark.parametrize("request_body, team", [(VALID_BODY, "blue"), (RED_AHEAD_BODY, "red")])
def test_factors_favor_the_team_ahead(client, request_body, team):
    _, by_feature = predict_factors(client, request_body)
    assert by_feature["heralds_diff"]["favors"] == "none"
    assert by_feature["heralds_diff"]["impact"] == 0
    for feature in ("gold_diff", "xp_diff", "dragons_diff"):
        assert by_feature[feature]["favors"] == team, feature
        assert by_feature[feature]["impact"] > 0, feature


def test_mirrored_scenario_flips_every_favored_side(client):
    opposite = {"blue": "red", "red": "blue", "none": "none"}
    _, blue_ahead = predict_factors(client, VALID_BODY)
    _, red_ahead = predict_factors(client, RED_AHEAD_BODY)
    for feature in config.FEATURES:
        assert red_ahead[feature]["favors"] == opposite[blue_ahead[feature]["favors"]], feature


def test_tied_scenario_has_no_favored_side(client):
    body, _ = predict_factors(client, TIED_BODY)
    assert all(item["favors"] == "none" and item["impact"] == 0 for item in body["factors"])
    assert [item["feature"] for item in body["factors"]] == list(config.FEATURES)
    assert body["top_factor"]["feature"] == config.FEATURES[0]


def test_mixed_scenario_shows_each_side(client):
    _, by_feature = predict_factors(client, MIXED_BODY)
    assert by_feature["gold_diff"]["favors"] == "blue"
    assert by_feature["xp_diff"]["favors"] == "red"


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
