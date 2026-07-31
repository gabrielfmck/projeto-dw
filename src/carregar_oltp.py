"""
Etapa 2 - Criacao do esquema OLTP normalizado (3FN) e carga dos CSVs.

Este e o "sistema de origem" da arquitetura: um banco relacional normalizado,
com chaves primarias, chaves estrangeiras e indices sobre as colunas de
juncao. Serve como linha de base (baseline) na comparacao de desempenho.
"""

import time

from config import DIR_BRUTO
from util import conectar, ler_sql, titulo

TABELAS = ["estados", "cidades", "categorias", "produtos", "clientes",
           "vendedores", "pedidos", "itens_pedido", "pagamentos"]


def carregar():
    titulo("ETAPA 2 - Criacao e carga do esquema OLTP normalizado (3FN)")
    t0 = time.perf_counter()

    con = conectar()
    con.execute(ler_sql("01_esquema_oltp.sql"))
    print("  Esquema 'oltp' criado (9 tabelas, 3FN, com PK/FK e indices).\n")

    for tabela in TABELAS:
        csv = DIR_BRUTO / f"{tabela}.csv"
        if not csv.exists():
            raise FileNotFoundError(
                f"{csv} nao encontrado. Rode antes: python src/gerar_dados.py")
        t1 = time.perf_counter()
        con.execute(
            f"INSERT INTO oltp.{tabela} "
            f"SELECT * FROM read_csv_auto('{csv.as_posix()}', header=true)")
        n = con.execute(f"SELECT COUNT(*) FROM oltp.{tabela}").fetchone()[0]
        print(f"  oltp.{tabela:<14} {n:>10,} linhas "
              f"({time.perf_counter() - t1:.2f} s)")

    total = con.execute(
        "SELECT SUM(estimated_size) FROM duckdb_tables() "
        "WHERE schema_name = 'oltp'").fetchone()[0]
    con.close()

    print(f"\n  Total de linhas no esquema OLTP: {int(total or 0):,}")
    print(f"  Concluido em {time.perf_counter() - t0:.1f} s")


if __name__ == "__main__":
    carregar()
