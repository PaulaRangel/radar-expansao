# Spec — Radar de Expansão · Especificação técnica

> Como o produto descrito em [`prd.md`](prd.md) é construído.
> Qualquer mudança de modelo, endpoint ou regra de transformação **atualiza este arquivo no mesmo commit**.

Versão 1.0 — dez/2026

---

## 1. Arquitetura

```mermaid
flowchart LR
    subgraph Fontes
        IBGE["API IBGE<br/>localidades · agregados"]
        BCB["API BCB SGS<br/>Selic · câmbio"]
    end

    subgraph Supabase["Supabase · PostgreSQL"]
        B[("bronze.api_raw<br/>JSON como veio")]
        S[("silver<br/>dimensões + fatos")]
        G[("gold<br/>tabelas de consumo")]
    end

    N8N["n8n<br/>agendamento semanal"]
    PY["src/ingestao<br/>Python · requests"]
    APP["Streamlit Cloud<br/>dashboard"]

    IBGE --> PY
    BCB --> PY
    PY -->|INSERT append-only| B
    B -->|silver.refresh&#40;&#41;| S
    S -->|gold.refresh&#40;&#41;| G
    G --> APP
    N8N -->|verifica períodos novos<br/>dispara ingestão + refresh| PY
    N8N -->|SELECT max período| S
```

Princípios:

- **Bronze é append-only.** Guarda a resposta da API exatamente como veio. Nunca sofre UPDATE nem DELETE.
- **Transformações vivem no banco**, como funções SQL (`silver.refresh()`, `gold.refresh()`). Isso faz o n8n orquestrar com duas chamadas e deixa a lógica auditável em um só lugar (`sql/`).
- **Rastreabilidade:** toda linha de fato na silver guarda o `bronze_id` de origem. A gold guarda os anos de referência usados em cada cálculo.

## 2. Fontes e endpoints

### 2.1 IBGE — `https://servicodados.ibge.gov.br`

| Dado | Endpoint | Variável | Periodicidade | Períodos usados |
|---|---|---|---|---|
| Regiões | `/api/v1/localidades/regioes` | — | — | — |
| UFs | `/api/v1/localidades/estados` | — | — | — |
| Municípios | `/api/v1/localidades/municipios` | — | — | — |
| População estimada | `/api/v3/agregados/6579/periodos/{ano}/variaveis/9324?localidades=N6[N3[{uf}]]` | 9324 | anual | 2011–2021, 2024 em diante |
| População Censo 2022 | `/api/v3/agregados/4709/periodos/2022/variaveis/93?localidades=N6[N3[{uf}]]` | 93 | única | 2022 |
| PIB dos Municípios (mil R$) | `/api/v3/agregados/5938/periodos/{ano}/variaveis/37?localidades=N6[N3[{uf}]]` | 37 | anual | 2017 em diante |
| IPCA mensal (Brasil) | `/api/v3/agregados/7060/periodos/{aaaamm}/variaveis/63?localidades=N1[all]` | 63 | mensal | 202001 em diante |
| Períodos disponíveis | `/api/v3/agregados/{agregado}/periodos` | — | — | usado na carga incremental |

Disponibilidade verificada em 13/12/2026:

- 6579 (estimativas): 2001–2021 (sem 2007 e 2010), **2024, 2025, 2026**. **Não existem 2022 nem 2023.**
- 5938 (PIB): 2002–**2023**.
- 7060 (IPCA): 202001–**202611**.

### 2.2 Banco Central — `https://api.bcb.gov.br`

Padrão: `/dados/serie/bcdata.sgs.{codigo}/dados?formato=json&dataInicial=dd/MM/aaaa&dataFinal=dd/MM/aaaa`

| Série | Código | Periodicidade | Histórico carregado |
|---|---|---|---|
| Meta Selic (Copom), % a.a. | 432 | diária | desde 01/01/2017 |
| Dólar americano, compra (R$) | 10813 | diária | desde 01/01/2017 |

Restrições: datas obrigatórias e janela máxima de 10 anos por chamada. Na prática, 10 anos de dados diários do dólar estouraram o timeout de 30 s três vezes seguidas na primeira carga; por isso o script usa **janelas de 2 anos**.

## 3. Estratégia de chamadas (limite da API do IBGE)

Pedir vários anos e variáveis para os 5.570 municípios de uma vez derruba a resposta. Regra adotada:

> **1 chamada = 1 agregado × 1 variável × 1 período × 1 UF.**

| Dado | Chamadas na carga inicial |
|---|---|
| População estimada (14 anos × 27 UFs) | 378 |
| Censo 2022 (27 UFs) | 27 |
| PIB (7 anos × 27 UFs) | 189 |
| IPCA (1 chamada por ano, todos os meses do ano) | 7 |
| Localidades | 3 |
| BCB (2 séries × 5 janelas de 2 anos) | 10 |
| **Total** | **~614** |

Robustez:

- `requests.Session` com timeout de 30 s;
- até 3 tentativas com backoff exponencial (2 s, 4 s, 8 s) em timeout, 429 e 5xx;
- pausa de 0,3 s entre chamadas ao IBGE;
- falha definitiva é registrada em log e **não interrompe** o lote: a chamada é refeita na próxima execução, porque o incremental compara o que existe na bronze.

## 4. Modelo de dados

### 4.1 Bronze

```sql
create table bronze.api_raw (
    bronze_id     bigint generated always as identity primary key,
    fonte         text        not null check (fonte in ('IBGE','BCB')),
    recurso       text        not null,   -- ex.: 'agregado_6579', 'localidades_municipios', 'sgs_432'
    endpoint      text        not null,   -- URL sem querystring
    parametros    jsonb       not null,   -- {"periodo":"2024","variavel":"9324","uf":"33"}
    http_status   smallint    not null,
    payload       jsonb       not null,   -- resposta original, sem transformação
    payload_hash  text        not null,   -- sha256 do payload serializado
    ingerido_em   timestamptz not null default now(),
    unique (recurso, parametros, payload_hash)
);
```

A unicidade em `(recurso, parametros, payload_hash)` torna a ingestão idempotente: reexecutar não duplica e, se o IBGE revisar um número, a nova versão entra como uma nova linha.

### 4.2 Silver (modelo estrela)

**Dimensões**

| Tabela | Chave | Colunas |
|---|---|---|
| `silver.dim_regiao` | `cod_regiao smallint` | `sigla`, `nome` |
| `silver.dim_uf` | `cod_uf smallint` | `sigla`, `nome`, `cod_regiao` → dim_regiao |
| `silver.dim_municipio` | `cod_municipio integer` (7 dígitos IBGE) | `nome`, `cod_uf` → dim_uf, `eh_capital boolean` |
| `silver.dim_calendario` | `data date` | `ano`, `mes`, `trimestre`, `ano_mes date` (1º dia do mês) |

**Fatos**

| Tabela | Grão | Colunas |
|---|---|---|
| `silver.fato_indicador_municipal` | município × ano × indicador | `cod_municipio`, `ano smallint`, `indicador text`, `valor numeric`, `unidade text`, `bronze_id` |
| `silver.fato_macro_diario` | data × série | `data date`, `serie text`, `valor numeric`, `bronze_id` |
| `silver.fato_macro_mensal` | mês × série | `ano_mes date`, `serie text`, `valor numeric`, `bronze_id` |

Domínios:

- `indicador` ∈ {`populacao_estimada`, `populacao_censo`, `pib_mil_reais`}
- `serie` diária ∈ {`selic_meta`, `dolar_compra`}; mensal ∈ {`ipca_mensal`}

Formato longo nos fatos municipais: um indicador novo (ex.: dentistas por município na v2) entra sem alterar o modelo.

### 4.3 Gold

**`gold.parametros_ranking`** — configuração única do ranking

| Coluna | Exemplo |
|---|---|
| `versao text pk` | `v1` |
| `peso_renda`, `peso_crescimento`, `peso_mercado`, `peso_dinamismo` | 0.35, 0.30, 0.20, 0.15 |
| `pop_min`, `pop_max` | 30000, 500000 |
| `excluir_capitais boolean` | true |
| `excluir_pib_atipico boolean` | true (v2) |
| `ativo boolean` | true (só uma versão ativa) |

**`gold.indicadores_municipio`** — uma linha por município

`cod_municipio`, `municipio`, `uf`, `regiao`, `eh_capital`,
`ano_pop_recente`, `pop_recente`, `pop_censo_2022`, `cresc_pop_aa` (% a.a.),
`ano_pib`, `pib_mil_reais`, `pop_ano_pib`, `pop_ano_pib_interpolada boolean`, `pib_per_capita` (R$),
`pib_per_capita_media_uf`, `acima_media_uf boolean`,
`cresc_pib_real_pct`, `alerta_pib_atipico boolean`, `atualizado_em`

**`gold.ranking_expansao`** — uma linha por município elegível

`cod_municipio`, `municipio`, `uf`, `regiao`,
`nota_renda`, `nota_crescimento`, `nota_mercado`, `nota_dinamismo`, `nota_final` (0–100),
`posicao_brasil`, `posicao_uf`, `versao_parametros`, `atualizado_em`

**`gold.contexto_macro`** — uma linha por mês

`ano_mes`, `selic_meta_fim_mes`, `dolar_medio_mes`, `ipca_mes`, `ipca_12m`,
`selic_var_12m_pp`, `dolar_var_12m_pct`

**`gold.revisar_manualmente`** (view) — municípios que passariam no filtro de porte, mas têm PIB per capita atípico (p99). Exibidos à parte no dashboard.

**`gold.sinal_timing`** (view) — uma linha com o último mês e a leitura favorável/neutra/desfavorável de cada indicador e o resumo (regras no PRD §4.3).

## 5. Regras de transformação

### 5.1 Bronze → Silver (`silver.refresh()`)

1. **Versão vigente:** para cada `(recurso, parametros)`, usa apenas o registro mais recente (`distinct on ... order by ingerido_em desc`).
2. **Achatar o JSON do IBGE:**
   `payload → [ ] → resultados → [ ] → series → [ ] → { localidade.id, serie: { "<periodo>": "<valor>" } }`
   via `jsonb_array_elements` + `jsonb_each_text` na chave `serie`. Uma linha por localidade × período.
3. **Ausentes:** valores `'-'`, `'...'`, `'..'`, `'X'` e string vazia viram `NULL`. Linhas com valor nulo **são mantidas** na silver (permitem medir cobertura) e descartadas na gold.
4. **Tipos:** valores numéricos com `::numeric`; período anual vira `ano::smallint`; período mensal `aaaamm` vira `to_date(periodo,'YYYYMM')`; datas do BCB `dd/MM/aaaa` viram `to_date(data,'DD/MM/YYYY')`.
5. **Códigos:** `cod_municipio` = 7 dígitos (como o IBGE entrega); `cod_uf` = 2 primeiros dígitos; capital identificada por lista fixa das 27 capitais (códigos IBGE) em `sql/seeds`.
6. **Deduplicação:** chave natural de cada fato como PK. Em cada grão (município × ano × indicador, data × série, mês × série) vale o registro de ingestão mais recente (`distinct on ... order by ingerido_em desc`). Isso trata as janelas sobrepostas do BCB e as recargas anuais do IPCA.
8. **Reconstrução completa:** `silver.refresh()` trunca e reconstrói a silver inteira a partir da bronze em uma transação (cerca de 130 mil linhas, poucos segundos). A bronze é a fonte da verdade, então reconstruir é mais simples e mais seguro que um upsert incremental.
7. **Calendário:** gerado com `generate_series` de 2017-01-01 até o fim do ano corrente.

### 5.2 Silver → Gold (`gold.refresh()`)

- `pop_recente` = estimativa do maior ano disponível em 6579.
- `cresc_pop_aa` = `(pop_recente / pop_censo_2022)^(1/(ano_pop_recente − 2022)) − 1`.
- `ano_pib` = maior ano de PIB disponível. `pop_ano_pib`:
  - se existir estimativa ou censo para `ano_pib`, usa direto;
  - senão interpola geometricamente entre os anos vizinhos disponíveis (hoje: 2023 = √(censo 2022 × estimativa 2024)) e marca `pop_ano_pib_interpolada = true`.
- `pib_per_capita` = `pib_mil_reais × 1000 / pop_ano_pib`.
- `cresc_pib_real_pct` = `(pib[ano_pib] / pib[ano_pib−2]) / Π(1 + ipca_mensal/100 nos 24 meses correspondentes) − 1`.
- `alerta_pib_atipico` = PIB per capita acima do percentil 99 nacional.
- Ranking:
  1. filtra elegíveis conforme `gold.parametros_ranking` ativo;
  2. `nota_x = 100 × percent_rank() over (order by indicador_x)` entre os elegíveis; mercado usa `ln(pop_recente)`;
  3. `nota_final` = soma ponderada; `posicao_brasil` e `posicao_uf` por `rank()`.
- `contexto_macro`: Selic = último valor do mês; dólar = média dos dias úteis; `ipca_12m` = produto móvel de 12 meses.

## 6. Carga incremental

Executada pelo n8n (instância na VPS) toda segunda-feira às 07:00 (America/Sao_Paulo), pelo workflow **Radar de Expansão · Atualização semanal** (`n8n/`). O workflow replica a lógica do `src/ingestao/carga.py` só com nós HTTP, Code e Postgres, e gera o mesmo hash de payload (JSON canônico com chaves ordenadas), então os dois caminhos nunca duplicam registros:

1. Para cada agregado do IBGE: `GET /api/v3/agregados/{id}/periodos` → compara com `select distinct periodo` já presente na bronze para aquele recurso → lista os períodos novos.
2. Para cada série do BCB: `dataInicial` = `max(data)` em `silver.fato_macro_diario` + 1 dia; `dataFinal` = hoje.
3. Ingere apenas o que é novo.
4. Se algo foi inserido: `select silver.refresh(); select gold.refresh();`.
5. Registra a execução em `silver.log_execucao` (início, fim, chamadas por recurso, registros novos, contagens da silver e da gold).

Reexecuções são seguras: a bronze é idempotente e os refresh reconstroem silver e gold a partir dela.

**Série 432 (Meta Selic):** o BCB publica datas **futuras** até a próxima reunião do Copom, e esses valores podem mudar. Por isso o incremental do BCB não parte da última data salva: ele relê os **últimos 45 dias até hoje**. A silver mantém, para cada data, a versão mais recente.

### 6.1 Dois caminhos de gravação na bronze

| Caminho | Quando | Como |
|---|---|---|
| Postgres direto | computador local, n8n | `DATABASE_URL` + psycopg |
| HTTPS (Supabase Data API) | ambientes sem acesso à porta 5432 | `public.ingerir_bronze` e `public.consultar_bronze`, funções `security definer` que só inserem ou consultam e exigem uma **chave de ingestão** (o banco guarda apenas o sha256 em `bronze.chave_ingestao`) |

Os dois caminhos gravam exatamente o mesmo registro; o script escolhe pelo `.env`.

## 7. Stack e execução

| Camada | Tecnologia |
|---|---|
| Linguagem | Python 3.11 |
| Ingestão | `requests`, `psycopg[binary]` 3, `python-dotenv` |
| Exploração | Jupyter + `pandas` |
| Banco | Supabase (PostgreSQL 15), schemas `bronze`, `silver`, `gold` |
| Transformação | funções PL/pgSQL versionadas em `sql/` |
| Orquestração | n8n (Schedule Trigger + Postgres + Execute Command/HTTP) |
| App | Streamlit + Plotly, deploy no Streamlit Cloud. Lê a gold pela Supabase Data API com a chave publicável (somente leitura; bronze e silver não são expostas) |
| Versionamento | Git + GitHub |

Como rodar:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # preencher DATABASE_URL
python -m src.ingestao.setup_db   # aplica sql/ em ordem (idempotente)
python -m src.ingestao.carga --modo inicial
python -m src.transformacao.refresh
streamlit run src/app/Home.py
```
