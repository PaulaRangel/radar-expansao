# Etapa 7 — Dashboard Streamlit

## Construção do app
**Prompt:** (continuação autônoma da Fase 4, enquanto a credencial do n8n e o repositório eram criados)
**O que a IA entregou:**
- A gold foi exposta para leitura na Supabase Data API (chave publicável, só leitura; bronze e silver continuam fechadas) → o app não precisa de senha de banco.
- `src/app/Home.py` + `dados.py`: cabeçalho com as 5 cidades recomendadas e o sinal de timing (resposta em 30 s), abas Ranking (barras empilhadas com a contribuição ponderada de cada critério + tabela + CSV), Ficha do município, Cenário econômico (3 gráficos separados, sem eixo duplo), Revisar manualmente e Método.
- Teste automatizado com `streamlit.testing.AppTest` (sem exceções, filtro por UF funcionando) e capturas de tela com Chrome headless (`docs/app_*.png`).
- Ajustes após olhar a tela: nomes longos quebravam nos cartões; ordem da legenda invertida.
**O que eu ajustei:** Publiquei o app no Streamlit Cloud. Na primeira tentativa fiz o deploy sem configurar os secrets e o app exibiu o aviso de configuração ausente; resolvi cadastrando a URL e a chave publicável nas configurações do app. Vale ressaltar que essa chave é somente de leitura e enxerga apenas a camada gold.

# Etapa 6 — Automação com n8n

## Workflow semanal
**Prompt:** (continuação autônoma; credencial Postgres criada por mim no n8n)
**O que a IA entregou:** workflow `Radar de Expansão · Atualização semanal` (14 nós, 2 grupos) criado pelo conector do n8n a partir de código SDK (`n8n/workflow_sdk.ts`). Teste manual: sucesso em 11 s, 2 chamadas ao BCB, 1 registro novo, silver e gold atualizadas, log gravado.
**Achado no teste:** a janela da Selic era idêntica à gravada pelo script Python e o n8n não duplicou → o hash canônico é o mesmo nos dois caminhos.
**Problemas:** a credencial não aparecia na primeira instância consultada (havia duas conexões de n8n); o n8n exigia "Ignore SSL Issues" para o certificado do Supabase.
**O que eu ajustei:** Corrigi uma premissa da IA sobre a infraestrutura: o n8n em n8n.rangelpower.com é a minha instância local, que não fica ligada o tempo todo, enquanto a instância da VPS é automacao.rangelpower.com. Criei a credencial do Postgres, que só conectou depois de ativar a opção de ignorar a validação do certificado SSL, e, no fim, ela foi criada na VPS, o que acabou sendo a escolha certa para um agendamento semanal. Depois do teste, publiquei o workflow, exportei o JSON e registrei o print da execução bem-sucedida. Por fim, autorizei o app do Claude no meu GitHub para que os commits pudessem ser enviados ao repositório.

## Identidade visual do dashboard
**Prompt:** "Antes de qualquer expansão, queria melhorar o visual. Há muito espaço em branco acima do título, os cards ficam desalinhados. Pode ter mais um pouco de cor, inspirado nos slides, por exemplo, criar uma logo para a SorriMais."
**O que a IA entregou:** logo original da SorriMais (dente com sorriso e um "+" em âmbar, `src/app/assets/`), faixa de cabeçalho em azul-marinho com a logo, tema do Streamlit com a paleta dos slides, os 5 cards em HTML com a mesma altura e alinhamento, o "momento para investir" em blocos com cor e palavra (nunca só cor), e uma paleta nova para o gráfico, validada para daltonismo. Conferido com capturas de tela: na primeira versão os cards quebravam em 4 + 1 e o título em duas linhas; corrigido.
**O que eu ajustei:** Identifiquei os problemas visuais na versão publicada (espaço em branco no topo e cards desalinhados) e pedi que a nova identidade seguisse a dos slides, incluindo uma logo para o cliente.

## Correções de layout após uso real
**Prompt:** "No monitor maior (28") os cards se ajustam bem, na tela do meu notebook, eles se esticam, fica estranho. Também em algumas páginas aparece o código em vez da imagem de seta e no próprio readme no github há uma aparente erro no layout."
**O que a IA entregou:** três correções com causa identificada. (1) O CSS trocava a fonte de todos os elementos do Streamlit, inclusive a fonte de ícones, por isso aparecia "keyboard_double_arrow_left" no lugar da seta; a fonte passou a ser herdada só a partir do app. (2) Os cards ficavam presos em 5 colunas; passaram a responder à largura da área principal (container queries): 5, 3 ou 2 por linha, com valores sem quebra. (3) O diagrama Mermaid do README usava `&#40;&#41;` em rótulos de seta; o GitHub converte isso em parênteses e o parser falha. O erro foi reproduzido localmente e os rótulos foram reescritos entre aspas, sem parênteses; README e spec validados com o parser do Mermaid. Conferido com capturas em largura de notebook e de monitor.
**O que eu ajustei:** Testei o app em duas telas diferentes e no GitHub e apontei os três problemas, que não apareciam no teste em uma única largura.
