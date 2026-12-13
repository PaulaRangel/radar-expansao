# Etapa 7 — Dashboard Streamlit

## Construção do app
**Prompt:** (continuação autônoma da Fase 4, enquanto a credencial do n8n e o repositório eram criados)
**O que a IA entregou:**
- A gold foi exposta para leitura na Supabase Data API (chave publicável, só leitura; bronze e silver continuam fechadas) → o app não precisa de senha de banco.
- `src/app/Home.py` + `dados.py`: cabeçalho com as 5 cidades recomendadas e o sinal de timing (resposta em 30 s), abas Ranking (barras empilhadas com a contribuição ponderada de cada critério + tabela + CSV), Ficha do município, Cenário econômico (3 gráficos separados, sem eixo duplo), Revisar manualmente e Método.
- Teste automatizado com `streamlit.testing.AppTest` (sem exceções, filtro por UF funcionando) e capturas de tela com Chrome headless (`docs/app_*.png`).
- Ajustes após olhar a tela: nomes longos quebravam nos cartões; ordem da legenda invertida.
**O que eu ajustei:** _(preencher)_
