# Win Condition

[![tests](https://github.com/pedroamericodev/mvp-lol-10min/actions/workflows/tests.yml/badge.svg)](https://github.com/pedroamericodev/mvp-lol-10min/actions/workflows/tests.yml)

Estima a chance de vitória de cada time numa partida ranqueada de League of Legends a partir do placar aos 10 minutos de jogo.

No front, ouro e experiência são sliders de cabo de guerra (azul à esquerda, vermelho à direita), abates e torres aparecem como placar e dragão e arauto como Azul / Ninguém / Vermelho. A roda do mouse sobre um controle aumenta ou diminui o valor.

Para quem não joga League of Legends, o bloco "Como funciona uma partida" explica o jogo e cada campo traz uma dica do que ele significa. O resultado mostra o time favorito, os fatores que mais pesaram com o lado que cada um favorece e um aviso quando a combinação informada é rara nas partidas reais.

MVP da sprint Qualidade de Software, Segurança e Sistemas Inteligentes (pós-graduação PUC-Rio).

**Vídeo de apresentação:** https://youtu.be/eyuyQ1ViZ7k

> Demonstração educacional. O modelo descreve associações observadas em partidas de 2020 e não prevê partidas reais com garantia. O mapa mudou desde então: hoje o Arauto do Vale nasce aos 15:00 e as Larvas do Vazio, que não existiam em 2020, ocupam o começo do jogo. O modelo não conhece as larvas.

## Dataset

- Nome: *League of Legends Diamond Ranked Games (10 min)*.
- Autor: Yi Lan Ma (`bobbyscience` no Kaggle).
- Link: https://www.kaggle.com/datasets/bobbyscience/league-of-legends-diamond-ranked-games-10-min
- Licença: CC0: Public Domain.
- Conteúdo: 9.879 partidas ranqueadas de elo Diamante, com 40 colunas de estatísticas dos dois times aos 10 minutos e o resultado final. Os dados são de partidas da Riot Games, coletados pelo autor do dataset.

League of Legends é marca registrada da Riot Games. Este projeto não tem vínculo com a Riot Games nem é endossado por ela.

O notebook baixa o arquivo direto do Kaggle; o repositório só versiona o *golden dataset* (`api/model/golden_test.csv`), que é o conjunto de teste.

## Features usadas e por quê

O modelo recebe seis números, todos na forma "time azul menos time vermelho":

| Feature | Origem no CSV | Por que entra |
|---|---|---|
| `gold_diff` | `blueGoldDiff` | Ouro resume abates, farm e objetivos; é a vantagem mais visível aos 10 minutos |
| `xp_diff` | `blueExperienceDiff` | Nível dos campeões, que pesa nas lutas seguintes |
| `kills_diff` | `blueKills - redKills` | Vantagem em abates |
| `towers_diff` | `blueTowersDestroyed - redTowersDestroyed` | Torres abrem o mapa e são raras tão cedo |
| `dragons_diff` | `blueDragons - redDragons` | Só um dragão nasce até os 10 minutos: -1, 0 ou 1 |
| `heralds_diff` | `blueHeralds - redHeralds` | Só um Arauto até os 10 minutos: -1, 0 ou 1 |

Por que diferenças e não as 40 colunas:

- Várias colunas repetem a mesma informação (`blueKills` é igual a `redDeaths`, `blueGoldDiff` é o oposto de `redGoldDiff`, ouro por minuto é o ouro total dividido por 10). Usar diferenças elimina essa redundância e deixa o modelo simétrico entre os times.
- As seis entradas são as que alguém consegue ler no placar de uma partida, o que torna o formulário do app utilizável.
- `gameId` identifica a partida, não carrega sinal e foi descartado.

## Resultados

Modelo escolhido: **regressão logística (padronização + LogisticRegression, C=10)**. Seis algoritmos (entre eles KNN, árvore de classificação, Naive Bayes e SVM) foram comparados com validação cruzada estratificada de 10 folds; para cada um, a padronização, a normalização e os dados sem transformação foram comparados, e todos passaram por busca de hiperparâmetros, com verificação da calibração das probabilidades (a calibração extra não melhorou o Brier score, então não foi aplicada). Métricas no conjunto de teste (holdout de 20%, 1.976 partidas, `random_state=42`):

| Métrica | Resultado |
|---|---|
| Acurácia | 0,717 |
| F1 | 0,718 |
| ROC-AUC | 0,807 |
| Brier score | 0,180 |

As classes são equilibradas (o time azul vence cerca de 49,9% das partidas), então a acurácia de referência de um modelo que chuta sempre o mesmo lado fica perto de 50%.

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `notebook/` | Notebook do Colab: análise exploratória, comparação de modelos, calibração e exportação |
| `api/` | API em Flask com flask-openapi3; modelo e golden dataset em `api/model/` |
| `front/` | Front-end em HTML, CSS e JavaScript puros |
| `tests/` | Testes com PyTest: desempenho no golden dataset, mutação, valores limite, integridade do modelo e API |
| `docs/` | Contrato interno entre as partes |
| `.github/workflows/` | GitHub Actions: Flake8 e PyTest a cada push |

## Notebook

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/pedroamericodev/mvp-lol-10min/blob/main/notebook/lol_10min.ipynb)

O notebook roda do início ao fim no Google Colab: abra pelo botão acima e use "Executar tudo". Ele baixa o dataset do Kaggle por URL, sem credencial, e imprime o SHA-256 do modelo exportado.

## Como rodar

Requisito: Python 3.12 ou 3.13 (testado nas duas versões pela CI). Python 3.11 não funciona: a versão fixada do numpy (2.5.5) exige 3.12 ou mais novo.

### 1. Clonar e criar o ambiente virtual

```bash
git clone https://github.com/pedroamericodev/mvp-lol-10min.git
```

Na pasta clonada:

```powershell
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

```bash
# Linux
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

`requirements-dev.txt` inclui `api/requirements.txt` e as ferramentas de teste. Para só rodar a API, basta `pip install -r api/requirements.txt`.

Sem ambiente virtual também funciona: com Python 3.12 ou 3.13, rode `python -m pip install -r requirements-dev.txt` direto no Python da máquina e siga os passos abaixo normalmente. O venv é recomendado porque as versões são fixadas (o scikit-learn precisa ser exatamente 1.9.1 para carregar o modelo) e a instalação global pode trocar versões usadas por outros projetos. Para só avaliar o modelo, sem instalar nada, basta o notebook no Colab.

### 2. Subir a API

```bash
python api/app.py
```

A API fica em `http://127.0.0.1:5000`. O Swagger abre em `http://127.0.0.1:5000/openapi/swagger`.

### 3. Subir o front-end

Em outro terminal, na pasta do repositório e com o ambiente ativado:

```bash
python -m http.server 8000 --directory front
```

Abra `http://127.0.0.1:8000` no navegador.

A API só aceita chamadas de `http://127.0.0.1:8000` e `http://localhost:8000`. Para outra origem, defina a variável de ambiente `CORS_ORIGINS` (lista separada por vírgula) antes de subir a API.

## API

`POST /predict` recebe o placar aos 10 minutos. Campos extras são recusados.

| Campo | Tipo | Faixa aceita |
|---|---|---|
| `gold_diff` | inteiro | -12000 a 12000 (ouro do azul menos o do vermelho) |
| `xp_diff` | inteiro | -10000 a 10000 |
| `blue_kills`, `red_kills` | inteiro | 0 a 30 |
| `blue_towers`, `red_towers` | inteiro | 0 a 4 |
| `dragon` | texto | `"blue"`, `"red"` ou `"none"` |
| `herald` | texto | `"blue"`, `"red"` ou `"none"` |

Linux:

```bash
curl -X POST http://127.0.0.1:5000/predict \
  -H "Content-Type: application/json" \
  -d '{"gold_diff": 2500, "xp_diff": 1800, "blue_kills": 8, "red_kills": 5,
       "blue_towers": 1, "red_towers": 0, "dragon": "blue", "herald": "none"}'
```

Windows (PowerShell):

```powershell
$body = '{"gold_diff": 2500, "xp_diff": 1800, "blue_kills": 8, "red_kills": 5, "blue_towers": 1, "red_towers": 0, "dragon": "blue", "herald": "none"}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/predict -ContentType "application/json" -Body $body
```

Formato da resposta (valores ilustrativos):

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

`top_factor` é obtido trocando cada feature por 0 (times empatados naquele quesito) e medindo quanto a probabilidade muda; o de maior variação é o fator mais influente. A frase descreve associação, não causa.

`factors` traz as 6 features com o mesmo cálculo, da maior para a menor variação (empate na ordem das features), e `favors` diz qual time o valor real favorece: `blue` se a chance do azul é maior com o valor real do que com o quesito empatado, `red` se é menor e `none` se a feature já é 0. `top_factor` é sempre o primeiro item de `factors`, sem `favors`. No modelo treinado, abates e torres têm peso levemente negativo quando o ouro já está na conta, então podem aparecer favorecendo o time que está atrás nesses quesitos.

Erros: 422 para entrada inválida (com o campo e o motivo), 413 para corpo acima de 2 KB, 404/405 genéricos e 500 sem detalhes internos.

## Testes e qualidade

```bash
pytest
flake8
```

- **Golden dataset.** O modelo é avaliado no holdout (`api/model/golden_test.csv`) e precisa de acurácia mínima de 0,70 e ROC-AUC mínimo de 0,78. Um modelo retreinado abaixo disso reprova.
- **Teste de mutação.** O mesmo critério é aplicado a um modelo inútil (classe majoritária) e a um modelo treinado com rótulos embaralhados; os dois precisam reprovar, o que mostra que o teste distingue modelo bom de modelo ruim.
- **Valores limite.** Entradas nos extremos de cada faixa são aceitas e um passo além é recusado com 422.
- **Integridade.** Um arquivo de modelo com SHA-256 diferente do registrado é recusado.
- **Estilo.** PEP 8 conferido pelo Flake8 (`max-line-length = 100`).
- **Integração contínua.** GitHub Actions roda Flake8 e PyTest a cada push.

## Limitações

- Só partidas ranqueadas de elo Diamante; o comportamento em outros elos pode ser diferente.
- Dados de 2020: mudanças de patch desde então (objetivos, ouro, campeões) não estão refletidas.
- Só o retrato aos 10 minutos. Composição dos times, picos de poder e tudo o que acontece depois ficam de fora, o que limita a acurácia possível.
- O modelo mede associação, não causalidade: "a diferença de ouro pesa mais" não quer dizer que conseguir ouro faz vencer na mesma proporção.
- As faixas aceitas pela API ficam um pouco além dos extremos do dataset; fora delas o modelo não foi treinado e a entrada é recusada.

## Segurança

Ameaças, mitigações e limitações conhecidas estão em [SEGURANCA.md](SEGURANCA.md).

## Créditos

- Dados: *League of Legends Diamond Ranked Games (10 min)*, por Yi Lan Ma (`bobbyscience`), licença CC0, com dados de partidas da Riot Games.
