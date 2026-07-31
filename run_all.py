#!/usr/bin/env python3
"""
Executa o projeto inteiro do zero, na ordem correta.

    python run_all.py

Etapas:
    1. gerar_dados    - cria a base transacional sintetica (CSVs)
    2. carregar_oltp  - monta o esquema normalizado 3FN e carrega os CSVs
    3. etl_dw         - executa o ETL e constroi o esquema estrela + agregado
    4. benchmark      - roda o experimento comparativo

Tempo total esperado: cerca de 1 a 3 minutos em um notebook comum.
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import gerar_dados          # noqa: E402
import carregar_oltp        # noqa: E402
import etl_dw               # noqa: E402
import benchmark            # noqa: E402
from config import BANCO, DIR_RESULTADOS   # noqa: E402


def main():
    inicio = time.perf_counter()

    for arquivo in [BANCO, Path(str(BANCO) + ".wal")]:
        if arquivo.exists():
            arquivo.unlink()

    gerar_dados.gerar()
    carregar_oltp.carregar()
    ok = etl_dw.construir()
    if not ok:
        print("\nERRO: a carga do Data Warehouse ficou inconsistente. "
              "Abortando antes do benchmark.")
        return 1
    benchmark.rodar_benchmark()

    print("\n" + "=" * 72)
    print(f"PIPELINE COMPLETO em {time.perf_counter() - inicio:.1f} s")
    print("=" * 72)
    print(f"  Banco de dados : {BANCO}")
    print(f"  Resultados     : {DIR_RESULTADOS}")
    print("\n  Para a demonstracao de operacoes OLAP na apresentacao:")
    print("      python src/demo_olap.py --pausa")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
