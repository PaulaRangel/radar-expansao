# Etapa 7 — Dashboard Streamlit

## Construção do app
**Prompt:** (continuação autônoma da Fase 4, enquanto a credencial do n8n e o repositório eram criados)
**O que a IA entregou:**
- A gold foi exposta para leitura na Supabase Data API (chave publicável, só leitura; bronze e silver continuam fechadas) → o app não precisa de senha de banco.
- `src/app/Home.py` + `dados.py`: cabeçalho com as 5 cidades recomendadas e o sinal de timing (resposta em 30 s), abas Ranking (barras empilhadas com a contribuição ponderada de cada critério + tabela + CSV), Ficha do município, Cenário econômico (3 gráficos separados, sem eixo duplo), Revisar manualmente e Método.
- Teste automatizado com `streamlit.testing.AppTest` (sem exceções, filtro por UF funcionando) e capturas de tela com Chrome headless (`docs/app_*.png`).
- Ajustes após olhar a tela: nomes longos quebravam nos cartões; ordem da legenda invertida.
**O que eu ajustei:** _(preencher)_

# Etapa 6 — Automação com n8n

## Workflow semanal
**Prompt:** (continuação autônoma; credencial Postgres criada por mim no n8n)
**O que a IA entregou:** workflow `Radar de Expansão · Atualização semanal` (14 nós, 2 grupos) criado pelo conector do n8n a partir de código SDK (`n8n/workflow_sdk.ts`). Teste manual: sucesso em 11 s, 2 chamadas ao BCB, 1 registro novo, silver e gold atualizadas, log gravado.
**Achado no teste:** a janela da Selic era idêntica à gravada pelo script Python e o n8n não duplicou → o hash canônico é o mesmo nos dois caminhos.
**Problemas:** a credencial não aparecia na primeira instância consultada (havia duas conexões de n8n); o n8n exigia "Ignore SSL Issues" para o certificado do Supabase.
**O que eu ajustei:** _(preencher)_
