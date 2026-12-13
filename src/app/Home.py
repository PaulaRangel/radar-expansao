"""Radar de Expansão · SorriMais Odontologia — dashboard Streamlit (lê apenas a gold).

Rodar localmente:  streamlit run src/app/Home.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dados import ler  # noqa: E402

st.set_page_config(page_title="Radar de Expansão · Clínicas Odontológicas", page_icon="🦷", layout="wide")

# Paleta categórica de referência (ordem fixa; validada para barras adjacentes)
COR = {"renda": "#257de0", "crescimento": "#f47230", "mercado": "#00b894", "dinamismo": "#f2a600"}
TEXTO_2 = "#666666"
GRADE = "rgba(0,0,0,0.08)"
LEITURA = {"favoravel": ("🟢", "favorável"), "neutro": ("🟡", "neutro"), "desfavoravel": ("🔴", "desfavorável")}


def fmt_num(v, casas=0):
    if pd.isna(v):
        return "—"
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_pct(v, casas=1, sinal=True):
    if pd.isna(v):
        return "—"
    s = f"{v:+.{casas}f}" if sinal else f"{v:.{casas}f}"
    return s.replace(".", ",") + "%"


# ------------------------------------------------------------------ dados
ranking = ler("ranking_expansao", "posicao_brasil.asc")
indicadores = ler("indicadores_municipio")
macro = ler("contexto_macro", "ano_mes.asc")
timing = ler("sinal_timing")
revisar = ler("revisar_manualmente")
params = ler("parametros_ranking")
p = params[params["ativo"]].iloc[0]
pesos = {"renda": float(p["peso_renda"]), "crescimento": float(p["peso_crescimento"]),
         "mercado": float(p["peso_mercado"]), "dinamismo": float(p["peso_dinamismo"])}
ano_pop = int(indicadores["ano_pop_recente"].dropna().iloc[0])
ano_pib = int(indicadores["ano_pib"].dropna().iloc[0])

# ------------------------------------------------------------------ filtros (sidebar)
with st.sidebar:
    st.header("Filtros")
    regioes = sorted(ranking["regiao"].unique())
    f_regiao = st.multiselect("Região", regioes, placeholder="Todas")
    ufs_disp = sorted(ranking[ranking["regiao"].isin(f_regiao)]["uf"].unique() if f_regiao else ranking["uf"].unique())
    f_uf = st.multiselect("Estado", ufs_disp, placeholder="Todos")
    top_n = st.slider("Quantos municípios no gráfico", 5, 30, 15)
    st.caption(f"Parâmetros do ranking: **{p['versao']}** · população {ano_pop} · PIB {ano_pib}")

filtro = ranking.copy()
if f_regiao:
    filtro = filtro[filtro["regiao"].isin(f_regiao)]
if f_uf:
    filtro = filtro[filtro["uf"].isin(f_uf)]
filtro = filtro.sort_values("nota_final", ascending=False).reset_index(drop=True)
filtro["posicao_filtro"] = filtro.index + 1
escopo = ", ".join(f_uf) if f_uf else (", ".join(f_regiao) if f_regiao else "Brasil")

# ------------------------------------------------------------------ cabeçalho: a resposta em 30 segundos
st.title("Radar de Expansão · SorriMais Odontologia")
st.markdown(f"**Onde abrir as próximas 5 clínicas** — melhores municípios fora das capitais, "
            f"de {fmt_num(p['pop_min'])} a {fmt_num(p['pop_max'])} habitantes · escopo: **{escopo}**")

top5 = filtro.head(5)
cols = st.columns(5)
for c, (_, r) in zip(cols, top5.iterrows()):
    with c, st.container(border=True):
        st.caption(f"#{r['posicao_filtro']}  ·  nota {fmt_num(r['nota_final'], 1)}")
        st.markdown(f"**{r['municipio']} ({r['uf']})**")
        st.caption(f"{fmt_num(r['pop_recente'])} hab. · PIB/hab. R$ {fmt_num(r['pib_per_capita'] / 1000)} mil · "
                   f"pop. {fmt_pct(r['cresc_pop_aa'], 2)} a.a.")

t = timing.iloc[0]
ic, txt = LEITURA[t["resumo"]]
st.markdown(f"##### {ic} Momento para investir: **{txt}**")
m1, m2, m3 = st.columns(3)
for col, rot, val, var, leit, nota in [
    (m1, "Meta Selic", fmt_pct(t["selic_meta_fim_mes"], 2, False), f"{fmt_num(t['selic_var_12m_pp'], 2)} p.p. em 12 meses",
     t["leitura_selic"], "Juro menor barateia o financiamento da obra e o parcelamento dos pacientes."),
    (m2, "IPCA 12 meses", fmt_pct(t["ipca_12m"], 2, False), f"era {fmt_pct(t['ipca_12m_3m_antes'], 2, False)} três meses antes",
     t["leitura_ipca"], "Inflação acima de 4,5% e subindo pressiona custos e o orçamento das famílias."),
    (m3, "Dólar (média do mês)", f"R$ {fmt_num(t['dolar_medio_mes'], 2)}", f"{fmt_pct(t['dolar_var_12m_pct'])} em 12 meses",
     t["leitura_dolar"], "Scanner intraoral, autoclave e implantes são importados."),
]:
    i2, l2 = LEITURA[leit]
    col.metric(rot, val, var, delta_color="off", help=nota)
    col.caption(f"{i2} {l2}")

st.divider()

aba_rank, aba_mun, aba_macro, aba_rev, aba_met = st.tabs(
    ["Ranking", "Ficha do município", "Cenário econômico", f"Revisar manualmente ({len(revisar)})", "Como o ranking é calculado"])

# ------------------------------------------------------------------ ranking
with aba_rank:
    dados = filtro.head(top_n).iloc[::-1]
    nomes = [f"{r.municipio} ({r.uf})" for r in dados.itertuples()]
    fig = go.Figure()
    rotulos = {"renda": "Renda", "crescimento": "Crescimento", "mercado": "Tamanho de mercado", "dinamismo": "Dinamismo"}
    colunas = {"renda": "nota_renda", "crescimento": "nota_crescimento", "mercado": "nota_mercado", "dinamismo": "nota_dinamismo"}
    for k in ["renda", "crescimento", "mercado", "dinamismo"]:
        contrib = dados[colunas[k]] * pesos[k]
        fig.add_bar(y=nomes, x=contrib, orientation="h", name=f"{rotulos[k]} ({pesos[k]:.0%})",
                    marker=dict(color=COR[k], line=dict(color="white", width=2)),
                    customdata=dados[colunas[k]],
                    hovertemplate=f"<b>%{{y}}</b><br>{rotulos[k]}: nota %{{customdata:.1f}} × {pesos[k]:.0%} = %{{x:.1f}} pts<extra></extra>")
    fig.add_scatter(y=nomes, x=dados["nota_final"], mode="text", text=[fmt_num(v, 1) for v in dados["nota_final"]],
                    textposition="middle right", textfont=dict(color=TEXTO_2, size=12), showlegend=False, hoverinfo="skip")
    fig.update_layout(barmode="stack", height=max(360, 28 * len(dados) + 120), margin=dict(l=10, r=40, t=40, b=10),
                      legend=dict(orientation="h", y=1.06, x=0, title=None, traceorder="normal"), plot_bgcolor="white",
                      xaxis=dict(title="Nota final (0–100) = soma das contribuições ponderadas", range=[0, 105],
                                 gridcolor=GRADE, zeroline=False),
                      yaxis=dict(tickfont=dict(size=12)), bargap=0.35, hoverlabel=dict(bgcolor="white"))
    st.subheader(f"Top {min(top_n, len(filtro))} — {escopo}")
    st.caption("Cada barra mostra quanto cada critério contribuiu para a nota final. Passe o mouse para ver a nota de cada critério.")
    st.plotly_chart(fig, width="stretch")

    tabela = filtro[["posicao_filtro", "posicao_brasil", "municipio", "uf", "regiao", "pop_recente", "pib_per_capita",
                     "cresc_pop_aa", "cresc_pib_real_pct", "nota_renda", "nota_crescimento", "nota_mercado",
                     "nota_dinamismo", "nota_final"]]
    st.dataframe(tabela, hide_index=True, width="stretch", column_config={
        "posicao_filtro": st.column_config.NumberColumn("#", width="small"),
        "posicao_brasil": st.column_config.NumberColumn("# Brasil", width="small"),
        "municipio": "Município", "uf": "UF", "regiao": "Região",
        "pop_recente": st.column_config.NumberColumn(f"População {ano_pop}", format="localized"),
        "pib_per_capita": st.column_config.NumberColumn(f"PIB/hab. {ano_pib} (R$)", format="localized"),
        "cresc_pop_aa": st.column_config.NumberColumn("Cresc. pop. (% a.a.)", format="%.2f"),
        "cresc_pib_real_pct": st.column_config.NumberColumn("Cresc. PIB real 2 anos (%)", format="%.1f"),
        "nota_renda": st.column_config.ProgressColumn("Renda", min_value=0, max_value=100, format="%.0f"),
        "nota_crescimento": st.column_config.ProgressColumn("Crescimento", min_value=0, max_value=100, format="%.0f"),
        "nota_mercado": st.column_config.ProgressColumn("Mercado", min_value=0, max_value=100, format="%.0f"),
        "nota_dinamismo": st.column_config.ProgressColumn("Dinamismo", min_value=0, max_value=100, format="%.0f"),
        "nota_final": st.column_config.NumberColumn("Nota final", format="%.1f"),
    })
    st.download_button("Baixar ranking (CSV)", tabela.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                       "ranking_expansao.csv", "text/csv")

# ------------------------------------------------------------------ ficha do município
with aba_mun:
    opcoes = indicadores.sort_values(["uf", "municipio"])
    rotulo = {r.cod_municipio: f"{r.municipio} ({r.uf})" for r in opcoes.itertuples()}
    padrao = int(filtro.iloc[0]["cod_municipio"]) if len(filtro) else int(opcoes.iloc[0]["cod_municipio"])
    cod = st.selectbox("Município", list(rotulo), index=list(rotulo).index(padrao), format_func=rotulo.get)
    i = indicadores[indicadores["cod_municipio"] == cod].iloc[0]
    rk = ranking[ranking["cod_municipio"] == cod]

    if len(rk):
        r = rk.iloc[0]
        st.success(f"**#{int(r['posicao_brasil'])} no Brasil** e **#{int(r['posicao_uf'])} em {r['uf']}** · nota final {fmt_num(r['nota_final'], 1)}")
    elif cod in set(revisar["cod_municipio"]):
        st.warning("Fora do ranking: PIB per capita atípico (acima do percentil 99 nacional). Ver aba *Revisar manualmente*.")
    elif i["eh_capital"]:
        st.info("Fora do ranking: capital (a rede já atua nas capitais).")
    else:
        st.info(f"Fora do ranking: população fora da faixa de {fmt_num(p['pop_min'])} a {fmt_num(p['pop_max'])} habitantes, ou dado incompleto.")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(f"População {ano_pop}", fmt_num(i["pop_recente"]), f"{fmt_pct(i['cresc_pop_aa'], 2)} a.a. desde o Censo 2022", delta_color="off")
    c2.metric("Censo 2022", fmt_num(i["pop_censo_2022"]))
    c3.metric(f"PIB per capita {ano_pib}", f"R$ {fmt_num(i['pib_per_capita'])}",
              f"média de {i['uf']}: R$ {fmt_num(i['pib_per_capita_uf'])}", delta_color="off")
    c4.metric(f"Crescimento real do PIB {ano_pib - 2}–{ano_pib}", fmt_pct(i["cresc_pib_real_pct"]))
    if i["pop_ano_pib_interpolada"]:
        st.caption(f"A população de {ano_pib} usada no PIB per capita ({fmt_num(i['pop_ano_pib'])}) foi interpolada entre o Censo 2022 e a "
                   f"estimativa de 2024, porque o IBGE não publicou estimativa para {ano_pib}.")
    if len(rk):
        r = rk.iloc[0]
        notas = pd.DataFrame({"Critério": ["Renda", "Crescimento", "Tamanho de mercado", "Dinamismo"],
                              "Nota (0–100)": [r["nota_renda"], r["nota_crescimento"], r["nota_mercado"], r["nota_dinamismo"]],
                              "Peso": [pesos["renda"], pesos["crescimento"], pesos["mercado"], pesos["dinamismo"]]})
        notas["Contribuição"] = notas["Nota (0–100)"] * notas["Peso"]
        st.dataframe(notas, hide_index=True, width="stretch", column_config={
            "Nota (0–100)": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.1f"),
            "Peso": st.column_config.NumberColumn(format="percent"),
            "Contribuição": st.column_config.NumberColumn(format="%.1f pts")})

# ------------------------------------------------------------------ cenário econômico
with aba_macro:
    st.caption("Selic, IPCA e dólar não entram na nota (são iguais para todos os municípios). Eles respondem a outra pergunta: **quando** expandir.")
    desde = macro[macro["ano_mes"] >= macro["ano_mes"].max() - pd.DateOffset(years=5)]

    def linha(df, col, titulo, sufixo, cor, ref=None, casas=2):
        f = go.Figure()
        d = df.dropna(subset=[col])
        f.add_scatter(x=d["ano_mes"], y=d[col], mode="lines", line=dict(color=cor, width=2), name=titulo,
                      hovertemplate="%{x|%b/%Y}: %{y:." + str(casas) + "f}" + sufixo + "<extra></extra>")
        if len(d):
            ult = d.iloc[-1]
            f.add_scatter(x=[ult["ano_mes"]], y=[ult[col]], mode="markers+text", marker=dict(color=cor, size=8),
                          text=[f"{fmt_num(ult[col], casas)}{sufixo}"], textposition="top left", showlegend=False, hoverinfo="skip")
        if ref:
            f.add_hline(y=ref[0], line=dict(color=TEXTO_2, width=1, dash="dot"), annotation_text=ref[1],
                        annotation_position="top left", annotation_font_color=TEXTO_2)
        f.update_layout(title=dict(text=titulo, font=dict(size=15)), height=300, margin=dict(l=10, r=10, t=50, b=10),
                        showlegend=False, plot_bgcolor="white", hovermode="x unified",
                        xaxis=dict(gridcolor=GRADE), yaxis=dict(gridcolor=GRADE, ticksuffix=sufixo))
        return f

    a, b, c = st.columns(3)
    a.plotly_chart(linha(desde, "selic_meta_fim_mes", "Meta Selic (% a.a.)", "%", COR["renda"]), width="stretch")
    b.plotly_chart(linha(desde, "ipca_12m", "IPCA acumulado em 12 meses", "%", COR["crescimento"], (4.5, "teto da meta (4,5%)")),
                   width="stretch")
    c.plotly_chart(linha(desde, "dolar_medio_mes", "Dólar — média mensal (R$)", "", COR["mercado"], casas=2), width="stretch")
    with st.expander("Tabela mensal"):
        st.dataframe(macro.sort_values("ano_mes", ascending=False).drop(columns=["atualizado_em"], errors="ignore"),
                     hide_index=True, width="stretch")

# ------------------------------------------------------------------ revisar manualmente
with aba_rev:
    st.markdown("Municípios que passariam no filtro de porte, mas têm **PIB per capita acima do percentil 99 nacional**. "
                "Esse PIB costuma vir de royalties de petróleo, refinarias ou grandes indústrias e não reflete a renda das famílias, "
                "por isso eles ficam fora do ranking automático e merecem análise caso a caso.")
    st.dataframe(revisar[["municipio", "uf", "pop_recente", "pib_per_capita", "pib_per_capita_uf", "cresc_pop_aa"]],
                 hide_index=True, width="stretch", column_config={
                     "municipio": "Município", "uf": "UF",
                     "pop_recente": st.column_config.NumberColumn(f"População {ano_pop}", format="localized"),
                     "pib_per_capita": st.column_config.NumberColumn("PIB/hab. (R$)", format="localized"),
                     "pib_per_capita_uf": st.column_config.NumberColumn("PIB/hab. da UF (R$)", format="localized"),
                     "cresc_pop_aa": st.column_config.NumberColumn("Cresc. pop. (% a.a.)", format="%.2f")})

# ------------------------------------------------------------------ método
with aba_met:
    st.markdown(f"""
**Quem entra no ranking.** Municípios com população estimada {ano_pop} entre {fmt_num(p['pop_min'])} e {fmt_num(p['pop_max'])} habitantes,
que não são capitais, com todos os indicadores disponíveis e sem PIB per capita atípico.

**Como cada critério vira nota.** Para cada critério, o município recebe o seu **percentil** entre os elegíveis (0 = pior, 100 = melhor).
A nota final é a média ponderada:

| Critério | Indicador | Peso |
|---|---|---|
| Renda | PIB per capita {ano_pib} | {pesos['renda']:.0%} |
| Crescimento | Crescimento populacional anual, Censo 2022 → {ano_pop} | {pesos['crescimento']:.0%} |
| Tamanho de mercado | População {ano_pop} (escala log) | {pesos['mercado']:.0%} |
| Dinamismo | Crescimento real do PIB {ano_pib - 2}–{ano_pib}, descontado o IPCA | {pesos['dinamismo']:.0%} |

**Por que esses critérios.** Tratamentos odontológicos de maior valor são pagos no particular e parcelados (renda);
cidades que crescem trazem famílias ainda sem dentista de referência (crescimento); mais habitantes, mais pacientes (mercado);
economia local em expansão sustenta a clínica no longo prazo (dinamismo).

**Cuidados com os dados.**
- O PIB dos Municípios sai com cerca de 2 anos de atraso: o mais recente é de {ano_pib}.
- O IBGE não publicou estimativa de população para 2022 e 2023. A população de {ano_pib} foi interpolada entre o Censo 2022 e a estimativa de 2024.
- O crescimento é medido a partir do Censo 2022, porque as estimativas anteriores ao Censo ficaram acima da população real.

**Fontes.** IBGE (agregados 6579, 4709, 5938 e 7060; API de Localidades) e Banco Central (SGS 432 e 10813).
Pipeline: bronze → silver → gold no Supabase, atualizado semanalmente pelo n8n. Parâmetros: versão **{p['versao']}**.
""")
