"""Settings of the LoL 10-minute API: paths, model hash, features and accepted input ranges."""
import os
from pathlib import Path

API_DIR = Path(__file__).resolve().parent

MODEL_PATH = API_DIR / "model" / "lol_model.pkl"
# SHA-256 printed by the notebook when the model was exported.
MODEL_SHA256 = "f368e6d8a3bf4887e8d13653be65930e9cf90d36d79938d26d07e109773f1f83"
GOLDEN_PATH = API_DIR / "model" / "golden_test.csv"

# Model input, in this exact order (blue team minus red team, at 10 minutes).
FEATURES = ("gold_diff", "xp_diff", "kills_diff", "towers_diff", "dragons_diff", "heralds_diff")
TARGET = "blue_wins"

# Ranges a little wider than the extremes seen in the dataset; outside them the API answers 422.
GOLD_DIFF_MIN, GOLD_DIFF_MAX = -12000, 12000
XP_DIFF_MIN, XP_DIFF_MAX = -10000, 10000
KILLS_MIN, KILLS_MAX = 0, 30
TOWERS_MIN, TOWERS_MAX = 0, 4
# Only one dragon and one Rift Herald spawn before 10 minutes: each went to "blue", "red" or "none".
OBJECTIVE_OWNERS = ("blue", "red", "none")

MAX_REQUEST_BYTES = 2048
DEFAULT_CORS_ORIGINS = "http://localhost:8000,http://127.0.0.1:8000"

DISCLAIMER = "Demonstração educacional, não prevê partidas reais com garantia."


def cors_origins():
    """Origins allowed to call the API (the front-end), from CORS_ORIGINS or the default."""
    raw = os.environ.get("CORS_ORIGINS", DEFAULT_CORS_ORIGINS)
    return [origin.strip() for origin in raw.split(",") if origin.strip()]
