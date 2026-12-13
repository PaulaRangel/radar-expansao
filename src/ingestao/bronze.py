"""Gravação na bronze e consultas do que já foi carregado (base da carga incremental)."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import date

import psycopg
from psycopg.types.json import Jsonb
from dotenv import load_dotenv

from .clientes import Resposta

load_dotenv()


def conectar() -> psycopg.Connection:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL não definida (copie .env.example para .env)")
    return psycopg.connect(url, autocommit=True)


def _hash(payload) -> str:
    bruto = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(bruto.encode("utf-8")).hexdigest()


def gravar(conn: psycopg.Connection, resp: Resposta) -> int | None:
    """Insere a resposta como veio. Retorna o bronze_id, ou None se essa versão já existia."""
    sql = """
        insert into bronze.api_raw (fonte, recurso, endpoint, parametros, http_status, payload, payload_hash)
        values (%s, %s, %s, %s, %s, %s, %s)
        on conflict on constraint uq_api_raw_versao do nothing
        returning bronze_id
    """
    with conn.cursor() as cur:
        cur.execute(sql, (resp.fonte, resp.recurso, resp.endpoint, Jsonb(resp.parametros),
                          resp.http_status, Jsonb(resp.payload), _hash(resp.payload)))
        linha = cur.fetchone()
    return linha[0] if linha else None


def periodos_completos(conn: psycopg.Connection, recurso: str, total_ufs: int) -> set[str]:
    """Períodos de um agregado municipal já carregados para todas as UFs."""
    sql = """
        select parametros->>'periodo'
        from bronze.api_raw
        where recurso = %s
        group by 1
        having count(distinct parametros->>'uf') >= %s
    """
    with conn.cursor() as cur:
        cur.execute(sql, (recurso, total_ufs))
        return {r[0] for r in cur.fetchall()}


def periodos_no_payload(conn: psycopg.Connection, recurso: str) -> set[str]:
    """Períodos presentes dentro dos payloads de um agregado (usado no IPCA, carregado por ano)."""
    sql = """
        select distinct k
        from bronze.api_raw a,
             jsonb_array_elements(a.payload) v,
             jsonb_array_elements(v->'resultados') r,
             jsonb_array_elements(r->'series') s,
             jsonb_object_keys(s->'serie') k
        where a.recurso = %s
    """
    with conn.cursor() as cur:
        cur.execute(sql, (recurso,))
        return {r[0] for r in cur.fetchall()}


def ultima_data_bcb(conn: psycopg.Connection, codigo: int) -> date | None:
    sql = """
        select max(to_date(e->>'data', 'DD/MM/YYYY'))
        from bronze.api_raw a, jsonb_array_elements(a.payload) e
        where a.recurso = %s
    """
    with conn.cursor() as cur:
        cur.execute(sql, (f"sgs_{codigo}",))
        return cur.fetchone()[0]


def tem_recurso(conn: psycopg.Connection, recurso: str) -> bool:
    with conn.cursor() as cur:
        cur.execute("select exists (select 1 from bronze.api_raw where recurso = %s)", (recurso,))
        return cur.fetchone()[0]
