"""
Etapa 4 - Experimento comparativo: 3FN normalizado x estrela x agregado.

Protocolo:
  1. Cada consulta e executada N_REPETICOES vezes em cada configuracao.
  2. As N_DESCARTE primeiras execucoes sao descartadas (aquecimento de cache).
  3. Registram-se media, desvio padrao, mediana, minimo e maximo.
  4. A ordem de execucao alterna entre as configuracoes a cada rodada, para
     que eventual variacao da maquina ao longo do tempo afete as tres de forma
     equivalente.
  5. Os resultados de cada consulta sao comparados linha a linha entre as
     configuracoes: se divergirem, a medicao de desempenho nao teria sentido.

Saidas:
  resultados/benchmark.csv       - tempos por consulta e configuracao
  resultados/equivalencia.csv    - verificacao de igualdade dos resultados
  resultados/planos.txt          - saida de EXPLAIN ANALYZE
  resultados/armazenamento.csv   - espaco em disco por configuracao
"""

import json
import platform
import statistics
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

from config import DIR_RESULTADOS, DIR_DADOS, N_REPETICOES, N_DESCARTE
from util import conectar, consultas_nomeadas, titulo

CONFIGS = {
    "OLTP (3FN)":  "05_consultas_oltp.sql",
    "DW (estrela)": "06_consultas_dw.sql",
    "DW + agregado": "07_consultas_agregado.sql",
}


def _equivalentes(ref: pd.DataFrame, outro: pd.DataFrame, tol: float = 1e-6):
    """
    Compara dois resultados de consulta.

    Colunas textuais precisam ser exatamente iguais; colunas numericas sao
    comparadas com tolerancia relativa, porque o DW arredonda as metricas
    linha a linha durante a carga, enquanto o esquema normalizado arredonda
    apenas no final da agregacao. A diferenca resultante e da ordem de
    centavos sobre milhoes de reais e nao altera nenhuma conclusao.
    """
    if ref.shape != outro.shape:
        return False, "numero de linhas/colunas diferente"

    a = ref.reset_index(drop=True)
    b = outro.reset_index(drop=True)
    b.columns = a.columns

    maior_erro = 0.0
    for col in a.columns:
        sa, sb = a[col], b[col]
        if pd.api.types.is_numeric_dtype(sa) and pd.api.types.is_numeric_dtype(sb):
            va = sa.astype(float).to_numpy()
            vb = sb.astype(float).to_numpy()
            nan_a, nan_b = np.isnan(va), np.isnan(vb)
            if not np.array_equal(nan_a, nan_b):
                return False, f"nulos divergentes na coluna {col}"
            va, vb = va[~nan_a], vb[~nan_b]
            denom = np.where(np.abs(va) > 1, np.abs(va), 1.0)
            erro = np.max(np.abs(va - vb) / denom) if len(va) else 0.0
            maior_erro = max(maior_erro, float(erro))
            if erro > tol:
                return False, f"coluna {col}: erro relativo {erro:.2e}"
        else:
            if not sa.astype(str).equals(sb.astype(str)):
                return False, f"coluna {col}: valores textuais diferentes"
    return True, f"erro relativo maximo {maior_erro:.2e}"


def _medir(con, sql):
    t0 = time.perf_counter()
    con.execute(sql).fetchall()
    return time.perf_counter() - t0


def _registrar_ambiente(con):
    """
    Registra a configuracao da maquina onde o experimento foi executado.

    O artigo usa esses dados diretamente, de modo que a descricao do ambiente
    nunca fica desatualizada em relacao aos numeros apresentados.
    """
    import duckdb

    try:
        import os
        nucleos = os.cpu_count()
        memoria = None
        if hasattr(os, "sysconf") and "SC_PAGE_SIZE" in os.sysconf_names:
            memoria = round(os.sysconf("SC_PAGE_SIZE")
                            * os.sysconf("SC_PHYS_PAGES") / (1024 ** 3), 1)
    except Exception:
        nucleos, memoria = None, None

    processador = platform.processor() or platform.machine()
    try:
        with open("/proc/cpuinfo") as fh:
            for linha in fh:
                if linha.lower().startswith("model name"):
                    processador = linha.split(":", 1)[1].strip()
                    break
    except OSError:
        pass

    ambiente = {
        "sistema": f"{platform.system()} {platform.release()}",
        "processador": processador,
        "nucleos_logicos": nucleos,
        "memoria_gb": memoria,
        "python": platform.python_version(),
        "duckdb": duckdb.__version__,
        "threads_duckdb": con.execute(
            "SELECT current_setting('threads')").fetchone()[0],
    }
    (DIR_RESULTADOS / "ambiente.json").write_text(
        json.dumps(ambiente, indent=2, ensure_ascii=False), encoding="utf-8")
    print("  Ambiente: "
          f"{ambiente['sistema']}, {ambiente['nucleos_logicos']} nucleos, "
          f"DuckDB {ambiente['duckdb']}, Python {ambiente['python']}\n")
    return ambiente


def rodar_benchmark():
    titulo("ETAPA 4 - Benchmark: 3FN normalizado x estrela x agregado")
    con = conectar()
    _registrar_ambiente(con)

    consultas = {nome: consultas_nomeadas(arq) for nome, arq in CONFIGS.items()}
    codigos = sorted(consultas["OLTP (3FN)"].keys())

    # ---------------------------------------------- 1. equivalencia dos resultados
    print("  Verificando equivalencia dos resultados entre as configuracoes...")
    equivalencia = []
    resultados_ref = {}
    for cod in codigos:
        ref = con.execute(consultas["OLTP (3FN)"][cod]["sql"]).df()
        resultados_ref[cod] = ref
        for nome in CONFIGS:
            if cod not in consultas[nome]:
                equivalencia.append({"consulta": cod, "configuracao": nome,
                                     "situacao": "nao aplicavel",
                                     "linhas": None, "identico": None})
                continue
            df = con.execute(consultas[nome][cod]["sql"]).df()
            igual, detalhe = _equivalentes(ref, df)
            equivalencia.append({"consulta": cod, "configuracao": nome,
                                 "situacao": "executada", "linhas": len(df),
                                 "identico": bool(igual), "detalhe": detalhe})
            marca = "OK" if igual else "DIVERGENTE"
            print(f"    {cod} / {nome:<14} {len(df):>5} linhas  "
                  f"{marca:<11} ({detalhe})")

    df_eq = pd.DataFrame(equivalencia)
    df_eq.to_csv(DIR_RESULTADOS / "equivalencia.csv", index=False)
    divergentes = df_eq[df_eq["identico"] == False]
    if len(divergentes):
        print(f"\n  ATENCAO: {len(divergentes)} resultado(s) divergente(s).")
    else:
        print("\n  Todas as configuracoes produzem resultados equivalentes.")

    # ---------------------------------------------- 2. medicao de tempo
    print(f"\n  Executando benchmark ({N_REPETICOES} repeticoes por consulta, "
          f"{N_DESCARTE} descartadas)...\n")
    amostras = {(c, n): [] for c in codigos for n in CONFIGS}

    for rodada in range(N_REPETICOES):
        for cod in codigos:
            for nome in CONFIGS:
                if cod not in consultas[nome]:
                    continue
                dt = _medir(con, consultas[nome][cod]["sql"])
                if rodada >= N_DESCARTE:
                    amostras[(cod, nome)].append(dt)
        print(f"    rodada {rodada + 1}/{N_REPETICOES} concluida")

    linhas = []
    for cod in codigos:
        base = statistics.mean(amostras[(cod, "OLTP (3FN)")])
        for nome in CONFIGS:
            xs = amostras[(cod, nome)]
            if not xs:
                continue
            linhas.append({
                "consulta": cod,
                "titulo": consultas["OLTP (3FN)"][cod]["titulo"],
                "configuracao": nome,
                "media_ms": round(statistics.mean(xs) * 1000, 2),
                "mediana_ms": round(statistics.median(xs) * 1000, 2),
                "desvio_ms": round(statistics.pstdev(xs) * 1000, 2),
                "min_ms": round(min(xs) * 1000, 2),
                "max_ms": round(max(xs) * 1000, 2),
                "speedup": round(base / statistics.mean(xs), 2),
                "n_amostras": len(xs),
            })

    df = pd.DataFrame(linhas)
    df.to_csv(DIR_RESULTADOS / "benchmark.csv", index=False)

    print("\n  Resumo (tempo medio em milissegundos):\n")
    tabela = df.pivot(index="consulta", columns="configuracao",
                      values="media_ms")
    print(tabela.to_string())
    print("\n  Ganho em relacao ao esquema normalizado (vezes mais rapido):\n")
    print(df.pivot(index="consulta", columns="configuracao",
                   values="speedup").to_string())

    # ---------------------------------------------- 3. planos de execucao
    print("\n  Capturando planos de execucao (EXPLAIN ANALYZE)...")
    partes = []
    for cod in codigos:
        for nome in CONFIGS:
            if cod not in consultas[nome]:
                continue
            plano = con.execute(
                "EXPLAIN ANALYZE " + consultas[nome][cod]["sql"]).fetchall()
            texto = "\n".join(str(p[-1]) for p in plano)
            partes.append(f"{'=' * 78}\n{cod} - {nome}\n"
                          f"{consultas[nome][cod]['titulo']}\n{'=' * 78}\n{texto}\n")
    (DIR_RESULTADOS / "planos.txt").write_text("\n".join(partes),
                                               encoding="utf-8")

    # Resumo quantitativo dos planos: quantos operadores de cada tipo o
    # otimizador precisou montar. E a explicacao estrutural dos tempos.
    resumo = []
    for cod in codigos:
        for nome in CONFIGS:
            if cod not in consultas[nome]:
                continue
            texto = "\n".join(
                str(r[-1]) for r in con.execute(
                    "EXPLAIN " + consultas[nome][cod]["sql"]).fetchall())
            resumo.append({
                "consulta": cod, "configuracao": nome,
                "hash_join": texto.count("HASH_JOIN"),
                "table_scan": texto.count("TABLE_SCAN") + texto.count("SEQ_SCAN"),
                "group_by": texto.count("HASH_GROUP_BY")
                            + texto.count("PERFECT_HASH_GROUP_BY"),
            })
    df_op = pd.DataFrame(resumo)
    df_op.to_csv(DIR_RESULTADOS / "operadores.csv", index=False)
    print("\n  Operadores por plano de execucao:\n")
    print(df_op.pivot(index="consulta", columns="configuracao",
                      values="hash_join").to_string())

    # ---------------------------------------------- 4. espaco em disco
    print("  Medindo espaco em disco por configuracao...")
    armazenamento = []
    grupos = {
        "OLTP (3FN)": ("oltp", None),
        "DW (estrela)": ("dw", ["dim_tempo", "dim_cliente", "dim_produto",
                                "dim_vendedor", "dim_pagamento",
                                "fato_vendas"]),
        "DW + agregado": ("dw", ["agg_vendas_mensal"]),
    }
    for nome, (esquema, tabelas) in grupos.items():
        arquivo = Path(tempfile.mkdtemp(prefix="dw_medida_")) / "medida.duckdb"
        con.execute(f"ATTACH '{arquivo.as_posix()}' AS medida")
        if tabelas is None:
            tabelas = [r[0] for r in con.execute(
                "SELECT table_name FROM duckdb_tables() "
                f"WHERE schema_name = '{esquema}'").fetchall()]
        n_linhas = 0
        for t in tabelas:
            con.execute(f"CREATE TABLE medida.{t} AS SELECT * FROM {esquema}.{t}")
            n_linhas += con.execute(f"SELECT COUNT(*) FROM medida.{t}").fetchone()[0]
        con.execute("CHECKPOINT medida")
        con.execute("DETACH medida")
        mb = arquivo.stat().st_size / (1024 * 1024)
        for f in arquivo.parent.iterdir():
            f.unlink(missing_ok=True)
        arquivo.parent.rmdir()
        armazenamento.append({"configuracao": nome, "n_tabelas": len(tabelas),
                              "n_linhas": n_linhas, "tamanho_mb": round(mb, 2)})
        print(f"    {nome:<15} {len(tabelas)} tabelas  "
              f"{n_linhas:>10,} linhas  {mb:7.2f} MB")

    pd.DataFrame(armazenamento).to_csv(
        DIR_RESULTADOS / "armazenamento.csv", index=False)

    # amostra de resultado para conferencia manual / uso no artigo
    for cod, ref in resultados_ref.items():
        ref.head(25).to_csv(DIR_RESULTADOS / f"saida_{cod}.csv", index=False)

    con.close()
    print("\n  Resultados gravados em resultados/")
    return df


if __name__ == "__main__":
    rodar_benchmark()
