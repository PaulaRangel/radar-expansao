"""Leitura da camada gold pela Supabase Data API (somente leitura, chave publicável).

O app nunca lê bronze nem silver (agents.md §5).
"""

from __future__ import annotations

import os

import pandas as pd
import requests
import streamlit as st

_PAGINA = 1000  # limite padrão de linhas por resposta da Data API


def _config() -> tuple[str, str]:
    try:
        url, chave = st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_ANON_KEY"]
    except Exception:
        url, chave = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_ANON_KEY")
    if not url or not chave:
        st.error("Configure SUPABASE_URL e SUPABASE_ANON_KEY em .streamlit/secrets.toml")
        st.stop()
    return url.rstrip("/"), chave


@st.cache_data(ttl=3600, show_spinner="Carregando dados da gold…")
def ler(tabela: str, ordem: str | None = None) -> pd.DataFrame:
    url, chave = _config()
    headers = {"apikey": chave, "Authorization": f"Bearer {chave}", "Accept-Profile": "gold"}
    params = {"select": "*"}
    if ordem:
        params["order"] = ordem
    linhas, inicio = [], 0
    while True:
        h = {**headers, "Range": f"{inicio}-{inicio + _PAGINA - 1}"}
        r = requests.get(f"{url}/rest/v1/{tabela}", params=params, headers=h, timeout=30)
        r.raise_for_status()
        lote = r.json()
        linhas.extend(lote)
        if len(lote) < _PAGINA:
            break
        inicio += _PAGINA
    df = pd.DataFrame(linhas)
    for c in df.columns:
        if c.startswith(("nota_", "pib", "cresc_", "selic", "dolar", "ipca", "pop_")):
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if "ano_mes" in df.columns:
        df["ano_mes"] = pd.to_datetime(df["ano_mes"])
    return df
