"""Orquestra a ingestão das duas APIs para a bronze.

Uso:
    python -m src.ingestao.carga                # incremental (padrão): só o que é novo
    python -m src.ingestao.carga --simular      # mostra o plano de chamadas sem executar
    python -m src.ingestao.carga --forcar-localidades

A primeira execução com o banco vazio é, na prática, a carga inicial: nada existe, então tudo é novo.
Ao final imprime um JSON de resumo (consumido pelo n8n).
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections import defaultdict
from datetime import date, timedelta

from . import clientes, config
from .bronze import conectar

log = logging.getLogger("carga")


def planejar(conn, forcar_localidades: bool = False) -> list[tuple[str, tuple]]:
    """Monta a lista de chamadas necessárias comparando o que a API tem com o que a bronze tem."""
    plano: list[tuple[str, tuple]] = []

    # Localidades: carregadas uma vez (ou quando forçado)
    for recurso in config.LOCALIDADES:
        if forcar_localidades or conn is None or not conn.tem_recurso(recurso):
            plano.append(("localidades", (recurso,)))

    # Agregados municipais: 1 período × 1 UF por chamada
    for ag in config.AGREGADOS_MUNICIPAIS:
        disponiveis = [p for p in clientes.ibge_periodos(ag.agregado) if int(p) >= ag.periodo_minimo]
        feitos = set() if conn is None else conn.periodos_completos(ag.recurso, len(config.UFS))
        for periodo in sorted(set(disponiveis) - feitos):
            for uf in config.UFS:
                plano.append(("agregado", (ag, periodo, uf)))

    # IPCA: agrupa meses novos por ano; recarrega o ano inteiro (nova versão na bronze)
    ipca = config.IPCA
    disponiveis = [p for p in clientes.ibge_periodos(ipca["agregado"]) if int(p) >= ipca["periodo_minimo"]]
    feitos = set() if conn is None else conn.periodos_no_payload(f"agregado_{ipca['agregado']}")
    novos_por_ano = defaultdict(list)
    for p in set(disponiveis) - feitos:
        novos_por_ano[p[:4]].append(p)
    for ano in sorted(novos_por_ano):
        meses_do_ano = [p for p in disponiveis if p.startswith(ano)]
        plano.append(("ipca", (meses_do_ano,)))

    # BCB: janelas de até 10 anos. No incremental, recarrega os últimos N dias até hoje,
    # porque a Meta Selic (432) publica datas FUTURAS até a próxima reunião do Copom e
    # esses valores podem ser revisados. A silver fica com a versão mais recente de cada dia.
    hoje = date.today()
    for codigo in config.SERIES_BCB:
        ultima = None if conn is None else conn.ultima_data_bcb(codigo)
        if ultima:
            inicio = min(ultima, hoje) - timedelta(days=config.BCB_REVISAO_DIAS)
        else:
            inicio = date.fromisoformat(config.BCB_DATA_INICIAL)
        while inicio <= hoje:
            fim = min(inicio + timedelta(days=config.BCB_JANELA_MAX_DIAS), hoje)
            plano.append(("bcb", (codigo, inicio, fim)))
            inicio = fim + timedelta(days=1)

    return plano


def executar(conn, plano) -> dict:
    resumo = {"chamadas": 0, "registros_novos": 0, "sem_mudanca": 0, "sem_dados": 0, "erros": []}
    total = len(plano)
    for i, (tipo, args) in enumerate(plano, 1):
        try:
            if tipo == "localidades":
                resp = clientes.ibge_localidades(*args)
            elif tipo == "agregado":
                resp = clientes.ibge_agregado_municipal(*args)
            elif tipo == "ipca":
                resp = clientes.ibge_ipca_ano(*args)
            else:
                resp = clientes.bcb_serie(*args)
            resumo["chamadas"] += 1
            if resp is None:
                resumo["sem_dados"] += 1
                continue
            if conn.gravar(resp):
                resumo["registros_novos"] += 1
            else:
                resumo["sem_mudanca"] += 1
            if i % 25 == 0 or i == total:
                log.info("%s/%s chamadas", i, total)
        except Exception as e:  # falha de uma chamada não derruba o lote
            log.error("erro em %s %s: %s", tipo, _descrever(args), e)
            resumo["erros"].append(f"{tipo} {_descrever(args)}: {e}"[:300])
    return resumo


def _descrever(args) -> str:
    partes = []
    for a in args:
        if isinstance(a, config.AgregadoMunicipal):
            partes.append(a.recurso)
        elif isinstance(a, list):
            partes.append(f"{a[0]}..{a[-1]}")
        else:
            partes.append(str(a))
    return " ".join(partes)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--simular", action="store_true", help="só imprime o plano (consulta a API de períodos e o banco, se houver)")
    ap.add_argument("--sem-banco", action="store_true", help="com --simular: planeja como se a bronze estivesse vazia")
    ap.add_argument("--forcar-localidades", action="store_true")
    a = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stderr)

    conn = None if a.sem_banco else conectar()
    plano = planejar(conn, a.forcar_localidades)

    contagem = defaultdict(int)
    for tipo, _ in plano:
        contagem[tipo] += 1

    if a.simular:
        print(json.dumps({"plano": dict(contagem), "total": len(plano)}, ensure_ascii=False))
        return 0

    resumo = executar(conn, plano)
    resumo["plano"] = dict(contagem)
    print(json.dumps(resumo, ensure_ascii=False))
    return 1 if resumo["erros"] and resumo["registros_novos"] == 0 and plano else 0


if __name__ == "__main__":
    raise SystemExit(main())
