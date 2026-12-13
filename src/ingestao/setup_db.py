"""Aplica os arquivos de sql/ em ordem numérica. Todos são idempotentes.

Uso: python -m src.ingestao.setup_db
"""

from pathlib import Path

from .bronze import conectar

PASTA_SQL = Path(__file__).resolve().parents[2] / "sql"


def main() -> None:
    arquivos = sorted(PASTA_SQL.glob("[0-9][0-9]_*.sql"))
    with conectar() as conn:
        for arq in arquivos:
            print(f"aplicando {arq.name}")
            conn.execute(arq.read_text(encoding="utf-8"))
    print(f"{len(arquivos)} arquivo(s) aplicado(s)")


if __name__ == "__main__":
    main()
