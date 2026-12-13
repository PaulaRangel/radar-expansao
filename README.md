# Radar de Expansão · Clínicas Odontológicas

> Lakehouse (bronze → silver → gold) que cruza dados públicos do **IBGE** e do **Banco Central** para responder a uma pergunta de negócio: *em quais municípios uma rede de clínicas odontológicas deve abrir as próximas unidades, e este é o momento de investir?*

Projeto Integrador da Fase 2 da Pós Tech em Engenharia de Dados & IA (Xperiun), feito individualmente e construído com IA como parceira de desenvolvimento.

🔗 **App:** https://radar-expansao-2oubyzpavqgym7vvyd29ms.streamlit.app/ · **Pitch (PDF):** [docs/pitch_radar_expansao.pdf](docs/pitch_radar_expansao.pdf)

![Dashboard](docs/app_home.png)

## O problema

A **SorriMais Odontologia** (cliente fictício) opera em capitais e quer abrir 5 unidades fora delas em 2027. Hoje a escolha é feita por indicação e percepção. O Radar troca o "achismo" por um ranking comparável entre todos os 5.571 municípios, com critérios e pesos explícitos, e separa duas perguntas que costumam se misturar:

- **Onde** abrir: ranking por município (renda, crescimento, tamanho de mercado e dinamismo econômico).
- **Quando** abrir: sinal de timing com Selic, IPCA e dólar. Esses indicadores são iguais para todo o país, então não entram na nota dos municípios.

Detalhes em [prd.md](prd.md).

## Resultado (parâmetros v2, dez/2026)

| # | Município | Nota |
|---|---|---|
| 1 | Dourados (MS) | 92,1 |
| 2 | Rio Verde (GO) | 90,0 |
| 3 | Luís Eduardo Magalhães (BA) | 88,8 |
| 4 | Jaraguá do Sul (SC) | 88,1 |
| 5 | Aracruz (ES) | 87,9 |

Momento para investir: **neutro**. A Selic caiu 1,25 p.p. em 12 meses (favorável), o IPCA está em 4,82% e subindo (desfavorável) e o dólar subiu 4% (neutro).

20 municípios com PIB per capita atípico (royalties de petróleo, refinarias, polos industriais) ficam numa lista de **revisão manual**: Maricá, por exemplo, teria ficado em 1º com um PIB per capita de R$ 656 mil que não reflete a renda das famílias.

## Arquitetura

```mermaid
flowchart LR
    IBGE["API IBGE"] --> ING
    BCB["API BCB (SGS)"] --> ING
    ING["Python · src/ingestao<br/>carga inicial"] --> BRZ
    N8N["n8n · toda segunda 07:00<br/>carga incremental"] --> BRZ
    BRZ[("bronze<br/>JSON como veio<br/>append-only")] -->|"silver.refresh"| SLV[("silver<br/>modelo estrela")]
    SLV -->|"gold.refresh"| GLD[("gold<br/>ranking, indicadores,<br/>contexto macro")]
    GLD -->|"Data API, somente leitura"| APP["Streamlit"]
```

| Camada | O que guarda |
|---|---|
| **bronze** | `api_raw`: cada resposta das APIs exatamente como veio (jsonb), com fonte, endpoint, parâmetros e data de ingestão. Um trigger bloqueia UPDATE/DELETE; a ingestão é idempotente (hash do payload). |
| **silver** | Dimensões `regiao`, `uf`, `municipio`, `calendario`; fatos `indicador_municipal` (população, Censo 2022, PIB), `macro_diario` (Selic, dólar) e `macro_mensal` (IPCA). Cada fato guarda o `bronze_id` de origem. |
| **gold** | `indicadores_municipio`, `ranking_expansao`, `contexto_macro`, `parametros_ranking`, views `sinal_timing` e `revisar_manualmente`. |

Toda a lógica de transformação está em SQL versionado ([sql/](sql/)). Detalhes em [spec.md](spec.md).

### Três cuidados com os dados que o enunciado não mencionava

1. **Lacuna de população:** a estimativa do IBGE (tabela 6579) não tem 2022 nem 2023, mas o PIB mais recente é de 2023. A população de 2023 é interpolada entre o Censo 2022 (tabela 4709) e a estimativa de 2024.
2. **Estimativas superestimadas:** as estimativas anteriores ao Censo 2022 ficaram acima da população real; o crescimento é medido a partir do Censo.
3. **Selic com datas futuras:** a série 432 publica valores até a próxima reunião do Copom, e eles podem mudar. A carga incremental relê sempre os últimos 45 dias.

## Automação

Workflow n8n [`n8n/radar_expansao_atualizacao_semanal.json`](n8n/radar_expansao_atualizacao_semanal.json): toda segunda às 07:00, compara os períodos publicados pelo IBGE e pelo BCB com o que já está na bronze, busca só o que é novo, grava e, se houve dado novo, reconstrói silver e gold. Cada execução fica registrada em `silver.log_execucao`.

![Execução do n8n](n8n/execucao_sucesso.png)

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                       # DATABASE_URL do Supabase (Session pooler)
python -m src.ingestao.setup_db            # cria schemas, tabelas e funções (sql/)
python -m src.ingestao.carga               # 1ª execução = carga inicial (~614 chamadas); depois, incremental
psql "$DATABASE_URL" -c "select silver.refresh(); select gold.refresh();"
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # URL + chave publicável
streamlit run src/app/Home.py
```

Stack: Python 3.11 (requests, psycopg), Supabase (PostgreSQL), n8n, Streamlit + Plotly.

## Como eu usei IA neste projeto

O projeto foi construído com o Claude como parceiro de desenvolvimento, seguindo as regras do [agents.md](agents.md): documentos primeiro, nenhuma alteração na bronze, credenciais só no `.env`, spec atualizado junto com o código. O registro completo, com o que a IA entregou e o que eu ajustei em cada etapa, está em [prompts/](prompts/).

Alguns momentos em que a revisão humana mudou o rumo:

- **Decisão de negócio:** a IA mostrou que 9 dos 50 primeiros do ranking tinham PIB inflado por petróleo e indústria e propôs três tratamentos; escolhi excluí-los do ranking automático e listá-los para revisão manual (parâmetros v2).
- **Erros reais corrigidos durante a execução:** timeout do BCB com janela de 10 anos, uma função da gold com custo quadrático que estourou o tempo limite do banco, tipos numéricos no ranking. Cada um está documentado em `prompts/`.
- **Validação cruzada:** o hash do payload calculado pelo Python e pelo n8n é o mesmo; um teste mostrou que o n8n reconheceu um registro já gravado pelo script e não o duplicou.

## English summary

A bronze/silver/gold lakehouse on Supabase (PostgreSQL) that ingests Brazilian public data from IBGE (population, 2022 Census, municipal GDP, inflation) and the Central Bank (policy rate, USD/BRL), ranks 5,571 municipalities for a dental-clinic chain's expansion, and separates *where* to expand (municipal ranking) from *when* (macro timing signal). Python handles the initial load, an n8n workflow keeps all three layers updated weekly, and a Streamlit app reads only the gold layer through a read-only API. Built with AI as a development partner; every prompt and human correction is logged in `prompts/`.
