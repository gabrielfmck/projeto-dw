-- ============================================================================
-- CONSULTAS ANALITICAS SOBRE O ESQUEMA NORMALIZADO (3FN)
-- ----------------------------------------------------------------------------
-- Cinco perguntas de negocio respondidas diretamente sobre o banco
-- transacional. Repare na quantidade de juncoes necessarias apenas para
-- recuperar atributos descritivos (regiao, departamento, tipo de pagamento) e
-- no calculo repetido das metricas a cada execucao.
-- ============================================================================
-- Observacao metodologica: o arredondamento por item (ROUND interno ao SUM)
-- reproduz exatamente a regra que o ETL aplica ao gravar valor_liquido na
-- tabela fato. Sem ele, as configuracoes divergiriam em centavos por
-- acumulo de erro de arredondamento e a comparacao perderia rigor.

-- @@consulta: Q1 | Roll-up: receita anual por regiao do cliente
SELECT
    e.regiao,
    YEAR(ped.data_pedido)                                        AS ano,
    COUNT(*)                                                     AS qtd_itens,
    SUM(i.quantidade)                                            AS unidades,
    ROUND(SUM(i.quantidade * i.preco_unitario), 2)               AS receita_bruta,
    ROUND(SUM(ROUND(i.quantidade * i.preco_unitario * (1 - i.desconto_pct)
                    + i.valor_frete, 2)), 2)                               AS receita_liquida
FROM oltp.itens_pedido i
JOIN oltp.pedidos   ped ON ped.pedido_id = i.pedido_id
JOIN oltp.clientes  c   ON c.cliente_id  = ped.cliente_id
JOIN oltp.cidades   ci  ON ci.cidade_id  = c.cidade_id
JOIN oltp.estados   e   ON e.estado_id   = ci.estado_id
WHERE ped.status_pedido <> 'cancelado'
GROUP BY 1, 2
ORDER BY 2, 1;

-- @@consulta: Q2 | Drill-down: receita mensal por departamento em 2024
SELECT
    MONTH(ped.data_pedido)                                       AS mes,
    ca.departamento,
    COUNT(DISTINCT ped.pedido_id)                                AS qtd_pedidos,
    ROUND(SUM(ROUND(i.quantidade * i.preco_unitario * (1 - i.desconto_pct)
                    + i.valor_frete, 2)), 2)                               AS receita_liquida
FROM oltp.itens_pedido i
JOIN oltp.pedidos    ped ON ped.pedido_id   = i.pedido_id
JOIN oltp.produtos   p   ON p.produto_id    = i.produto_id
JOIN oltp.categorias ca  ON ca.categoria_id = p.categoria_id
WHERE ped.status_pedido <> 'cancelado'
  AND YEAR(ped.data_pedido) = 2024
GROUP BY 1, 2
ORDER BY 1, 4 DESC;

-- @@consulta: Q3 | Slice and dice: eletronicos em 2025 por UF e forma de pagamento
SELECT
    e.uf,
    pag.tipo_pagamento,
    COUNT(*)                                                     AS qtd_itens,
    ROUND(SUM(ROUND(i.quantidade * i.preco_unitario * (1 - i.desconto_pct)
                    + i.valor_frete, 2)), 2)                               AS receita_liquida
FROM oltp.itens_pedido i
JOIN oltp.pedidos    ped ON ped.pedido_id   = i.pedido_id
JOIN oltp.pagamentos pag ON pag.pedido_id   = ped.pedido_id
JOIN oltp.clientes   c   ON c.cliente_id    = ped.cliente_id
JOIN oltp.cidades    ci  ON ci.cidade_id    = c.cidade_id
JOIN oltp.estados    e   ON e.estado_id     = ci.estado_id
JOIN oltp.produtos   p   ON p.produto_id    = i.produto_id
JOIN oltp.categorias ca  ON ca.categoria_id = p.categoria_id
WHERE ped.status_pedido <> 'cancelado'
  AND YEAR(ped.data_pedido) = 2025
  AND ca.departamento = 'Eletronicos'
GROUP BY 1, 2
ORDER BY 4 DESC;

-- @@consulta: Q4 | Top-N: os 20 produtos de maior receita liquida no periodo
SELECT
    p.produto_id,
    p.nome_produto,
    ca.nome_categoria,
    ca.departamento,
    SUM(i.quantidade)                                            AS unidades,
    ROUND(SUM(ROUND(i.quantidade * i.preco_unitario * (1 - i.desconto_pct)
                    + i.valor_frete, 2)), 2)                               AS receita_liquida
FROM oltp.itens_pedido i
JOIN oltp.pedidos    ped ON ped.pedido_id   = i.pedido_id
JOIN oltp.produtos   p   ON p.produto_id    = i.produto_id
JOIN oltp.categorias ca  ON ca.categoria_id = p.categoria_id
WHERE ped.status_pedido <> 'cancelado'
GROUP BY 1, 2, 3, 4
ORDER BY 6 DESC
LIMIT 20;

-- @@consulta: Q5 | Serie temporal: receita mensal, media movel e variacao
WITH mensal AS (
    SELECT
        STRFTIME(ped.data_pedido, '%Y-%m')                       AS ano_mes,
        ROUND(SUM(ROUND(i.quantidade * i.preco_unitario * (1 - i.desconto_pct)
                        + i.valor_frete, 2)), 2)                           AS receita_liquida
    FROM oltp.itens_pedido i
    JOIN oltp.pedidos ped ON ped.pedido_id = i.pedido_id
    WHERE ped.status_pedido <> 'cancelado'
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
