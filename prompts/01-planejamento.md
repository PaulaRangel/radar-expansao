# Etapa 1 — Planejamento

## Leitura do desafio e caminho de execução
**Prompt:** "Usando o Chrome, navegue na página do app.xperiun na minha Pós Tech em Engenharia de Dados, acesse o Data Challenge da fase 2 e proponha um caminho de execução."
**O que a IA entregou:** leitura completa do enunciado no portal e um plano em 8 etapas, com a sugestão de separar o ranking (diferencia municípios) do sinal macro (Selic, IPCA e dólar são iguais para todos e respondem "quando expandir", não "onde").
**O que eu ajustei:** Usei o plano como ponto de partida e defini, desde o início, o modo de trabalho: a IA executaria o máximo possível e eu revisaria cada fase antes de seguir. Como não participo de um squad, essa divisão me permitiu testar, na prática, o que o próprio desafio propõe, isto é, construir com a IA como parceira, mantendo comigo as decisões que dependem de julgamento.

## Escolha do cliente e documentos de planejamento
**Prompt:** "Cliente: clínicas odontológicas. A ideia é que você faça o máximo das tarefas e me reporte para revisão a cada fase."
**O que a IA entregou:**
- Verificação dos períodos reais das APIs antes de escrever o spec. Achado: a estimativa de população (6579) não tem 2022 nem 2023, mas o PIB mais recente é de 2023. Solução proposta: trazer o Censo 2022 (agregado 4709) e interpolar a população de 2023.
- Também: medir crescimento a partir do Censo 2022, porque as estimativas de 2021 e anteriores foram superestimadas.
- `prd.md` (cliente fictício SorriMais, 5 perguntas, 4 critérios com pesos, filtro de 30 a 500 mil hab., sinal de timing), `spec.md` (arquitetura, endpoints, ~606 chamadas, modelo das 3 camadas, regras, incremental), `agents.md`, estrutura de pastas.
**O que eu ajustei:** Escolhi clínicas odontológicas como cliente. Revisei o prd.md, o spec.md e o agents.md e segui adiante sem alterar o conteúdo nesta etapa. As mudanças vieram depois, à medida que os próprios dados mostraram o que o planejamento não havia previsto, como o tratamento do PIB atípico (ver 02).
