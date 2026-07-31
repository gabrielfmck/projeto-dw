-- ============================================================================
-- CONSULTAS SOBRE A TABELA AGREGADA (cubo materializado)
-- ----------------------------------------------------------------------------
-- Quatro das cinco perguntas podem ser respondidas diretamente sobre o
-- agregado, sem tocar na tabela fato. A consulta Q4 (ranking de produtos) NAO
-- aparece aqui: seu grao e mais fino que o do agregado, que nao guarda o eixo
-- produto. Essa e justamente a limitacao classica das tabelas agregadas.
-- ============================================================================

-- @@consulta: Q1 | Roll-up: receita anual por regiao do cliente
SELECT
    regiao_cliente                  AS regiao,
    ano,
    SUM(qtd_itens)                  AS qtd_itens,
    SUM(unidades_vendidas)          AS unidades,
    ROUND(SUM(receita_bruta), 2)    AS receita_bruta,
    ROUND(SUM(receita_liquida), 2)  AS receita_liquida
FROM dw.agg_vendas_mensal
GROUP BY 1, 2
ORDER BY 2, 1;

-- @@consulta: Q2 | Drill-down: receita mensal por departamento em 2024
SELECT
    mes,
    departamento,
    SUM(qtd_pedidos)                AS qtd_pedidos,
    ROUND(SUM(receita_liquida), 2)  AS receita_liquida
FROM dw.agg_vendas_mensal
WHERE ano = 2024
GROUP BY 1, 2
ORDER BY 1, 4 DESC;

-- @@consulta: Q3 | Slice and dice: eletronicos em 2025 por UF e forma de pagamento
SELECT
    uf_cliente                      AS uf,
    tipo_pagamento,
    SUM(qtd_itens)                  AS qtd_itens,
    ROUND(SUM(receita_liquida), 2)  AS receita_liquida
FROM dw.agg_vendas_mensal
WHERE ano = 2025
  AND departamento = 'Eletronicos'
GROUP BY 1, 2
ORDER BY 4 DESC;

-- @@consulta: Q5 | Serie temporal: receita mensal, media movel e variacao
WITH mensal AS (
    SELECT ano_mes, ROUND(SUM(receita_liquida), 2) AS receita_liquida
    FROM dw.agg_vendas_mensal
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
