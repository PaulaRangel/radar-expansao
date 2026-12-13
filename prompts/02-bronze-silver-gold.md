# Etapas 2 a 5 — Exploração, Bronze, Silver e Gold

## Ingestão e infraestrutura
**Prompt:** "Cliente: clínicas odontológicas. A ideia é que você faça o máximo das tarefas e me reporte para revisão a cada fase." + aprovações: projeto Supabase novo e gratuito, liberar domínios das APIs, cadastrar a chave de ingestão.
**O que a IA entregou:**
- Projeto Supabase `radar-expansao` (sa-east-1), schemas bronze/silver/gold, `bronze.api_raw` append-only com trigger que bloqueia UPDATE/DELETE.
- `src/ingestao/` (config, clientes, bronze, carga, setup_db): lotes de 1 agregado × 1 período × 1 UF, retry com backoff, carga incremental comparando a API com a bronze.
- Gravação via HTTPS (funções `public.ingerir_bronze` e `public.consultar_bronze` com chave de ingestão), porque o ambiente da IA não alcança a porta 5432.
**Problemas encontrados e corrigidos durante a execução:**
- A Meta Selic (432) publica datas futuras até a próxima reunião do Copom → o incremental relê os últimos 45 dias em vez de partir da última data salva.
- O dólar (10813) em uma janela de 10 anos estourou o timeout 3× → janelas de 2 anos. O incremental recuperou só o que faltava (6 chamadas).
- `gold.refresh()` estourou o statement timeout na interpolação da população (subconsulta por município, O(n²)) → reescrito como uma agregação única.
- `round(double precision, int)` não existe no Postgres → cast para numeric nas notas.
**O que eu ajustei:** As decisões desta etapa foram de infraestrutura e de permissão. Optei por um projeto novo e gratuito no Supabase e liberei os domínios do IBGE, do Banco Central e do Supabase nas configurações do Claude, o que permitiu que a carga rodasse sem depender do meu computador. Quando o modo automático bloqueou o cadastro da chave de ingestão, entendi o motivo, já que a IA estaria concedendo acesso a si mesma, e autorizei de forma explícita, sabendo que essa chave só permite inserir e consultar dados na bronze e pode ser revogada apagando uma linha.

## Silver e Gold
**O que a IA entregou:** `sql/20_silver_ddl.sql`, `sql/21_silver_refresh.sql`, `sql/30_gold.sql`; 611 chamadas, 5.571 municípios, 122.554 fatos municipais, 6.129 fatos diários, 83 meses de IPCA; ranking com 1.137 municípios elegíveis.
**O que eu ajustei:** Não intervim no código desta etapa. Minha revisão recaiu sobre o resultado: foi ao olhar o primeiro top 10 que ficou evidente o problema do PIB per capita atípico, tratado na decisão seguinte.

## Decisão: PIB per capita atípico (parâmetros v2)
**Prompt:** IA apresentou 3 opções (excluir e listar à parte / limitar a nota de renda / só alertar). Escolhi "a".
**O que a IA entregou:** `gold.parametros_ranking` v2 com `excluir_pib_atipico`, view `gold.revisar_manualmente` (20 municípios), histórico de versões no prd.md §4.4.
**O que eu ajustei:** Diante das três saídas apresentadas, escolhi a opção (a): retirar do ranking automático os municípios com PIB per capita acima do percentil 99 e mantê-los numa lista de revisão manual. Com isso, o ranking deixa de premiar cidades cuja riqueza medida não chega à renda das famílias, sem descartá-las da análise, e a decisão fica registrada como uma nova versão dos parâmetros (v2), o que preserva a comparação com a versão anterior.
