# PRD — Radar de Expansão · Rede de Clínicas Odontológicas

> Product Requirements Document. Define **o que** o cliente precisa e **por quê**.
> O **como** está em [`spec.md`](spec.md). Regras para a IA em [`agents.md`](agents.md).

| Campo | Valor |
|---|---|
| Produto | Radar de Expansão (Bússola Pública) |
| Vertical | Rede de clínicas odontológicas (cliente fictício: **SorriMais Odontologia**) |
| Responsável | Ana Paula Rangel |
| Versão | 1.1 — dez/2026 (parâmetros do ranking: v2) |
| Status | Em revisão |

---

## 1. Cliente

A **SorriMais Odontologia** é uma rede de clínicas que hoje opera em capitais e regiões metropolitanas. O plano para 2027 é abrir **5 unidades fora das capitais**. Cada unidade tem:

- ticket médio alto em implantes, ortodontia e estética, com parte da receita vinda de **pagamento particular e parcelado** (sensível a renda e a juros);
- **equipamentos majoritariamente importados** (scanner intraoral, autoclave, cadeiras, raio-X digital, implantes), cujo custo segue o dólar;
- maturação de 18 a 24 meses, o que favorece cidades **em crescimento**, não apenas grandes.

Quem usa o produto: o **diretor de expansão**, que precisa levar ao conselho uma lista curta de cidades com justificativa.

## 2. Problema atual

A escolha de cidades é feita por indicação de franqueados e percepção ("a cidade está crescendo"). Não há:

- critério comparável entre cidades de estados diferentes;
- leitura de **timing** (o momento econômico favorece investir agora?);
- registro de por que uma cidade foi escolhida, o que impede aprender com acertos e erros.

## 3. Perguntas de negócio

O projeto responde, nesta ordem de prioridade:

| # | Pergunta | Onde é respondida |
|---|---|---|
| P1 | **Quais 5 municípios (fora das capitais) são os melhores candidatos para novas clínicas em 2027?** | `gold.ranking_expansao` |
| P2 | Quais são os 10 melhores candidatos **dentro de um estado ou região** escolhido? | `gold.ranking_expansao` (posição na UF) |
| P3 | Quais cidades médias (30 a 500 mil hab.) têm **PIB per capita acima da média do próprio estado**? | `gold.indicadores_municipio` |
| P4 | Quais municípios mais **cresceram em população** desde o Censo 2022? | `gold.indicadores_municipio` |
| P5 | O momento favorece expandir agora ou esperar? (Selic, IPCA e dólar nos últimos 12 meses) | `gold.contexto_macro` |

## 4. Critérios do ranking

### 4.1 Filtro de elegibilidade

Um município só entra no ranking se:

- tiver **população estimada mais recente entre 30.000 e 500.000 habitantes** (abaixo disso não sustenta uma clínica com ticket alto; acima, o mercado é de capital e já está saturado pela concorrência);
- **não for capital** de UF (a rede já está lá);
- tiver todos os indicadores dos critérios disponíveis (sem nulos);
- **não tiver PIB per capita atípico** (acima do percentil 99 nacional). *(Incluído na v2 — ver §4.4.)*

### 4.2 Critérios e pesos

Cada critério vira uma nota de 0 a 100 por **percentil nacional** entre os municípios elegíveis. A nota final é a média ponderada.

| Critério | Indicador | Peso | Por que importa para clínicas odontológicas |
|---|---|---|---|
| **Renda** | PIB per capita (ano mais recente do PIB) | **35%** | Tratamentos particulares e parcelados dependem de poder de compra. É o melhor proxy de renda disponível por município nas duas fontes. |
| **Crescimento** | Crescimento populacional anualizado, Censo 2022 → estimativa mais recente | **30%** | Cidades que crescem trazem famílias novas sem dentista de referência e mercado que ainda não está ocupado. |
| **Tamanho de mercado** | População estimada mais recente (escala log) | **20%** | Dentro da faixa elegível, mais gente significa mais pacientes potenciais. Log evita que as cidades de 450 mil dominem só pelo tamanho. |
| **Dinamismo econômico** | Crescimento **real** do PIB municipal nos 2 últimos anos disponíveis, deflacionado pelo IPCA | **15%** | Distingue economia local em expansão de economia estagnada, mesmo com renda semelhante. |

> **Decisão de desenho:** Selic, IPCA e dólar **não entram na nota**. São iguais para todos os municípios e não ajudam a diferenciar cidades. Eles respondem a outra pergunta (P5: *quando* expandir) e aparecem como um painel de timing separado.

### 4.3 Sinal de timing (P5)

| Indicador | Leitura favorável à expansão | Leitura desfavorável |
|---|---|---|
| Meta Selic — variação em 12 meses | Caindo ou estável (financiamento de pacientes e da obra mais barato) | Subindo |
| IPCA acumulado 12 meses | Dentro da meta (≤ 4,5%) e desacelerando | Acima da meta ou acelerando |
| Dólar — variação em 12 meses | Estável ou em queda (equipamentos importados mais baratos) | Alta acima de 10% |

O painel mostra cada indicador com seta e cor, e uma frase-resumo: *"Momento favorável / neutro / desfavorável para investir em novas unidades"*.

### 4.4 Histórico de versões dos parâmetros

| Versão | Mudança | Motivo |
|---|---|---|
| v1 | Pesos 35/30/20/15, filtro 30–500 mil hab., sem capitais | Versão inicial |
| v2 | Exclui do ranking principal os municípios com PIB per capita acima do p99 nacional; eles vão para a lista **"revisar manualmente"** (`gold.revisar_manualmente`) | Na v1, 9 dos 50 primeiros tinham PIB inflado por royalties de petróleo, refinaria ou polo industrial (Maricá ficou em 1º com R$ 656 mil per capita). Para tratamento particular, esse PIB não vira renda das famílias. |

## 5. Escopo

**Dentro do escopo (v1)**

- Todos os 5.570 municípios, com dados do IBGE (população, Censo 2022, PIB) e do Banco Central (Selic, câmbio), mais o IPCA do IBGE.
- Lakehouse com bronze, silver e gold no Supabase (PostgreSQL).
- Atualização automática semanal via n8n.
- Dashboard em Streamlit com ranking, ficha do município, contexto macro e explicação do método.

**Fora do escopo (candidatos à v2)**

- **Concorrência:** número de dentistas e consultórios por município (CNES / DataSUS). É o critério que mais falta, mas exige uma terceira fonte.
- Renda domiciliar e classes sociais (Censo 2022, resultados de rendimento).
- Dados de planos odontológicos (ANS).
- Análise intramunicipal (bairros) e geolocalização de pontos.
- Previsão de faturamento por unidade.

## 6. Critérios de sucesso

O projeto é considerado bem-sucedido quando:

1. o diretor de expansão abre o link e, **em até 30 segundos**, identifica as 5 cidades recomendadas e o motivo de cada uma (notas por critério visíveis);
2. qualquer número da gold pode ser **rastreado até o registro bruto** que o originou na bronze (`bronze_id`);
3. o pipeline roda do início ao fim sem intervenção, e o workflow do n8n registra ao menos **uma execução agendada bem-sucedida** que detectou e carregou dado novo (ou confirmou que não havia);
4. mudar um peso do ranking exige alterar **um único lugar** (`gold.parametros_ranking`) e atualizar este documento;
5. o ranking passa num teste de sanidade: nenhum município com população fora da faixa ou capital aparece entre os elegíveis.

## 7. Premissas e limitações conhecidas

- **PIB com defasagem:** o PIB dos Municípios mais recente é de 2023. A renda medida reflete 2023, não o ano corrente.
- **Lacuna de população em 2022–2023:** a série de estimativas (agregado 6579) não tem 2022 nem 2023. Para o PIB per capita de 2023, a população de 2023 é **interpolada geometricamente** entre o Censo 2022 e a estimativa de 2024. Isso é sinalizado na gold.
- **Estimativas antigas superestimadas:** as estimativas de 2021 e anteriores foram feitas antes do Censo 2022 e ficaram acima da população real em muitos municípios. Por isso o crescimento é medido **a partir do Censo 2022**, e não de 2021.
- **PIB per capita ≠ renda das famílias:** municípios com grandes indústrias, mineração ou usinas têm PIB per capita inflado. O dashboard mostra um alerta quando o PIB per capita está acima do percentil 99. Tratamento mais fino fica para a v2.
