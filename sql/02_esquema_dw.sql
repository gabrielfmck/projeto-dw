-- ============================================================================
-- ESQUEMA DO DATA WAREHOUSE - modelo dimensional em estrela (star schema)
-- ----------------------------------------------------------------------------
-- Uma tabela fato central (fato_vendas) cercada por cinco dimensoes ligadas
-- por chaves substitutas (surrogate keys) inteiras e sequenciais.
--
-- Grao declarado: UMA LINHA POR ITEM DE PEDIDO.
-- Toda a modelagem decorre dessa definicao (Kimball & Ross, 2013).
--
-- As hierarquias que no OLTP exigiam juncoes encadeadas
-- (cliente -> cidade -> estado -> regiao) estao achatadas dentro da propria
-- dimensao. Isso viola a 3FN de proposito: e a troca de redundancia por
-- desempenho de leitura que caracteriza o modelo dimensional.
-- ============================================================================

DROP SCHEMA IF EXISTS dw CASCADE;
CREATE SCHEMA dw;

-- ---------------------------------------------------------------- dimensoes
CREATE TABLE dw.dim_tempo (
    tempo_sk     INTEGER PRIMARY KEY,   -- chave substituta no formato AAAAMMDD
    data         DATE NOT NULL,
    ano          SMALLINT NOT NULL,
    trimestre    SMALLINT NOT NULL,
    mes          SMALLINT NOT NULL,
    nome_mes     VARCHAR(12) NOT NULL,
    ano_mes      VARCHAR(7)  NOT NULL,  -- 'AAAA-MM', pronto para ordenacao
    dia          SMALLINT NOT NULL,
    dia_semana   SMALLINT NOT NULL,
    nome_dia     VARCHAR(15) NOT NULL,
    fim_semana   BOOLEAN NOT NULL,
    semestre     SMALLINT NOT NULL
);

CREATE TABLE dw.dim_cliente (
    cliente_sk    INTEGER PRIMARY KEY,
    cliente_id    INTEGER NOT NULL,     -- chave natural do sistema de origem
    nome_cliente  VARCHAR(80) NOT NULL,
    cidade        VARCHAR(80) NOT NULL, -- hierarquia geografica achatada
    uf            VARCHAR(2)  NOT NULL,
    nome_estado   VARCHAR(60) NOT NULL,
    regiao        VARCHAR(20) NOT NULL,
    data_cadastro DATE
);

CREATE TABLE dw.dim_produto (
    produto_sk     INTEGER PRIMARY KEY,
    produto_id     INTEGER NOT NULL,
    nome_produto   VARCHAR(80) NOT NULL,
    categoria      VARCHAR(80) NOT NULL,  -- hierarquia de produto achatada
    departamento   VARCHAR(40) NOT NULL,
    preco_base     DECIMAL(10,2) NOT NULL,
    faixa_preco    VARCHAR(20) NOT NULL   -- atributo derivado no ETL
);

CREATE TABLE dw.dim_vendedor (
    vendedor_sk   INTEGER PRIMARY KEY,
    vendedor_id   INTEGER NOT NULL,
    nome_vendedor VARCHAR(80) NOT NULL,
    cidade        VARCHAR(80) NOT NULL,
    uf            VARCHAR(2)  NOT NULL,
    regiao        VARCHAR(20) NOT NULL
);

-- Dimensao "lixo" (junk dimension): agrupa atributos de baixa cardinalidade
-- que nao justificam uma dimensao propria.
CREATE TABLE dw.dim_pagamento (
    pagamento_sk   INTEGER PRIMARY KEY,
    tipo_pagamento VARCHAR(30) NOT NULL,
    num_parcelas   SMALLINT NOT NULL,
    faixa_parcelas VARCHAR(20) NOT NULL,
    a_vista        BOOLEAN NOT NULL
);

-- --------------------------------------------------------------- tabela fato
CREATE TABLE dw.fato_vendas (
    tempo_sk       INTEGER NOT NULL REFERENCES dw.dim_tempo(tempo_sk),
    cliente_sk     INTEGER NOT NULL REFERENCES dw.dim_cliente(cliente_sk),
    produto_sk     INTEGER NOT NULL REFERENCES dw.dim_produto(produto_sk),
    vendedor_sk    INTEGER NOT NULL REFERENCES dw.dim_vendedor(vendedor_sk),
    pagamento_sk   INTEGER NOT NULL REFERENCES dw.dim_pagamento(pagamento_sk),
    pedido_id      INTEGER NOT NULL,   -- dimensao degenerada
    item_seq       SMALLINT NOT NULL,
    -- metricas aditivas
    quantidade     INTEGER NOT NULL,
    valor_bruto    DECIMAL(14,2) NOT NULL,
    valor_desconto DECIMAL(14,2) NOT NULL,
    valor_frete    DECIMAL(14,2) NOT NULL,
    valor_liquido  DECIMAL(14,2) NOT NULL
);
