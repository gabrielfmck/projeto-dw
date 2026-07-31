-- ============================================================================
-- TABELA AGREGADA - cubo pre-calculado sobre o Data Warehouse
-- ----------------------------------------------------------------------------
-- Materializa o fato num grao mais grosso: mes x regiao x departamento x
-- tipo de pagamento. Reduz o volume em ordens de grandeza e atende de imediato
-- as consultas gerenciais mais frequentes (roll-up).
--
-- E o terceiro nivel da comparacao do trabalho:
--   3FN normalizado  ->  esquema estrela  ->  agregado materializado
-- ============================================================================

CREATE TABLE dw.agg_vendas_mensal AS
SELECT
    t.ano,
    t.mes,
    t.ano_mes,
    t.trimestre,
    c.regiao          AS regiao_cliente,
    c.uf              AS uf_cliente,
    p.departamento,
    pg.tipo_pagamento,
    -- Os CAST abaixo nao sao cosmeticos. Sem eles o DuckDB promove o
    -- resultado de SUM(DECIMAL(14,2)) para DECIMAL(38,2), que e aritmetica de
    -- 128 bits: a tabela agregada ficaria mais LENTA que a propria estrela.
    -- Dimensionar o tipo das metricas e parte do projeto fisico do agregado.
    CAST(COUNT(*)                    AS INTEGER)       AS qtd_itens,
    CAST(COUNT(DISTINCT f.pedido_id) AS INTEGER)       AS qtd_pedidos,
    CAST(SUM(f.quantidade)           AS INTEGER)       AS unidades_vendidas,
    CAST(SUM(f.valor_bruto)          AS DECIMAL(18,2)) AS receita_bruta,
    CAST(SUM(f.valor_desconto)       AS DECIMAL(18,2)) AS total_descontos,
    CAST(SUM(f.valor_frete)          AS DECIMAL(18,2)) AS total_frete,
    CAST(SUM(f.valor_liquido)        AS DECIMAL(18,2)) AS receita_liquida
FROM dw.fato_vendas   f
JOIN dw.dim_tempo     t  ON t.tempo_sk     = f.tempo_sk
JOIN dw.dim_cliente   c  ON c.cliente_sk   = f.cliente_sk
JOIN dw.dim_produto   p  ON p.produto_sk   = f.produto_sk
JOIN dw.dim_pagamento pg ON pg.pagamento_sk = f.pagamento_sk
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8;
