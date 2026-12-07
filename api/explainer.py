"""Finds the factor most associated with a prediction and describes it in Portuguese."""
from config import FEATURES

FEATURE_LABELS = {
    "gold_diff": "diferença de ouro",
    "xp_diff": "diferença de experiência",
    "kills_diff": "diferença de abates",
    "towers_diff": "diferença de torres",
    "dragons_diff": "dragão",
    "heralds_diff": "arauto",
}

# (singular, plural) unit of the count features, used as "N <unit> a mais".
COUNT_UNITS = {
    "gold_diff": ("de ouro", "de ouro"),
    "xp_diff": ("de experiência", "de experiência"),
    "kills_diff": ("abate", "abates"),
    "towers_diff": ("torre", "torres"),
}
# Feminine labels take "a", the objectives take "o".
LABEL_ARTICLES = {"dragons_diff": "o", "heralds_diff": "o"}
OBJECTIVE_NAMES = {"dragons_diff": "o dragão", "heralds_diff": "o arauto"}
TIE_TEXTS = {
    "gold_diff": "os times estão empatados em ouro",
    "xp_diff": "os times estão empatados em experiência",
    "kills_diff": "os times estão empatados em abates",
    "towers_diff": "os times estão empatados em torres",
    "dragons_diff": "ninguém pegou o dragão",
    "heralds_diff": "ninguém pegou o arauto",
}
ASSOCIATION_NOTE = ("Isso indica uma associação observada nas partidas usadas no treino, "
                    "não uma relação de causa.")


def factors(predictor, row):
    """Every feature with how much replacing it by 0 (teams tied on it) moves the chance.

    Returns one {"feature", "label", "impact", "favors"} per feature, sorted by impact
    (descending, ties in the FEATURES order). impact is the absolute change of the blue win
    probability (0 to 1); favors is the side the real value helps: "blue" if the real chance
    of blue is higher than with the feature at 0, "red" if lower, "none" if equal.
    """
    neutralized = []
    for index in range(len(FEATURES)):
        changed = list(row)
        changed[index] = 0
        neutralized.append(changed)
    chances = predictor.blue_chances([list(row)] + neutralized)
    base, others = chances[0], chances[1:]
    impacts = [abs(base - other) for other in others]
    # sorted() is stable, so equal impacts keep the FEATURES order.
    order = sorted(range(len(FEATURES)), key=lambda index: -impacts[index])
    return [{"feature": FEATURES[index], "label": FEATURE_LABELS[FEATURES[index]],
             "impact": round(impacts[index], 4), "favors": side(base, others[index])}
            for index in order]


def side(base, neutralized):
    """Team helped by the real value: its chance is higher with it than with the tie."""
    if base > neutralized:
        return "blue"
    if base < neutralized:
        return "red"
    return "none"


def top_factor_of(all_factors):
    """The first (most influential) factor, without the side it favors."""
    return {key: value for key, value in all_factors[0].items() if key != "favors"}


def top_factor(predictor, row):
    """Feature whose value, replaced by 0, moves the chance the most (see factors)."""
    return top_factor_of(factors(predictor, row))


def format_number(value):
    """Integer with the Brazilian thousands separator (2.500)."""
    return f"{value:,}".replace(",", ".")


def describe_value(feature, value):
    """The value of a feature in words, from the point of view of the team ahead."""
    if value == 0:
        return TIE_TEXTS[feature]
    team = "azul" if value > 0 else "vermelho"
    if feature in OBJECTIVE_NAMES:
        return f"o time {team} pegou {OBJECTIVE_NAMES[feature]}"
    amount = abs(int(value))
    singular, plural = COUNT_UNITS[feature]
    unit = singular if amount == 1 else plural
    return f"o time {team} tem {format_number(amount)} {unit} a mais"


def explain(factor, row):
    """Portuguese sentence citing the value of the top factor, as association, not cause."""
    if factor["impact"] == 0:
        return ("Neste cenário, os times estão empatados em todos os quesitos usados pelo "
                "modelo, então nenhum fator se destaca. " + ASSOCIATION_NOTE)
    feature = factor["feature"]
    value = row[FEATURES.index(feature)]
    points = f"{factor['impact'] * 100:.1f}".replace(".", ",")
    article = LABEL_ARTICLES.get(feature, "a")
    return (f"Neste cenário, o fator mais associado à probabilidade é {article} "
            f"{factor['label']}: "
            f"{describe_value(feature, value)}. Se os times estivessem empatados nesse "
            f"quesito, a chance de vitória de cada time mudaria cerca de {points} "
            "pontos percentuais. " + ASSOCIATION_NOTE)
