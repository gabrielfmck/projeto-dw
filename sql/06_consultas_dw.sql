-- ============================================================================
-- CONSULTAS ANALITICAS SOBRE O DATA WAREHOUSE (esquema estrela)
-- ----------------------------------------------------------------------------
-- As MESMAS cinco perguntas do arquivo anterior, agora sobre o modelo
-- dimensional. Os resultados sao identicos, linha a linha.
--
-- Diferencas estruturais:
--   * juncoes sempre em estrela (fato -> dimensao), nunca encadeadas;
--   * atributos descritivos disponiveis a um unico salto de distancia;
--   * metricas ja calculadas na carga, sem aritmetica em tempo de consulta;
--   * filtro de pedidos cancelados ja aplicado no ETL.
-- ============================================================================

-- @@consulta: Q1 | Roll-up: receita anual por regiao do cliente
SELECT
    dc.regiao,
    t.ano,
    COUNT(*)                        AS qtd_itens,
    SUM(f.quantidade)               AS unidades,
    ROUND(SUM(f.valor_bruto), 2)    AS receita_bruta,
    ROUND(SUM(f.valor_liquido), 2)  AS receita_liquida
FROM dw.fato_vendas f
JOIN dw.dim_cliente dc ON dc.cliente_sk = f.cliente_sk
JOIN dw.dim_tempo   t  ON t.tempo_sk    = f.tempo_sk
GROUP BY 1, 2
ORDER BY 2, 1;

-- @@consulta: Q2 | Drill-down: receita mensal por departamento em 2024
SELECT
    t.mes,
    dp.departamento,
    COUNT(DISTINCT f.pedido_id)     AS qtd_pedidos,
    ROUND(SUM(f.valor_liquido), 2)  AS receita_liquida
FROM dw.fato_vendas f
JOIN dw.dim_tempo   t  ON t.tempo_sk   = f.tempo_sk
JOIN dw.dim_produto dp ON dp.produto_sk = f.produto_sk
WHERE t.ano = 2024
GROUP BY 1, 2
ORDER BY 1, 4 DESC;

-- @@consulta: Q3 | Slice and dice: eletronicos em 2025 por UF e forma de pagamento
SELECT
    dc.uf,
    pg.tipo_pagamento,
    COUNT(*)                        AS qtd_itens,
    ROUND(SUM(f.valor_liquido), 2)  AS receita_liquida
FROM dw.fato_vendas   f
JOIN dw.dim_tempo     t  ON t.tempo_sk     = f.tempo_sk
JOIN dw.dim_cliente   dc ON dc.cliente_sk  = f.cliente_sk
JOIN dw.dim_produto   dp ON dp.produto_sk  = f.produto_sk
JOIN dw.dim_pagamento pg ON pg.pagamento_sk = f.pagamento_sk
WHERE t.ano = 2025
  AND dp.departamento = 'Eletronicos'
GROUP BY 1, 2
ORDER BY 4 DESC;

-- @@consulta: Q4 | Top-N: os 20 produtos de maior receita liquida no periodo
SELECT
    dp.produto_id,
    dp.nome_produto,
    dp.categoria,
    dp.departamento,
    SUM(f.quantidade)               AS unidades,
    ROUND(SUM(f.valor_liquido), 2)  AS receita_liquida
FROM dw.fato_vendas f
JOIN dw.dim_produto dp ON dp.produto_sk = f.produto_sk
GROUP BY 1, 2, 3, 4
ORDER BY 6 DESC
LIMIT 20;

-- @@consulta: Q5 | Serie temporal: receita mensal, media movel e variacao
WITH mensal AS (
    SELECT t.ano_mes,
           ROUND(SUM(f.valor_liquido), 2) AS receita_liquida
    FROM dw.fato_vendas f
    JOIN dw.dim_tempo t ON t.tempo_sk = f.tempo_sk
    GROUP BY 1
)
SELECT
    ano_mes,
    receita_liquida,
    ROUND(AVG(receita_liquida) OVER (ORDER BY ano_mes
          ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2)          AS media_movel_3m,
    ROUND(100.0 * (receita_liquida - LAG(receita_liquida) OVER (ORDER BY ano_mes))
          / NULLIF(LAG(receita_liquida) OVER (ORDER BY ano_mes), 0), 2)
                                                                 AS variacao_pct
FROM mensal
ORDER BY ano_mes;
