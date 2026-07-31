-- ============================================================================
-- ETL - Extracao, Transformacao e Carga do Data Warehouse
-- ----------------------------------------------------------------------------
-- Cada bloco abaixo e executado separadamente pelo script src/etl_dw.py, que
-- cronometra as etapas individualmente. O separador de blocos e a linha
-- "-- @@bloco: <nome>".
--
-- Transformacoes aplicadas:
--   T1. Achatamento de hierarquias (juncoes resolvidas UMA VEZ, na carga).
--   T2. Geracao de chaves substitutas inteiras e sequenciais.
--   T3. Criacao de atributos derivados (faixa de preco, faixa de parcelas,
--       nome do mes, indicador de fim de semana).
--   T4. Calculo antecipado das metricas (valor bruto, desconto, liquido).
--   T5. Limpeza: pedidos cancelados nao entram no fato de vendas efetivadas.
-- ============================================================================

-- @@bloco: dim_tempo
-- Dimensao de tempo gerada por calendario, e nao extraida da origem.
-- Chave substituta no formato AAAAMMDD (chave inteligente / smart key).
INSERT INTO dw.dim_tempo
SELECT
    CAST(strftime(d, '%Y%m%d') AS INTEGER)      AS tempo_sk,
    d                                           AS data,
    year(d)                                     AS ano,
    quarter(d)                                  AS trimestre,
    month(d)                                    AS mes,
    CASE month(d)
        WHEN 1 THEN 'Janeiro'   WHEN 2 THEN 'Fevereiro' WHEN 3 THEN 'Marco'
        WHEN 4 THEN 'Abril'     WHEN 5 THEN 'Maio'      WHEN 6 THEN 'Junho'
        WHEN 7 THEN 'Julho'     WHEN 8 THEN 'Agosto'    WHEN 9 THEN 'Setembro'
        WHEN 10 THEN 'Outubro'  WHEN 11 THEN 'Novembro' ELSE 'Dezembro'
    END                                         AS nome_mes,
    strftime(d, '%Y-%m')                        AS ano_mes,
    day(d)                                      AS dia,
    dayofweek(d)                                AS dia_semana,
    CASE dayofweek(d)
        WHEN 0 THEN 'Domingo' WHEN 1 THEN 'Segunda' WHEN 2 THEN 'Terca'
        WHEN 3 THEN 'Quarta'  WHEN 4 THEN 'Quinta'  WHEN 5 THEN 'Sexta'
        ELSE 'Sabado'
    END                                         AS nome_dia,
    dayofweek(d) IN (0, 6)                      AS fim_semana,
    CASE WHEN month(d) <= 6 THEN 1 ELSE 2 END   AS semestre
FROM (
    SELECT UNNEST(generate_series(DATE '2020-01-01',
                                  DATE '2026-12-31',
                                  INTERVAL 1 DAY))::DATE AS d
);

-- @@bloco: dim_cliente
-- T1: a cadeia clientes -> cidades -> estados e resolvida aqui, uma unica vez.
INSERT INTO dw.dim_cliente
SELECT
    ROW_NUMBER() OVER (ORDER BY c.cliente_id)   AS cliente_sk,
    c.cliente_id,
    c.nome_cliente,
    ci.nome_cidade,
    e.uf,
    e.nome_estado,
    e.regiao,
    c.data_cadastro
FROM oltp.clientes c
JOIN oltp.cidades  ci ON ci.cidade_id = c.cidade_id
JOIN oltp.estados  e  ON e.estado_id  = ci.estado_id;

-- @@bloco: dim_produto
-- T3: faixa_preco e um atributo derivado, inexistente na origem. Passa a ser
-- um eixo de analise sem custo de calculo no momento da consulta.
INSERT INTO dw.dim_produto
SELECT
    ROW_NUMBER() OVER (ORDER BY p.produto_id)   AS produto_sk,
    p.produto_id,
    p.nome_produto,
    ca.nome_categoria,
    ca.departamento,
    p.preco_base,
    CASE
        WHEN p.preco_base <  50  THEN 'Ate R$ 50'
        WHEN p.preco_base < 150  THEN 'R$ 50 a 150'
        WHEN p.preco_base < 400  THEN 'R$ 150 a 400'
        WHEN p.preco_base < 1000 THEN 'R$ 400 a 1.000'
        ELSE 'Acima de R$ 1.000'
    END                                         AS faixa_preco
FROM oltp.produtos   p
JOIN oltp.categorias ca ON ca.categoria_id = p.categoria_id;

-- @@bloco: dim_vendedor
INSERT INTO dw.dim_vendedor
SELECT
    ROW_NUMBER() OVER (ORDER BY v.vendedor_id)  AS vendedor_sk,
    v.vendedor_id,
    v.nome_vendedor,
    ci.nome_cidade,
    e.uf,
    e.regiao
FROM oltp.vendedores v
JOIN oltp.cidades    ci ON ci.cidade_id = v.cidade_id
JOIN oltp.estados    e  ON e.estado_id  = ci.estado_id;

-- @@bloco: dim_pagamento
-- Junk dimension: produto cartesiano das combinacoes efetivamente observadas.
INSERT INTO dw.dim_pagamento
SELECT
    ROW_NUMBER() OVER (ORDER BY tipo_pagamento, num_parcelas) AS pagamento_sk,
    tipo_pagamento,
    num_parcelas,
    CASE
        WHEN num_parcelas = 1 THEN 'A vista'
        WHEN num_parcelas <= 3 THEN '2 a 3 parcelas'
        WHEN num_parcelas <= 6 THEN '4 a 6 parcelas'
        ELSE 'Acima de 6 parcelas'
    END                                                       AS faixa_parcelas,
    num_parcelas = 1                                          AS a_vista
FROM (SELECT DISTINCT tipo_pagamento, num_parcelas FROM oltp.pagamentos);

-- @@bloco: fato_vendas
-- Lookup das chaves substitutas + calculo antecipado das metricas.
-- T5: pedidos cancelados sao filtrados (regra de negocio aplicada na carga).
INSERT INTO dw.fato_vendas
SELECT
    t.tempo_sk,
    dc.cliente_sk,
    dp.produto_sk,
    dv.vendedor_sk,
    dpg.pagamento_sk,
    i.pedido_id,
    i.item_seq,
    i.quantidade,
    ROUND(i.quantidade * i.preco_unitario, 2)                       AS valor_bruto,
    ROUND(i.quantidade * i.preco_unitario * i.desconto_pct, 2)      AS valor_desconto,
    i.valor_frete,
    ROUND(i.quantidade * i.preco_unitario * (1 - i.desconto_pct)
          + i.valor_frete, 2)                                       AS valor_liquido
FROM oltp.itens_pedido i
JOIN oltp.pedidos      ped ON ped.pedido_id      = i.pedido_id
JOIN oltp.pagamentos   pag ON pag.pedido_id      = ped.pedido_id
JOIN dw.dim_tempo      t   ON t.data             = ped.data_pedido
JOIN dw.dim_cliente    dc  ON dc.cliente_id      = ped.cliente_id
JOIN dw.dim_produto    dp  ON dp.produto_id      = i.produto_id
JOIN dw.dim_vendedor   dv  ON dv.vendedor_id     = i.vendedor_id
JOIN dw.dim_pagamento  dpg ON dpg.tipo_pagamento = pag.tipo_pagamento
                          AND dpg.num_parcelas   = pag.num_parcelas
WHERE ped.status_pedido <> 'cancelado';
