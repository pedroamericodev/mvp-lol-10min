# Contrato interno do MVP (LoL aos 10 minutos)

Fonte de verdade para notebook, API, front-end, testes e documentação. Valores numéricos
ficam em `api/config.py`; este arquivo explica o formato.

## Dataset

- "League of Legends Diamond Ranked Games (10 min)", Kaggle, autor Yi Lan Ma (`bobbyscience`),
  licença CC0: Public Domain. 9.879 partidas, 40 colunas, sem faltantes, `blueWins` ~ 49,9%.
- URL usada no notebook (zip com `high_diamond_ranked_10min.csv`), precisa de cabeçalho User-Agent:
  `pd.read_csv(URL, compression="zip", storage_options={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})` com
  `URL = "https://www.kaggle.com/api/v1/datasets/download/bobbyscience/league-of-legends-diamond-ranked-games-10-min"`.
- Redundâncias verificadas: `blueKills == redDeaths`, `blueGoldDiff == -redGoldDiff`,
  no máximo 1 dragão e 1 arauto por partida até os 10 min, `blueFirstBlood + redFirstBlood == 1`.

## Features do modelo (ordem fixa, `config.FEATURES`)

| Feature | Cálculo a partir do CSV |
|---|---|
| `gold_diff` | `blueGoldDiff` |
| `xp_diff` | `blueExperienceDiff` |
| `kills_diff` | `blueKills - redKills` |
| `towers_diff` | `blueTowersDestroyed - redTowersDestroyed` |
| `dragons_diff` | `blueDragons - redDragons` (-1, 0 ou 1) |
| `heralds_diff` | `blueHeralds - redHeralds` (-1, 0 ou 1) |

Alvo: `blue_wins` (= `blueWins`, 1 = time azul venceu).

## Split e golden dataset

- `train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)`, X = DataFrame com as
  colunas acima na ordem de `FEATURES`.
- Golden dataset = holdout inteiro (1.976 linhas): `api/model/golden_test.csv`, colunas
  `FEATURES` + `blue_wins`, sem índice, fim de linha LF.

## Artefato do modelo

- `api/model/lol_model.pkl` = `pickle.dumps(bundle)` com
  `bundle = {"model": estimador, "features": tuple(FEATURES), "sklearn_version": sklearn.__version__}`.
- `estimador`: objeto scikit-learn ajustado com `.to_numpy()` (sem nomes de colunas), com
  `predict_proba` e `classes_ == [0, 1]`; padronização dentro do pipeline.
- SHA-256 do arquivo em `config.MODEL_SHA256`; `ModelLoader` recusa arquivo com hash diferente.
- scikit-learn fixado em 1.9.1 (pickle não é portável entre versões).
- Modelo final do notebook: regressão logística (C=10), acurácia 0,717, F1 0,718, ROC-AUC 0,807 e Brier 0,180 no holdout.

## API

`POST /predict`, corpo JSON (campos extras são recusados):

| Campo | Tipo | Faixa |
|---|---|---|
| `gold_diff` | int | -12000 a 12000 (ouro azul menos vermelho) |
| `xp_diff` | int | -10000 a 10000 |
| `blue_kills`, `red_kills` | int | 0 a 30 |
| `blue_towers`, `red_towers` | int | 0 a 4 |
| `dragon` | `"blue"`, `"red"` ou `"none"` | quem pegou o dragão |
| `herald` | `"blue"`, `"red"` ou `"none"` | quem pegou o arauto |

Resposta 200:

```json
{
  "blue_win_probability": 0.7312,
  "red_win_probability": 0.2688,
  "top_factor": {"feature": "gold_diff", "label": "diferença de ouro", "impact": 0.18},
  "factors": [
    {"feature": "gold_diff", "label": "diferença de ouro", "impact": 0.18, "favors": "blue"},
    {"feature": "xp_diff", "label": "diferença de experiência", "impact": 0.06, "favors": "blue"},
    {"feature": "dragons_diff", "label": "dragão", "impact": 0.05, "favors": "blue"},
    {"feature": "towers_diff", "label": "diferença de torres", "impact": 0.02, "favors": "red"},
    {"feature": "kills_diff", "label": "diferença de abates", "impact": 0.002, "favors": "red"},
    {"feature": "heralds_diff", "label": "arauto", "impact": 0.0, "favors": "none"}
  ],
  "explanation": "Neste cenário, o fator mais associado à probabilidade é a diferença de ouro: ...",
  "disclaimer": "Demonstração educacional, não prevê partidas reais com garantia."
}
```

- `top_factor`: para cada feature, troca o valor por 0 (times empatados naquele quesito) e mede a
  variação absoluta da probabilidade; a de maior variação é o fator. `impact` é essa variação
  (0 a 1). Funciona com qualquer modelo. A frase descreve associação, nunca causa.
- `factors`: as 6 features com o mesmo cálculo do `top_factor`, ordenadas por `impact` decrescente
  (empate na ordem de `config.FEATURES`). Cada item é `{feature, label, impact, favors}`, com
  `favors` igual a `blue` se a chance do azul com o valor real é maior que com a feature em 0,
  `red` se é menor e `none` se é igual (feature já em 0). `top_factor` é `factors[0]` sem
  `favors`. No modelo treinado, abates e torres têm peso levemente negativo com o ouro já na
  conta, então podem favorecer o time que está atrás nesses quesitos.
- Erros: 422 entrada inválida (`{"message": "Entrada inválida.", "errors": [{"field", "message"}]}`),
  413 corpo acima de `MAX_REQUEST_BYTES`, 404/405 genéricos, 500 sem detalhes internos.
- Cabeçalhos de segurança em toda resposta: `X-Content-Type-Options: nosniff`,
  `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`,
  `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` (exceto no Swagger em
  `/openapi`), `Cross-Origin-Resource-Policy: same-site`.
- Nenhum log do corpo nem dos valores enviados.
- API em `127.0.0.1:5000`; front estático em `127.0.0.1:8000` (`python -m http.server`), CORS
  só para essas origens.

## Front-end (visual aprovado por Pedro)

- Fonte IBM Plex Sans (texto) e IBM Plex Mono (números), via Google Fonts.
- Cores: fundo `#FFFFFF`, texto `#1F2328`, linhas `#D0D7DE`, azul do time `#1F5FBF`,
  vermelho do time `#B42318`.
- Referência: formulários do GOV.UK Design System. Uma coluna, rótulo acima do campo,
  resultado em texto grande e uma barra horizontal azul/vermelha.
- Proibido: cards, pílulas, sombras, gradientes, elementos girados, emoji, fonte manuscrita.
