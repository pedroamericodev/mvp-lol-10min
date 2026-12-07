"""API "Win Condition": win chance of each team in ranked LoL, from the 10-minute state."""
from flask import jsonify, make_response, redirect, request
from flask_cors import CORS
from flask_openapi3 import Info, OpenAPI, Tag
from werkzeug.exceptions import HTTPException

import config
from explainer import explain, factors, top_factor_of
from model_loader import ModelLoader
from predictor import Predictor, build_features
from schemas import ErrorResponse, PredictBody, PredictResponse

INFO = Info(title="Win Condition API", version="1.1.0",
            description="Chance de vitória de cada time em partidas ranqueadas de League of "
                        "Legends (Diamante), a partir do placar aos 10 minutos.")
PREDICTION_TAG = Tag(name="Previsão", description="Chance de vitória aos 10 minutos")
HTTP_MESSAGES = {404: "Recurso não encontrado.", 405: "Método não permitido.",
                 413: "Requisição grande demais."}
# Field messages by pydantic error type; never echo the value that was sent.
FIELD_MESSAGES = {
    "missing": "Campo obrigatório.",
    "extra_forbidden": "Campo não permitido.",
    "greater_than_equal": "Valor fora da faixa aceita.",
    "less_than_equal": "Valor fora da faixa aceita.",
    "int_type": "Use um número inteiro.",
    "int_parsing": "Use um número inteiro.",
    "literal_error": "Use blue, red ou none.",
}
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Cross-Origin-Resource-Policy": "same-site",
}
API_CSP = "default-src 'none'; frame-ancestors 'none'"
SWAGGER_PREFIX = "/openapi"


def error_response(message, status, errors=None):
    """JSON error with a generic message and, optionally, the invalid fields."""
    body = ErrorResponse(message=message, errors=errors).model_dump(exclude_none=True)
    return make_response(jsonify(body), status)


def validation_error(error):
    """Answers invalid input with the offending fields, without internal details."""
    errors = [{"field": ".".join(str(part) for part in item["loc"]) or "body",
               "message": FIELD_MESSAGES.get(item["type"], "Valor inválido.")}
              for item in error.errors()]
    return error_response("Entrada inválida.", 422, errors)


def add_security_headers(response):
    """Hardening headers on every answer; the Swagger UI needs its own scripts and styles."""
    response.headers.update(SECURITY_HEADERS)
    if not request.path.startswith(SWAGGER_PREFIX):
        response.headers["Content-Security-Policy"] = API_CSP
    return response


def create_app(model_path=config.MODEL_PATH, model_sha256=config.MODEL_SHA256):
    """Builds the API; fails to start if the model file was tampered with."""
    app = OpenAPI(__name__, info=INFO, validation_error_callback=validation_error,
                  validation_error_model=ErrorResponse)
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_REQUEST_BYTES
    CORS(app, origins=config.cors_origins(), methods=["GET", "POST"])
    app.after_request(add_security_headers)

    predictor = Predictor(ModelLoader(model_path, model_sha256).load())

    @app.get("/", doc_ui=False)
    def home():
        return redirect("/openapi/swagger")

    @app.post("/predict", tags=[PREDICTION_TAG],
              responses={200: PredictResponse, 422: ErrorResponse, 413: ErrorResponse})
    def predict(body: PredictBody):
        """Chance de vitória de cada time e o fator mais associado a ela."""
        row = build_features(body)
        blue_chance = predictor.blue_chance(row)
        all_factors = factors(predictor, row)
        factor = top_factor_of(all_factors)
        response = PredictResponse(
            blue_win_probability=round(blue_chance, 4),
            red_win_probability=round(1 - blue_chance, 4),
            top_factor=factor,
            factors=all_factors,
            explanation=explain(factor, row),
            disclaimer=config.DISCLAIMER)
        return jsonify(response.model_dump())

    @app.errorhandler(HTTPException)
    def http_error(error):
        if error.response is not None:  # already built, e.g. by validation_error
            return error.response
        return error_response(HTTP_MESSAGES.get(error.code, "Requisição inválida."), error.code)

    @app.errorhandler(Exception)
    def unexpected_error(error):
        # Only the exception type: the request body and its values are never logged.
        app.logger.error("unexpected error: %s", type(error).__name__)
        return error_response("Erro interno.", 500)

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=False)
