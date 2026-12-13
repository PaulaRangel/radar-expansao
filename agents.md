# agents.md — Regras da casa para a IA

Este arquivo vale para qualquer assistente de IA que trabalhe neste repositório (Claude, Claude Code, Cursor, ChatGPT). O `CLAUDE.md` na raiz aponta para cá.

## 1. Antes de qualquer tarefa

1. Leia [`prd.md`](prd.md) e [`spec.md`](spec.md). Se a tarefa contradiz um dos dois, **pare e pergunte** em vez de escolher sozinho.
2. Identifique a camada afetada (bronze, silver, gold, app, orquestração) e leia os arquivos dela antes de editar.
3. Para tarefas com mais de um arquivo, apresente um plano curto (arquivos e o que muda) antes de escrever código.

## 2. Estrutura de pastas

```
radar-expansao/
├── README.md            visão geral, como rodar, "Como usei IA"
├── prd.md               o que e por quê (negócio)
├── spec.md              como (arquitetura, modelo, regras)
├── agents.md            este arquivo
├── CLAUDE.md            ponteiro para agents.md
├── prompts/             registro dos prompts por etapa (ver §7)
├── notebooks/           exploração das APIs; nunca é código de produção
├── sql/                 DDL e funções, numerados e idempotentes
│   ├── 00_schemas.sql
│   ├── 10_bronze.sql
│   ├── 20_silver_ddl.sql
│   ├── 21_silver_refresh.sql
│   ├── 30_gold_ddl.sql
│   ├── 31_gold_refresh.sql
│   └── seeds/
├── src/
│   ├── ingestao/        clientes das APIs + gravação na bronze
│   ├── transformacao/   chamada dos refresh e checagens
│   └── app/             Streamlit (lê apenas a gold)
├── n8n/                 workflow exportado (.json) + prints de execução
├── docs/                imagens, diagrama, slides
├── requirements.txt
├── .env.example
└── .gitignore
```

## 3. Convenções de nomes

| Item | Padrão | Exemplo |
|---|---|---|
| Schemas | camada, minúsculo | `bronze`, `silver`, `gold` |
| Tabelas de dimensão | `dim_<entidade>` singular | `silver.dim_municipio` |
| Tabelas de fato | `fato_<assunto>` | `silver.fato_macro_diario` |
| Tabelas gold | nome de negócio, sem prefixo | `gold.ranking_expansao` |
| Colunas | `snake_case`, português, sem acento | `pib_per_capita`, `cod_municipio` |
| Códigos | prefixo `cod_` | `cod_uf` |
| Booleanas | prefixo `eh_` / `tem_` ou adjetivo | `eh_capital`, `alerta_pib_atipico` |
| Percentuais | sufixo `_pct` ou `_aa` (a.a.) | `cresc_pop_aa` |
| Arquivos SQL | `NN_<camada>_<tipo>.sql` | `21_silver_refresh.sql` |
| Python | módulos e funções `snake_case`, classes `PascalCase` | `buscar_agregado()` |

Idioma: código, nomes e comentários em **português** (o domínio é brasileiro). README com seção em inglês.

## 4. Sempre

- Ler `prd.md` e `spec.md` antes de começar.
- Gravar na bronze **o JSON exatamente como a API devolveu**.
- Dividir chamadas do IBGE em 1 agregado × 1 variável × 1 período × 1 UF.
- Usar timeout e retry em toda chamada HTTP.
- Ler credenciais apenas de variáveis de ambiente (`DATABASE_URL` etc.).
- Escrever SQL idempotente (`create ... if not exists`, `create or replace`, `on conflict`).
- Manter `bronze_id` nos fatos da silver para rastreabilidade.
- Atualizar `spec.md` no **mesmo commit** quando mudar tabela, coluna, endpoint ou regra.
- Atualizar `prd.md` quando mudar critério, peso ou filtro do ranking.
- Registrar em `prompts/` o prompt relevante da etapa (ver §7).
- Validar contagens após uma carga (ex.: 5.570 municípios em `dim_municipio`).

## 5. Nunca

- Executar `UPDATE`, `DELETE` ou `TRUNCATE` em `bronze.*`.
- Transformar, filtrar ou "limpar" dados na ingestão.
- Colocar chave, senha ou string de conexão no código, em notebooks com output salvo ou em commits.
- Pedir ao IBGE vários anos, variáveis ou o Brasil inteiro em uma única chamada.
- Fazer o Streamlit ler a silver ou a bronze. O app consome **somente gold**.
- Criar tabela na gold que não responda a uma pergunta do `prd.md`.
- Alterar pesos do ranking direto no código: eles vivem em `gold.parametros_ranking`.
- Inventar código de série, agregado ou variável. Verificar no endpoint `/metadados` ou na documentação.
- Fazer commit de `.env`, `__pycache__`, `.venv` ou outputs de notebook com dados.

## 6. Commits

[Conventional Commits](https://www.conventionalcommits.org/pt-br/) em português, imperativo, até 72 caracteres:

```
<tipo>(<escopo>): <descrição>
```

| Tipo | Uso |
|---|---|
| `feat` | nova funcionalidade |
| `fix` | correção |
| `docs` | prd, spec, agents, README, prompts |
| `refactor` | mudança sem alterar comportamento |
| `chore` | configuração, dependências |
| `test` | checagens e testes |

Escopos: `bronze`, `silver`, `gold`, `ingestao`, `app`, `n8n`, `docs`.

Exemplos: `feat(bronze): ingere PIB municipal em lotes por UF` · `docs(spec): documenta interpolação da população 2023`

Um commit por unidade lógica de trabalho. Nada de um commit único "projeto final".

## 7. Registro de prompts

Um arquivo por etapa em `prompts/NN-etapa.md`, com uma seção por prompt relevante:

```markdown
## <título curto>
**Prompt:** (texto enviado à IA)
**O que a IA entregou:** (resumo + arquivos/commits)
**O que eu ajustei:** (correções, decisões humanas, o que a IA errou)
```

O campo "O que eu ajustei" registra apenas decisões e intervenções reais da pessoa responsável. Pode ser redigido pela IA, a pedido dela, a partir do que ficou registrado na conversa, mas nunca inventa ajustes e é sempre revisado por ela.
