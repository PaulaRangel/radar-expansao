"""Gravação na bronze e consultas do que já foi carregado (base da carga incremental).

Dois modos de conexão, escolhidos pelo .env:
- DATABASE_URL                      → conexão Postgres direta (psycopg). Usado no computador local e no n8n.
- SUPABASE_URL + SUPABASE_ANON_KEY
  + INGESTAO_TOKEN                  → via HTTPS, chamando as funções public.ingerir_bronze e
                                      public.consultar_bronze (protegidas pela chave de ingestão).
                                      Usado onde a porta do Postgres não está acessível.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import date

import requests
from dotenv import load_dotenv

from .clientes import Resposta

load_dotenv()


def _hash(payload) -> str:
    bruto = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(bruto.encode("utf-8")).hexdigest()


class BronzePostgres:
    def __init__(self, url: str):
        import psycopg
        from psycopg.types.json import Jsonb
        self._Jsonb = Jsonb
        self.conn = psycopg.connect(url, autocommit=True)

    def gravar(self, r: Resposta) -> int | None:
        with self.conn.cursor() as cur:
            cur.execute(
                """insert into bronze.api_raw (fonte, recurso, endpoint, parametros, http_status, payload, payload_hash)
                   values (%s,%s,%s,%s,%s,%s,%s)
                   on conflict on constraint uq_api_raw_versao do nothing returning bronze_id""",
                (r.fonte, r.recurso, r.endpoint, self._Jsonb(r.parametros), r.http_status,
                 self._Jsonb(r.payload), _hash(r.payload)))
            linha = cur.fetchone()
        return linha[0] if linha else None

    def _um(self, sql, args):
        with self.conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchall()

    def periodos_completos(self, recurso: str, total_ufs: int) -> set[str]:
        return {r[0] for r in self._um(
            """select parametros->>'periodo' from bronze.api_raw where recurso=%s
               group by 1 having count(distinct parametros->>'uf') >= %s""", (recurso, total_ufs))}

    def periodos_no_payload(self, recurso: str) -> set[str]:
        return {r[0] for r in self._um(
            """select distinct k from bronze.api_raw a, jsonb_array_elements(a.payload) e,
                 jsonb_array_elements(e->'resultados') r, jsonb_array_elements(r->'series') s,
                 jsonb_object_keys(s->'serie') k where a.recurso=%s""", (recurso,))}

    def ultima_data_bcb(self, codigo: int) -> date | None:
        return self._um(
            """select max(to_date(e->>'data','DD/MM/YYYY')) from bronze.api_raw a,
                 jsonb_array_elements(a.payload) e where a.recurso=%s""", (f"sgs_{codigo}",))[0][0]

    def tem_recurso(self, recurso: str) -> bool:
        return self._um("select exists (select 1 from bronze.api_raw where recurso=%s)", (recurso,))[0][0]


class BronzeHTTPS:
    def __init__(self, url: str, chave_anon: str, token: str):
        self.base = url.rstrip("/") + "/rest/v1/rpc/"
        self.token = token
        self.s = requests.Session()
        self.s.headers.update({"apikey": chave_anon, "Authorization": f"Bearer {chave_anon}",
                               "Content-Type": "application/json"})

    def _rpc(self, funcao: str, corpo: dict):
        r = self.s.post(self.base + funcao, data=json.dumps(corpo, ensure_ascii=False).encode("utf-8"), timeout=120)
        if r.status_code >= 400:
            raise RuntimeError(f"{funcao}: HTTP {r.status_code} {r.text[:300]}")
        return r.json()

    def gravar(self, r: Resposta) -> int | None:
        return self._rpc("ingerir_bronze", {
            "p_token": self.token, "p_fonte": r.fonte, "p_recurso": r.recurso, "p_endpoint": r.endpoint,
            "p_parametros": r.parametros, "p_http_status": r.http_status,
            "p_payload": r.payload, "p_payload_hash": _hash(r.payload)})

    def _consulta(self, tipo: str, recurso: str, arg: int | None = None):
        return self._rpc("consultar_bronze", {"p_token": self.token, "p_tipo": tipo,
                                              "p_recurso": recurso, "p_arg": arg})

    def periodos_completos(self, recurso: str, total_ufs: int) -> set[str]:
        return set(self._consulta("periodos_completos", recurso, total_ufs))

    def periodos_no_payload(self, recurso: str) -> set[str]:
        return set(self._consulta("periodos_no_payload", recurso))

    def ultima_data_bcb(self, codigo: int) -> date | None:
        v = self._consulta("ultima_data_bcb", f"sgs_{codigo}")
        return date.fromisoformat(v) if v else None

    def tem_recurso(self, recurso: str) -> bool:
        return bool(self._consulta("tem_recurso", recurso))


def conectar():
    if os.environ.get("DATABASE_URL"):
        return BronzePostgres(os.environ["DATABASE_URL"])
    url, chave, token = (os.environ.get(k) for k in ("SUPABASE_URL", "SUPABASE_ANON_KEY", "INGESTAO_TOKEN"))
    if url and chave and token:
        return BronzeHTTPS(url, chave, token)
    raise RuntimeError("Defina DATABASE_URL, ou SUPABASE_URL + SUPABASE_ANON_KEY + INGESTAO_TOKEN (ver .env.example)")
