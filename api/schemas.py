"""Request and response formats of the API (validated by pydantic)."""
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from config import (GOLD_DIFF_MAX, GOLD_DIFF_MIN, KILLS_MAX, KILLS_MIN, TOWERS_MAX, TOWERS_MIN,
                    XP_DIFF_MAX, XP_DIFF_MIN)

ObjectiveOwner = Literal["blue", "red", "none"]


def count_field(minimum, maximum, description):
    """A strict integer inside the accepted range."""
    return Field(..., ge=minimum, le=maximum, strict=True, description=description)


class PredictBody(BaseModel):
    """State of the game at 10 minutes; unknown fields are refused."""

    model_config = ConfigDict(extra="forbid")

    gold_diff: int = count_field(GOLD_DIFF_MIN, GOLD_DIFF_MAX,
                                 "Ouro do time azul menos o do vermelho")
    xp_diff: int = count_field(XP_DIFF_MIN, XP_DIFF_MAX,
                               "Experiência do time azul menos a do vermelho")
    blue_kills: int = count_field(KILLS_MIN, KILLS_MAX, "Abates do time azul")
    red_kills: int = count_field(KILLS_MIN, KILLS_MAX, "Abates do time vermelho")
    blue_towers: int = count_field(TOWERS_MIN, TOWERS_MAX, "Torres destruídas pelo time azul")
    red_towers: int = count_field(TOWERS_MIN, TOWERS_MAX, "Torres destruídas pelo time vermelho")
    dragon: ObjectiveOwner = Field(..., description="Quem pegou o dragão")
    herald: ObjectiveOwner = Field(..., description="Quem pegou o arauto")


class TopFactor(BaseModel):
    """Feature whose neutralization moves the probability the most."""

    feature: str
    label: str
    impact: float = Field(..., description="Variação absoluta da probabilidade (0 a 1)")


class Factor(TopFactor):
    """One feature, its impact on the probability and the side its real value favors."""

    favors: Literal["blue", "red", "none"] = Field(
        ..., description="Time favorecido pelo valor real (none se a feature já é 0)")


class PredictResponse(BaseModel):
    """Chance of each team winning, the factors behind it and a fixed disclaimer."""

    blue_win_probability: float
    red_win_probability: float
    top_factor: TopFactor
    factors: List[Factor] = Field(..., description="As 6 features, da mais à menos influente")
    explanation: str
    disclaimer: str


class FieldError(BaseModel):
    """One invalid input field."""

    field: str
    message: str


class ErrorResponse(BaseModel):
    """Generic error answer, without internal details."""

    message: str
    errors: Optional[List[FieldError]] = None
