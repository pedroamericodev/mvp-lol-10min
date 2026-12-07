# Segurança

Análise de segurança do app *Aos 10 minutos*: uma API Flask local (`127.0.0.1:5000`) com um modelo scikit-learn embarcado e um front-end estático (`127.0.0.1:8000`). É uma demonstração local, sem autenticação, sem banco de dados e sem dados de usuário.

## STRIDE

| Ameaça | Exemplo concreto | Mitigação implementada ou limitação |
|---|---|---|
| Spoofing (falsificação de identidade) | Outro site aberto no navegador chama a API em nome do usuário | CORS restrito a `http://127.0.0.1:8000` e `http://localhost:8000`. Não há identidade a falsificar: a API não tem login nem dado por usuário. Limitação: CORS não impede chamadas fora do navegador (curl, scripts) |
| Tampering (adulteração) | Troca de `api/model/lol_model.pkl` por outro arquivo, ou corpo da requisição com tipos e valores manipulados | O `ModelLoader` confere o SHA-256 do arquivo antes de desserializar e recusa hash diferente. Toda entrada passa por validação de tipo, faixa e campos permitidos (pydantic); fora disso, 422 |
| Repudiation (repúdio) | Alguém nega ter feito uma requisição | Não há usuários nem ações com efeito a auditar: a API só calcula e devolve. O log de acesso registra método, rota, status e horário. Limitação aceita para uma demo local |
| Information disclosure (vazamento de informação) | Erro 500 devolvendo rastro de pilha, caminho de arquivo ou versão de biblioteca | Modo debug desligado, mensagens de erro genéricas, `Cache-Control: no-store`, `Referrer-Policy: no-referrer`. A API não guarda nem devolve nada além do resultado do cálculo |
| Denial of service (negação de serviço) | Corpo gigante ou rajada de requisições | Corpo limitado a 2 KB (`MAX_REQUEST_BYTES`), com resposta 413. A predição é de custo constante (seis números). Limitação: sem rate limit; a API escuta só em `127.0.0.1` |
| Elevation of privilege (elevação de privilégio) | `.pkl` malicioso que executa código ao ser carregado | Hash verificado antes do `pickle.loads`; nenhuma rota recebe arquivo ou caminho do usuário; nenhuma entrada chega a `eval`, shell, SQL ou sistema de arquivos. Ver "Risco do pickle" |

## OWASP Top 10 (2021)

| Item | Situação no app |
|---|---|
| A01 Broken Access Control | Não há recurso protegido nem dado de usuário. A única rota de negócio é `POST /predict`, de leitura e sem estado. CORS limita quais páginas do navegador podem chamá-la |
| A03 Injection | O corpo é validado por um schema pydantic: tipos inteiros, faixas fechadas (por exemplo `gold_diff` de -12000 a 12000), enums para `dragon` e `herald` e recusa de campos extras. A entrada vira seis números e não é concatenada em consulta, comando ou HTML |
| A04 Insecure Design | Faixas de entrada definidas a partir do dataset; o contrato da API está documentado e testado (valores limite, mutação do modelo, golden dataset); a explicação do resultado é redigida como associação, não causa, e toda resposta traz aviso educacional |
| A05 Security Misconfiguration | Debug desligado. Cabeçalhos em toda resposta: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` (exceto no Swagger, em `/openapi`, que precisa carregar seus scripts) e `Cross-Origin-Resource-Policy: same-site`. 404 e 405 genéricos |
| A06 Vulnerable and Outdated Components | Versões exatas em `api/requirements.txt` e `requirements-dev.txt`, incluindo as dependências transitivas. scikit-learn fixado em 1.9.1, a mesma versão que gerou o pickle |
| A08 Software and Data Integrity Failures | Modelo distribuído como pickle com SHA-256 registrado em `api/config.py`; a API não carrega arquivo com hash diferente. A CI roda os testes a cada push, e o golden dataset reprova um modelo trocado por outro pior |
| A09 Security Logging and Monitoring Failures | O log registra o acesso (método, rota, status) e falhas internas sem os valores enviados. Ver "Logs" |

Os demais itens (A02 criptografia, A07 autenticação, A10 SSRF) não se aplicam ao escopo: não há segredo, login nem requisição de saída feita pela API.

## Risco do pickle

Desserializar um pickle executa código definido no próprio arquivo. Quem conseguir trocar `lol_model.pkl` consegue executar código no processo da API.

Mitigação: o `ModelLoader` lê os bytes do arquivo, calcula o SHA-256 e só chama `pickle.loads` se o hash bater com `MODEL_SHA256`, registrado em `api/config.py` no momento da exportação pelo notebook. Com hash diferente a API não sobe.

O que o hash protege e o que não protege:

- Protege contra troca acidental do arquivo (outro modelo, arquivo corrompido, versão antiga) e contra troca maliciosa só do `.pkl`.
- Não protege contra um `.pkl` malicioso commitado junto com o hash correspondente: quem tem escrita no repositório altera os dois. A defesa nesse caso é a revisão do que entra no repositório e a reprodução do modelo pelo notebook.

Evolução para produção: trocar o pickle por um formato que não executa código ao carregar, como `skops` (com lista de tipos confiáveis) ou ONNX, e assinar o artefato em vez de só registrar o hash.

## LGPD e anonimização

- O dataset não tem dado pessoal. Não há nome de jogador, conta, região ou data. A única coluna identificadora, `gameId`, identifica a partida, não uma pessoa, e foi descartada no notebook antes do treino; ela não aparece no golden dataset nem no modelo.
- O app não coleta dado do usuário: não há cadastro, login, cookie nem formulário com informação pessoal. O formulário recebe só números do placar de uma partida.
- Nada é armazenado. A API calcula a probabilidade em memória e devolve a resposta; não há banco de dados nem arquivo gravado por requisição.

## Logs

- Registrado: a linha de acesso do servidor (método, rota, status e horário) e, em erro interno, o tipo da falha.
- Não registrado: o corpo da requisição, os valores enviados e a resposta calculada.

## Dependências

Todas as dependências, diretas e transitivas, estão com versão exata em `api/requirements.txt` (execução) e `requirements-dev.txt` (testes e estilo). A instalação é reproduzível, e uma atualização só entra por alteração explícita desses arquivos, passando pela CI.

## Segredos

O app não usa segredo: não há chave de API, senha, token nem conexão com serviço externo. `.env` e `.env.*` estão no `.gitignore`, e o histórico do repositório começa limpo, sem segredo em nenhum commit.

## Limite de tamanho, CORS e CSP

- Corpo da requisição limitado a 2.048 bytes (`MAX_REQUEST_BYTES`); acima disso a API responde 413 sem processar o conteúdo.
- CORS só para `http://127.0.0.1:8000` e `http://localhost:8000`, configurável pela variável `CORS_ORIGINS`.
- A API responde com `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'`: as respostas JSON não podem carregar recurso nem ser embutidas em frame. O Swagger em `/openapi` é a exceção, porque precisa de scripts e estilos para funcionar.

## Priorização dos riscos (DREAD)

Notas de 1 (baixo) a 3 (alto) para Dano, Reprodutibilidade, Explorabilidade, Usuários afetados e Descoberta, considerando o app como ele roda hoje (local, em `127.0.0.1`).

| Risco | D | R | E | A | D | Total | Tratamento |
|---|---|---|---|---|---|---|---|
| `.pkl` malicioso executando código ao carregar | 3 | 2 | 1 | 1 | 1 | 8 | Hash SHA-256 conferido antes do `pickle.loads` |
| Dependência com vulnerabilidade conhecida | 2 | 2 | 1 | 1 | 2 | 8 | Versões exatas; atualização só por mudança explícita e CI |
| Rajada de requisições (DoS) | 1 | 3 | 2 | 1 | 2 | 9 | Corpo limitado a 2 KB e custo constante por predição; sem rate limit (aceito para demo local) |
| Entrada manipulada (tipo, faixa, campo extra) | 1 | 3 | 2 | 1 | 3 | 10 | Validação pydantic com 422, coberta por testes de valor limite |

A entrada manipulada tem a maior nota porque é a mais fácil de tentar, e por isso é a mais testada. O pickle tem o maior dano, e por isso o carregamento é barrado pelo hash.

## SAST, DAST e verificação de dependências

- Análise estática: o Flake8 roda na CI a cada push. Ele cobre estilo e erros de código (PEP 8, nomes não usados, imports), não vulnerabilidades. Um SAST de segurança, como o Bandit, é a evolução natural.
- Teste dinâmico: os testes de API (`tests/test_api.py`) exercitam o app rodando com entradas inválidas, corpo grande, JSON malformado, método e rota errados, e conferem os cabeçalhos de segurança e a ausência de detalhe interno no erro. É um DAST mínimo, automatizado; uma varredura como a do OWASP ZAP fica para uma versão exposta à rede.
- Dependências (BOM): `api/requirements.txt` e `requirements-dev.txt` funcionam como a lista de materiais do app, com versões exatas, transitivas incluídas. A checagem dessa lista contra bases de vulnerabilidades (por exemplo `pip-audit`) é o próximo passo para a CI.

## Limitações conhecidas

- Sem autenticação e sem rate limit: é uma demo local, que escuta só em `127.0.0.1`.
- Sem HTTPS: o tráfego é local, entre o navegador e a própria máquina.
- Servidor de desenvolvimento do Flask, não um servidor WSGI de produção.

Para expor o app em produção seriam necessários, no mínimo: HTTPS/TLS, servidor WSGI (por exemplo Gunicorn) atrás de proxy reverso, rate limit por origem, WAF, monitoramento dos logs de acesso e troca do pickle por um formato sem execução de código.
