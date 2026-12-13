"""Radar de Expansão · SorriMais Odontologia — dashboard Streamlit (lê apenas a gold).

Rodar localmente:  streamlit run src/app/Home.py
"""

from __future__ import annotations

import sys
from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dados import ler  # noqa: E402

st.set_page_config(page_title="Radar de Expansão · SorriMais Odontologia",
                   page_icon=str(Path(__file__).resolve().parent / "assets" / "icone_sorrimais.png"), layout="wide")

# Identidade visual (mesma dos slides do pitch)
TINTA, PAPEL, TEAL, TEAL_CLARO, AMBAR, CORAL = "#13233A", "#F6F7F4", "#0A8F82", "#D6EBE7", "#F2B544", "#C8553D"
# Paleta categórica do gráfico (ordem fixa; validada para barras adjacentes e daltonismo)
COR = {"renda": "#0A8F82", "crescimento": "#E9A23B", "mercado": "#3E6FB0", "dinamismo": "#E07A5F"}
TEXTO_2 = "#5B6778"
GRADE = "rgba(19,35,58,0.08)"
LEITURA = {"favoravel": ("▲", "favorável", TEAL), "neutro": ("●", "neutro", AMBAR), "desfavoravel": ("▼", "desfavorável", CORAL)}
LOGO_SVG = (Path(__file__).resolve().parent / "assets" / "logo_sorrimais.svg").read_text(encoding="utf-8")

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;600&display=swap');
.stApp {{ font-family: 'Inter', sans-serif; }}
.block-container {{ padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1400px; }}
header[data-testid="stHeader"] {{ background: transparent; height: 0; }}
section[data-testid="stSidebar"] > div {{ background: {TEAL_CLARO}; }}
section[data-testid="stSidebar"] .block-container, [data-testid="stSidebarUserContent"] {{ padding-top: 1.5rem; }}
h1, h2, h3, h4 {{ font-family: 'Space Grotesk', sans-serif !important; color: {TINTA}; }}
.faixa {{ background: {TINTA}; border-radius: 20px; padding: 28px 32px; display: flex; gap: 24px; align-items: center; }}
.faixa svg {{ width: 72px; height: 72px; flex: none; }}
.faixa .marca {{ font-family: 'Space Grotesk', sans-serif; font-size: 15px; letter-spacing: .14em; text-transform: uppercase; color: #5FC3B6; font-weight: 700; }}
.faixa .marca b {{ color: {AMBAR}; }}
.faixa .titulo {{ font-family: 'Space Grotesk', sans-serif; font-weight: 700; color: {PAPEL}; font-size: 30px; line-height: 1.15; margin: 6px 0 8px; }}
.faixa p {{ color: #C3D3DA; font-size: 15px; margin: 0; }}
.faixa .versao {{ margin-left: auto; text-align: right; color: #C3D3DA; font-size: 13px; line-height: 1.6; flex: none; }}
.painel {{ container-type: inline-size; }}
.top5 {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 12px; margin: 20px 0 8px; }}
.card {{ background: #FFFFFF; border: 1px solid #DCE3E1; border-top: 6px solid {TEAL}; border-radius: 14px; padding: 14px 14px; display: flex; flex-direction: column; gap: 10px; }}
.card .topo {{ display: flex; justify-content: space-between; align-items: center; }}
.card .pos {{ background: {TEAL_CLARO}; color: {TEAL}; font-family: 'Space Grotesk', sans-serif; font-weight: 700; border-radius: 999px; padding: 2px 12px; font-size: 15px; }}
.card .nota {{ font-family: 'Space Grotesk', sans-serif; font-weight: 700; font-size: 24px; color: {TINTA}; line-height: 1; }}
.card .nota small {{ font-size: 12px; color: {TEXTO_2}; font-weight: 500; margin-right: 4px; }}
.card .nome {{ font-family: 'Space Grotesk', sans-serif; font-weight: 700; font-size: 17px; color: {TINTA}; line-height: 1.2; min-height: 2.4em; }}
.card dl {{ margin: 0; display: grid; grid-template-columns: auto 1fr; gap: 4px 8px; font-size: 13px; margin-top: auto; }}
.card dt {{ color: {TEXTO_2}; }}
.card dt, .card dd {{ white-space: nowrap; }}
.card dd {{ margin: 0; text-align: right; color: {TINTA}; font-weight: 600; }}
.momento {{ display: grid; grid-template-columns: 1.1fr repeat(3, 1fr); gap: 14px; margin: 14px 0 22px; }}
.resumo {{ border-radius: 14px; padding: 16px 18px; color: {TINTA}; display: flex; flex-direction: column; justify-content: center; }}
.resumo span {{ font-size: 13px; letter-spacing: .1em; text-transform: uppercase; font-weight: 600; }}
.resumo strong {{ font-family: 'Space Grotesk', sans-serif; font-size: 30px; }}
.ind {{ background: #FFFFFF; border: 1px solid #DCE3E1; border-left: 6px solid; border-radius: 14px; padding: 14px 16px; }}
.ind .rot {{ font-size: 13px; color: {TEXTO_2}; }}
.ind .val {{ font-family: 'Space Grotesk', sans-serif; font-size: 26px; font-weight: 700; color: {TINTA}; }}
.ind .det {{ font-size: 13px; color: {TEXTO_2}; }}
.ind .leit {{ font-size: 13px; font-weight: 600; margin-top: 4px; }}
@container (max-width: 1080px) {{
  .top5 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
  .momento {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  .faixa .titulo {{ font-size: 25px; }}
}}
@container (max-width: 640px) {{
  .top5 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  .faixa {{ flex-wrap: wrap; }} .faixa .versao {{ display: none; }}
}}
</style>
""", unsafe_allow_html=True)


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

filtro = ranking.copy()
if f_regiao:
    filtro = filtro[filtro["regiao"].isin(f_regiao)]
if f_uf:
    filtro = filtro[filtro["uf"].isin(f_uf)]
filtro = filtro.sort_values("nota_final", ascending=False).reset_index(drop=True)
filtro["posicao_filtro"] = filtro.index + 1
escopo = ", ".join(f_uf) if f_uf else (", ".join(f_regiao) if f_regiao else "Brasil")

# ------------------------------------------------------------------ cabeçalho: a resposta em 30 segundos
st.markdown(f"""
<div class="painel"><div class="faixa">
  {LOGO_SVG}
  <div>
    <div class="marca">Sorri<b>Mais</b> Odontologia · Radar de Expansão</div>
    <div class="titulo">Onde abrir as próximas 5 clínicas</div>
    <p>Melhores municípios fora das capitais, de {fmt_num(p['pop_min'])} a {fmt_num(p['pop_max'])} habitantes · escopo: <b>{escape(escopo)}</b></p>
  </div>
  <div class="versao">Parâmetros {escape(str(p['versao']))}<br>População {ano_pop} · PIB {ano_pib}</div>
</div></div>
""", unsafe_allow_html=True)

cartoes = []
for _, r in filtro.head(5).iterrows():
    cartoes.append(f"""
<div class="card">
  <div class="topo"><span class="pos">#{r['posicao_filtro']}</span><span class="nota"><small>nota</small>{fmt_num(r['nota_final'], 1)}</span></div>
  <div class="nome">{escape(r['municipio'])} ({r['uf']})</div>
  <dl>
    <dt>População</dt><dd>{fmt_num(r['pop_recente'])}</dd>
    <dt>PIB/hab.</dt><dd>R$ {fmt_num(r['pib_per_capita'] / 1000)} mil</dd>
    <dt>Cresc./ano</dt><dd>{fmt_pct(r['cresc_pop_aa'], 2)}</dd>
  </dl>
</div>""")
st.markdown('<div class="painel"><div class="top5">' + "".join(cartoes) + "</div></div>", unsafe_allow_html=True)

t = timing.iloc[0]
_, txt_res, cor_res = LEITURA[t["resumo"]]
indicadores_macro = [
    ("Meta Selic", fmt_pct(t["selic_meta_fim_mes"], 2, False), f"{fmt_num(t['selic_var_12m_pp'], 2)} p.p. em 12 meses",
     t["leitura_selic"], "Juro menor barateia a obra e o parcelamento dos pacientes."),
    ("IPCA 12 meses", fmt_pct(t["ipca_12m"], 2, False), f"era {fmt_pct(t['ipca_12m_3m_antes'], 2, False)} três meses antes",
     t["leitura_ipca"], "Inflação acima de 4,5% e subindo pressiona custos e famílias."),
    ("Dólar (média do mês)", f"R$ {fmt_num(t['dolar_medio_mes'], 2)}", f"{fmt_pct(t['dolar_var_12m_pct'])} em 12 meses",
     t["leitura_dolar"], "Scanner, autoclave e implantes são importados."),
]
blocos = [f'<div class="resumo" style="background:{cor_res}26;border:2px solid {cor_res}"><span>Momento para investir</span>'
          f'<strong>{txt_res.capitalize()}</strong></div>']
for rot, val, det, leit, dica in indicadores_macro:
    simb, palavra, cor = LEITURA[leit]
    blocos.append(f'<div class="ind" style="border-left-color:{cor}" title="{escape(dica)}"><div class="rot">{rot}</div>'
                  f'<div class="val">{val}</div><div class="det">{det}</div>'
                  f'<div class="leit" style="color:{"#7A5200" if leit == "neutro" else cor}">{simb} {palavra}</div></div>')
st.markdown('<div class="painel"><div class="momento">' + "".join(blocos) + "</div></div>", unsafe_allow_html=True)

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
    fig.update_layout(barmode="stack", paper_bgcolor="rgba(0,0,0,0)", height=max(360, 28 * len(dados) + 120), margin=dict(l=10, r=40, t=40, b=10),
                      legend=dict(orientation="h", y=1.06, x=0, title=None, traceorder="normal"), plot_bgcolor="rgba(0,0,0,0)",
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
                        showlegend=False, plot_bgcolor="rgba(0,0,0,0)", hovermode="x unified",
                        xaxis=dict(gridcolor=GRADE), yaxis=dict(gridcolor=GRADE, ticksuffix=sufixo))
        return f

    a, b, c = st.columns(3)
    a.plotly_chart(linha(desde, "selic_meta_fim_mes", "Meta Selic (% a.a.)", "%", TEAL), width="stretch")
    b.plotly_chart(linha(desde, "ipca_12m", "IPCA acumulado em 12 meses", "%", "#C07D12", (4.5, "teto da meta (4,5%)")),
                   width="stretch")
    c.plotly_chart(linha(desde, "dolar_medio_mes", "Dólar — média mensal (R$)", "", "#3E6FB0", casas=2), width="stretch")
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
