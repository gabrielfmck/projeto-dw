"""
Etapa 3 - Construcao do Data Warehouse (esquema estrela) e do agregado.

Executa o processo de ETL definido em sql/04_etl_carga_dw.sql, cronometrando
cada bloco separadamente, e em seguida materializa a tabela agregada.

O tempo total medido aqui e o "preco" pago uma unica vez (ou periodicamente,
em uma janela de carga) para obter o ganho de desempenho nas consultas.
"""

import json
import time

import pandas as pd

from config import DIR_RESULTADOS
from util import conectar, ler_sql, blocos_sql, titulo


def construir():
    titulo("ETAPA 3 - ETL: construcao do Data Warehouse (esquema estrela)")
    con = conectar()

    # ------------------------------------------------ DDL do esquema estrela
    con.execute(ler_sql("02_esquema_dw.sql"))
    print("  Esquema 'dw' criado: 5 dimensoes + 1 tabela fato.\n")

    # ------------------------------------------------ execucao do ETL
    tempos = []
    t_total = time.perf_counter()

    for nome, comando in blocos_sql("04_etl_carga_dw.sql"):
        t0 = time.perf_counter()
        con.execute(comando)
        dt = time.perf_counter() - t0
        n = con.execute(f"SELECT COUNT(*) FROM dw.{nome}").fetchone()[0]
        tempos.append({"etapa": nome, "linhas": n, "tempo_s": round(dt, 3)})
        print(f"  {nome:<16} {n:>10,} linhas  ({dt:6.2f} s)")

    # ------------------------------------------------ tabela agregada
    t0 = time.perf_counter()
    con.execute("DROP TABLE IF EXISTS dw.agg_vendas_mensal")
    con.execute(ler_sql("03_esquema_agregado.sql"))
    dt = time.perf_counter() - t0
    n = con.execute("SELECT COUNT(*) FROM dw.agg_vendas_mensal").fetchone()[0]
    tempos.append({"etapa": "agg_vendas_mensal", "linhas": n,
                   "tempo_s": round(dt, 3)})
    print(f"  {'agg_vendas_mensal':<16} {n:>10,} linhas  ({dt:6.2f} s)")

    total = time.perf_counter() - t_total

    # ------------------------------------------------ verificacoes de carga
    print("\n  Verificacoes de integridade da carga:")
    itens_origem = con.execute(
        "SELECT COUNT(*) FROM oltp.itens_pedido i JOIN oltp.pedidos p "
        "USING (pedido_id) WHERE p.status_pedido <> 'cancelado'").fetchone()[0]
    itens_fato = con.execute("SELECT COUNT(*) FROM dw.fato_vendas").fetchone()[0]
    print(f"    itens validos na origem : {itens_origem:,}")
    print(f"    linhas na tabela fato   : {itens_fato:,}")
    print(f"    diferenca               : {itens_origem - itens_fato}")

    rec_origem = con.execute("""
        SELECT ROUND(SUM(i.quantidade * i.preco_unitario), 2)
        FROM oltp.itens_pedido i JOIN oltp.pedidos p USING (pedido_id)
        WHERE p.status_pedido <> 'cancelado'""").fetchone()[0]
    rec_dw = con.execute(
        "SELECT ROUND(SUM(valor_bruto), 2) FROM dw.fato_vendas").fetchone()[0]
    rec_agg = con.execute(
        "SELECT ROUND(SUM(receita_bruta), 2) "
        "FROM dw.agg_vendas_mensal").fetchone()[0]
    print(f"    receita bruta OLTP      : R$ {rec_origem:,.2f}")
    print(f"    receita bruta DW        : R$ {rec_dw:,.2f}")
    print(f"    receita bruta agregado  : R$ {rec_agg:,.2f}")

    orfas = con.execute("""
        SELECT COUNT(*) FROM dw.fato_vendas f
        LEFT JOIN dw.dim_cliente  c ON c.cliente_sk  = f.cliente_sk
        LEFT JOIN dw.dim_produto  p ON p.produto_sk  = f.produto_sk
        LEFT JOIN dw.dim_tempo    t ON t.tempo_sk    = f.tempo_sk
        WHERE c.cliente_sk IS NULL OR p.produto_sk IS NULL
           OR t.tempo_sk IS NULL""").fetchone()[0]
    print(f"    linhas fato sem dimensao: {orfas}")

    ok = (itens_origem == itens_fato and orfas == 0
          and abs(float(rec_origem) - float(rec_dw)) < 1.0
          and abs(float(rec_dw) - float(rec_agg)) < 1.0)
    print(f"    STATUS: {'OK - carga consistente' if ok else 'FALHA'}")

    # ------------------------------------------------ espaco ocupado
    espaco = con.execute("""
        SELECT schema_name AS esquema, table_name AS tabela,
               estimated_size AS linhas
        FROM duckdb_tables() ORDER BY 1, 2""").df()
    espaco.to_csv(DIR_RESULTADOS / "tabelas.csv", index=False)

    df_etl = pd.DataFrame(tempos)
    df_etl.loc[len(df_etl)] = {"etapa": "TOTAL", "linhas": itens_fato,
                               "tempo_s": round(total, 3)}
    df_etl.to_csv(DIR_RESULTADOS / "tempos_etl.csv", index=False)

    (DIR_RESULTADOS / "validacao_carga.json").write_text(json.dumps({
        "itens_origem": int(itens_origem), "itens_fato": int(itens_fato),
        "receita_oltp": float(rec_origem), "receita_dw": float(rec_dw),
        "receita_agregado": float(rec_agg), "linhas_orfas": int(orfas),
        "consistente": bool(ok)}, indent=2, ensure_ascii=False), encoding="utf-8")

    con.close()
    print(f"\n  ETL concluido em {total:.1f} s")
    print(f"  Tempos salvos em resultados/tempos_etl.csv")
    return ok


if __name__ == "__main__":
    construir()
