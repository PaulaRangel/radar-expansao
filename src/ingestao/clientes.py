"""Clientes HTTP do IBGE e do BCB. Só buscam; não transformam nada (a bronze guarda o dado como veio)."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import date
from typing import Any

import requests

from . import config

log = logging.getLogger(__name__)

_RETRY_STATUS = {429, 500, 502, 503, 504}


@dataclass
class Resposta:
    fonte: str          # 'IBGE' | 'BCB'
    recurso: str        # ex.: 'agregado_6579'
    endpoint: str       # URL sem querystring
    parametros: dict    # parâmetros lógicos da chamada
    http_status: int
    payload: Any        # JSON original


class ErroAPI(Exception):
    pass


_sessao = requests.Session()
_sessao.headers.update({"User-Agent": "radar-expansao/1.0 (projeto educacional)"})


def _get(url: str, params: dict | None = None) -> requests.Response:
    """GET com timeout e retry exponencial (2s, 4s, 8s) em timeout, 429 e 5xx."""
    ultimo_erro: Exception | None = None
    for tentativa in range(1, config.TENTATIVAS + 1):
        try:
            r = _sessao.get(url, params=params, timeout=config.TIMEOUT_S)
            if r.status_code not in _RETRY_STATUS:
                return r
            ultimo_erro = ErroAPI(f"HTTP {r.status_code}: {r.text[:200]}")
        except (requests.Timeout, requests.ConnectionError) as e:
            ultimo_erro = e
        espera = 2 ** tentativa
        log.warning("tentativa %s/%s falhou em %s (%s); aguardando %ss",
                    tentativa, config.TENTATIVAS, url, ultimo_erro, espera)
        time.sleep(espera)
    raise ErroAPI(f"falha definitiva em {url}: {ultimo_erro}")


# ---------------------------------------------------------------- IBGE

def ibge_periodos(agregado: int) -> list[str]:
    """Lista de períodos disponíveis de um agregado (ex.: ['2001', ..., '2026'])."""
    r = _get(f"{config.IBGE_BASE}/api/v3/agregados/{agregado}/periodos")
    r.raise_for_status()
    return [p["id"] for p in r.json()]


def ibge_localidades(recurso: str) -> Resposta:
    url = config.IBGE_BASE + config.LOCALIDADES[recurso]
    r = _get(url)
    r.raise_for_status()
    return Resposta("IBGE", recurso, url, {}, r.status_code, r.json())


def ibge_agregado_municipal(ag: config.AgregadoMunicipal, periodo: str, uf: int) -> Resposta:
    """1 agregado × 1 variável × 1 período × 1 UF (regra do spec §3)."""
    url = f"{config.IBGE_BASE}/api/v3/agregados/{ag.agregado}/periodos/{periodo}/variaveis/{ag.variavel}"
    r = _get(url, params={"localidades": f"N6[N3[{uf}]]"})
    r.raise_for_status()
    time.sleep(config.PAUSA_IBGE_S)
    parametros = {"periodo": str(periodo), "variavel": str(ag.variavel), "uf": str(uf)}
    return Resposta("IBGE", ag.recurso, url, parametros, r.status_code, r.json())


def ibge_ipca_ano(periodos_do_ano: list[str]) -> Resposta:
    """IPCA mensal do Brasil para os meses informados de um mesmo ano."""
    ipca = config.IPCA
    periodos = "|".join(sorted(periodos_do_ano))
    url = f"{config.IBGE_BASE}/api/v3/agregados/{ipca['agregado']}/periodos/{periodos}/variaveis/{ipca['variavel']}"
    r = _get(url, params={"localidades": ipca["localidade"]})
    r.raise_for_status()
    time.sleep(config.PAUSA_IBGE_S)
    parametros = {"ano": periodos_do_ano[0][:4], "periodos": periodos, "variavel": str(ipca["variavel"])}
    return Resposta("IBGE", f"agregado_{ipca['agregado']}", url, parametros, r.status_code, r.json())


# ---------------------------------------------------------------- BCB

def bcb_serie(codigo: int, inicio: date, fim: date) -> Resposta | None:
    """Série SGS entre duas datas (janela ≤ 10 anos). Retorna None se não houver dado no intervalo."""
    if (fim - inicio).days > config.BCB_JANELA_MAX_DIAS:
        raise ValueError("janela maior que 10 anos; divida a chamada")
    url = f"{config.BCB_BASE}/dados/serie/bcdata.sgs.{codigo}/dados"
    params = {
        "formato": "json",
        "dataInicial": inicio.strftime("%d/%m/%Y"),
        "dataFinal": fim.strftime("%d/%m/%Y"),
    }
    r = _get(url, params=params)
    if r.status_code == 404:  # SGS responde 404 quando não há valores no intervalo
        return None
    r.raise_for_status()
    dados = r.json()
    if not dados:
        return None
    parametros = {"codigo": str(codigo), "dataInicial": params["dataInicial"], "dataFinal": params["dataFinal"]}
    return Resposta("BCB", f"sgs_{codigo}", url, parametros, r.status_code, dados)
