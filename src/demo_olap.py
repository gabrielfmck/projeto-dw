"""
Demonstracao interativa das operacoes OLAP sobre o Data Warehouse.

Script pensado para a demonstração: executa, uma a uma, as operacoes classicas
de analise multidimensional descritas em Chaudhuri e Dayal (1997), imprimindo
o resultado no terminal. Cada operacao e precedida da explicacao do que esta
sendo feito no cubo.

Uso:
    python src/demo_olap.py              # executa tudo em sequencia
    python src/demo_olap.py --pausa      # pausa entre as operacoes (Enter)
"""

import sys

import pandas as pd

from util import conectar

pd.set_option("display.width", 120)
pd.set_option("display.max_columns", 20)
pd.set_option("display.float_format", lambda v: f"{v:,.2f}")

PAUSA = "--pausa" in sys.argv


def secao(numero, operacao, explicacao, sql, con):
    print("\n" + "=" * 78)
    print(f"[{numero}] {operacao}")
    print("=" * 78)
    print(explicacao.strip())
    print("-" * 78)
    df = con.execute(sql).df()
    print(df.to_string(index=False))
    print(f"({len(df)} linhas)")
    if PAUSA:
        input("\n>>> Enter para a proxima operacao...")


def main():
    con = conectar(somente_leitura=True)

    secao(1, "ROLL-UP (agregacao para um nivel mais alto da hierarquia)", """
Partimos do grao mais fino do cubo (um item de pedido) e subimos ate o nivel
ano x regiao. A hierarquia geografica cidade > estado > regiao ja esta pronta
dentro de dim_cliente: nenhuma juncao encadeada e necessaria.
""", """
SELECT t.ano, c.regiao,
       ROUND(SUM(f.valor_liquido) / 1e6, 2) AS receita_milhoes
FROM dw.fato_vendas f
JOIN dw.dim_tempo   t ON t.tempo_sk   = f.tempo_sk
JOIN dw.dim_cliente c ON c.cliente_sk = f.cliente_sk
GROUP BY 1, 2 ORDER BY 1, 3 DESC
""", con)

    secao(2, "DRILL-DOWN (descida para um nivel mais detalhado)", """
Escolhemos 2025 e a regiao Sudeste e descemos de ano para mes, e de regiao
para unidade federativa. E a operacao inversa do roll-up.
""", """
SELECT t.nome_mes, c.uf,
       ROUND(SUM(f.valor_liquido) / 1e3, 1) AS receita_mil
FROM dw.fato_vendas f
JOIN dw.dim_tempo   t ON t.tempo_sk   = f.tempo_sk
JOIN dw.dim_cliente c ON c.cliente_sk = f.cliente_sk
WHERE t.ano = 2025 AND c.regiao = 'Sudeste' AND t.trimestre = 4
GROUP BY t.mes, t.nome_mes, c.uf ORDER BY t.mes, 3 DESC
""", con)

    secao(3, "SLICE (corte do cubo fixando UMA dimensao)", """
Fixamos a dimensao tempo em novembro de 2025 - o pico de vendas do periodo -
e observamos a fatia resultante por departamento.
""", """
SELECT p.departamento,
       COUNT(*)                              AS itens,
       ROUND(SUM(f.valor_liquido) / 1e3, 1)  AS receita_mil,
       ROUND(AVG(f.valor_liquido), 2)        AS ticket_medio_item
FROM dw.fato_vendas f
JOIN dw.dim_tempo   t ON t.tempo_sk   = f.tempo_sk
JOIN dw.dim_produto p ON p.produto_sk = f.produto_sk
WHERE t.ano = 2025 AND t.mes = 11
GROUP BY 1 ORDER BY 3 DESC
""", con)

    secao(4, "DICE (subcubo definido por filtros em VARIAS dimensoes)", """
Recortamos simultaneamente tempo (2025), produto (faixa de preco alta) e
pagamento (parcelado acima de 6 vezes). O resultado e um subcubo.
""", """
SELECT c.regiao, p.faixa_preco, pg.faixa_parcelas,
       COUNT(*)                             AS itens,
       ROUND(SUM(f.valor_liquido) / 1e3, 1) AS receita_mil
FROM dw.fato_vendas   f
JOIN dw.dim_tempo     t  ON t.tempo_sk      = f.tempo_sk
JOIN dw.dim_cliente   c  ON c.cliente_sk    = f.cliente_sk
JOIN dw.dim_produto   p  ON p.produto_sk    = f.produto_sk
JOIN dw.dim_pagamento pg ON pg.pagamento_sk = f.pagamento_sk
WHERE t.ano = 2025
  AND p.faixa_preco IN ('R$ 400 a 1.000', 'Acima de R$ 1.000')
  AND pg.faixa_parcelas = 'Acima de 6 parcelas'
GROUP BY 1, 2, 3 ORDER BY 5 DESC
""", con)

    secao(5, "PIVOT (rotacao do cubo: dimensao vira coluna)", """
Giramos o cubo para cruzar regiao (linhas) contra tipo de pagamento (colunas).
Em SQL isso e feito com a clausula PIVOT do DuckDB.
""", """
PIVOT (
    SELECT c.regiao, pg.tipo_pagamento,
           f.valor_liquido / 1e6 AS receita
    FROM dw.fato_vendas   f
    JOIN dw.dim_cliente   c  ON c.cliente_sk    = f.cliente_sk
    JOIN dw.dim_pagamento pg ON pg.pagamento_sk = f.pagamento_sk
)
ON tipo_pagamento
USING ROUND(SUM(receita), 2)
GROUP BY regiao
ORDER BY regiao
""", con)

    secao(6, "DRILL-ACROSS / ranking com funcao de janela", """
Combinamos agregacao e funcao analitica para responder uma pergunta gerencial:
quais sao os tres produtos mais vendidos DENTRO de cada departamento e qual a
participacao de cada um no total do seu departamento.
""", """
WITH base AS (
    SELECT p.departamento, p.nome_produto,
           SUM(f.valor_liquido) AS receita
    FROM dw.fato_vendas f
    JOIN dw.dim_produto p ON p.produto_sk = f.produto_sk
    GROUP BY 1, 2
), ranqueado AS (
    SELECT departamento, nome_produto, receita,
           ROW_NUMBER() OVER (PARTITION BY departamento
                              ORDER BY receita DESC) AS posicao,
           100.0 * receita / SUM(receita) OVER (PARTITION BY departamento)
                                                AS part_pct
    FROM base
)
SELECT departamento, posicao, nome_produto,
       ROUND(receita / 1e3, 1) AS receita_mil,
       ROUND(part_pct, 2)      AS participacao_pct
FROM ranqueado WHERE posicao <= 3
ORDER BY departamento, posicao
""", con)

    con.close()
    print("\n" + "=" * 78)
    print("Fim da demonstracao. Todas as operacoes foram executadas sobre a")
    print("mesma tabela fato, mudando apenas as dimensoes envolvidas.")
    print("=" * 78)


if __name__ == "__main__":
    main()
