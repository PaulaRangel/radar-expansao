"""Configuração das fontes. Códigos verificados nos endpoints /metadados e /periodos (ver spec.md §2)."""

from dataclasses import dataclass

IBGE_BASE = "https://servicodados.ibge.gov.br"
BCB_BASE = "https://api.bcb.gov.br"

# 27 UFs (código IBGE). Usado para dividir as chamadas municipais em lotes.
UFS = [
    11, 12, 13, 14, 15, 16, 17,          # Norte
    21, 22, 23, 24, 25, 26, 27, 28, 29,  # Nordeste
    31, 32, 33, 35,                      # Sudeste
    41, 42, 43,                          # Sul
    50, 51, 52, 53,                      # Centro-Oeste
]


@dataclass(frozen=True)
class AgregadoMunicipal:
    """Agregado do IBGE consultado por município, em lotes de 1 período × 1 UF."""
    agregado: int
    variavel: int
    periodo_minimo: int  # primeiro ano carregado

    @property
    def recurso(self) -> str:
        return f"agregado_{self.agregado}"


POPULACAO_ESTIMADA = AgregadoMunicipal(agregado=6579, variavel=9324, periodo_minimo=2011)
POPULACAO_CENSO = AgregadoMunicipal(agregado=4709, variavel=93, periodo_minimo=2022)
PIB_MUNICIPAL = AgregadoMunicipal(agregado=5938, variavel=37, periodo_minimo=2017)

AGREGADOS_MUNICIPAIS = [POPULACAO_ESTIMADA, POPULACAO_CENSO, PIB_MUNICIPAL]

# IPCA mensal, Brasil (N1). Lote = 1 ano (todos os meses disponíveis daquele ano).
IPCA = {"agregado": 7060, "variavel": 63, "localidade": "N1[all]", "periodo_minimo": 202001}

LOCALIDADES = {
    "localidades_regioes": "/api/v1/localidades/regioes",
    "localidades_estados": "/api/v1/localidades/estados",
    "localidades_municipios": "/api/v1/localidades/municipios",
}

# Séries do SGS/BCB: datas obrigatórias, janela máxima de 10 anos por chamada.
SERIES_BCB = {
    432: "selic_meta",
    10813: "dolar_compra",
}
BCB_DATA_INICIAL = "2017-01-01"
BCB_JANELA_MAX_DIAS = 365 * 2       # a API aceita até 10 anos, mas 10 anos diários estouram o timeout
BCB_REVISAO_DIAS = 45               # incremental relê os últimos 45 dias (ver carga.py)

# Rede
TIMEOUT_S = 30
TENTATIVAS = 3
PAUSA_IBGE_S = 0.3
