# Radar de Expansão · Clínicas Odontológicas

> Lakehouse (bronze → silver → gold) que cruza dados do **IBGE** e do **Banco Central** para responder: *em quais municípios uma rede de clínicas odontológicas deve abrir as próximas unidades, e se este é o momento de investir.*

🚧 **Em construção.** Projeto Integrador da Fase 2 da Pós Tech em Engenharia de Dados & IA (Xperiun), feito individualmente como exercício.

## Documentação

| Documento | Conteúdo |
|---|---|
| [prd.md](prd.md) | Cliente, problema, perguntas de negócio e critérios do ranking |
| [spec.md](spec.md) | Arquitetura, endpoints, modelo de dados e regras de transformação |
| [agents.md](agents.md) | Regras para a IA trabalhar neste repositório |
| [prompts/](prompts/) | Registro do processo de construção com IA |

## Arquitetura

```
IBGE + BCB → Python (requests) → bronze (JSON bruto) → silver (estrela) → gold (ranking) → Streamlit
                                   ↑ n8n: atualização semanal automática
```

## Status

- [x] Planejamento (prd, spec, agents)
- [ ] Bronze
- [ ] Silver
- [ ] Gold
- [ ] n8n
- [ ] Streamlit
- [ ] Apresentação

<!-- Seções a completar: prints do app, link público, como rodar, "Como eu usei IA", English summary -->
