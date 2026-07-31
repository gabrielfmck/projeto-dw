"""
Configuracoes centrais do projeto.

Projeto Final - Banco de Dados II (UFU / Sistemas de Informacao)
Tema: Data Warehouse
Autores: Gabriel Fernandes e Rafael de Carvalho Lemos
"""

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Caminhos
# ---------------------------------------------------------------------------
RAIZ = Path(__file__).resolve().parent.parent

DIR_DADOS = RAIZ / "dados"
DIR_BRUTO = DIR_DADOS / "bruto"          # CSVs "extraidos" do sistema transacional
DIR_SQL = RAIZ / "sql"
DIR_RESULTADOS = RAIZ / "resultados"

# Banco unico contendo os tres esquemas (oltp, dw e o agregado).
# A variavel de ambiente DW_BANCO permite apontar para outro diretorio
# (util quando a pasta do projeto esta em um drive de rede ou sincronizado).
BANCO = Path(os.environ.get("DW_BANCO", DIR_DADOS / "loja.duckdb"))

for _d in (DIR_DADOS, DIR_BRUTO, DIR_RESULTADOS):
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Parametros do gerador de dados
# ---------------------------------------------------------------------------
SEMENTE = 42            # garante reprodutibilidade exata dos resultados

# A variavel de ambiente DW_ESCALA multiplica o volume gerado. Util para um
# teste rapido do pipeline: DW_ESCALA=0.05 roda em poucos segundos.
_ESCALA = float(os.environ.get("DW_ESCALA", "1"))

N_ESTADOS = 27          # unidades federativas do Brasil
N_CIDADES = 300
N_CATEGORIAS = 60
N_CLIENTES = max(200, int(40_000 * _ESCALA))
N_PRODUTOS = max(100, int(5_000 * _ESCALA))
N_VENDEDORES = max(50, int(1_500 * _ESCALA))
N_PEDIDOS = int(500_000 * _ESCALA)   # ~955 mil itens de pedido (grao do fato)

DATA_INICIO = "2021-01-01"
DATA_FIM = "2025-12-31"

# ---------------------------------------------------------------------------
# Parametros do benchmark
# ---------------------------------------------------------------------------
N_REPETICOES = 11        # execucoes por consulta (as primeiras sao descartadas)
N_DESCARTE = 3
