-- ============================================================================
-- ESQUEMA OLTP - modelo relacional normalizado (3a Forma Normal)
-- ----------------------------------------------------------------------------
-- Representa o banco do sistema transacional da loja. Cada entidade tem sua
-- propria tabela e os relacionamentos sao mantidos por chaves estrangeiras.
-- Nenhum atributo descritivo e replicado: para saber a regiao de um cliente e
-- preciso percorrer clientes -> cidades -> estados.
-- ============================================================================

DROP SCHEMA IF EXISTS oltp CASCADE;
CREATE SCHEMA oltp;

CREATE TABLE oltp.estados (
    estado_id    INTEGER PRIMARY KEY,
    uf           VARCHAR(2)  NOT NULL,
    nome_estado  VARCHAR(60) NOT NULL,
    regiao       VARCHAR(20) NOT NULL
);

CREATE TABLE oltp.cidades (
    cidade_id    INTEGER PRIMARY KEY,
    nome_cidade  VARCHAR(80) NOT NULL,
    estado_id    INTEGER NOT NULL REFERENCES oltp.estados(estado_id)
);

CREATE TABLE oltp.categorias (
    categoria_id   INTEGER PRIMARY KEY,
    nome_categoria VARCHAR(80) NOT NULL,
    departamento   VARCHAR(40) NOT NULL
);

CREATE TABLE oltp.produtos (
    produto_id   INTEGER PRIMARY KEY,
    nome_produto VARCHAR(80) NOT NULL,
    categoria_id INTEGER NOT NULL REFERENCES oltp.categorias(categoria_id),
    preco_base   DECIMAL(10,2) NOT NULL,
    peso_gramas  INTEGER
);

CREATE TABLE oltp.clientes (
    cliente_id    INTEGER PRIMARY KEY,
    nome_cliente  VARCHAR(80) NOT NULL,
    cidade_id     INTEGER NOT NULL REFERENCES oltp.cidades(cidade_id),
    data_cadastro DATE
);

CREATE TABLE oltp.vendedores (
    vendedor_id   INTEGER PRIMARY KEY,
    nome_vendedor VARCHAR(80) NOT NULL,
    cidade_id     INTEGER NOT NULL REFERENCES oltp.cidades(cidade_id)
);

CREATE TABLE oltp.pedidos (
    pedido_id     INTEGER PRIMARY KEY,
    cliente_id    INTEGER NOT NULL REFERENCES oltp.clientes(cliente_id),
    data_pedido   DATE NOT NULL,
    status_pedido VARCHAR(20) NOT NULL
);

CREATE TABLE oltp.itens_pedido (
    pedido_id      INTEGER NOT NULL REFERENCES oltp.pedidos(pedido_id),
    item_seq       SMALLINT NOT NULL,
    produto_id     INTEGER NOT NULL REFERENCES oltp.produtos(produto_id),
    vendedor_id    INTEGER NOT NULL REFERENCES oltp.vendedores(vendedor_id),
    quantidade     SMALLINT NOT NULL,
    preco_unitario DECIMAL(10,2) NOT NULL,
    desconto_pct   DECIMAL(6,4) NOT NULL,
    valor_frete    DECIMAL(10,2) NOT NULL,
    PRIMARY KEY (pedido_id, item_seq)
);

CREATE TABLE oltp.pagamentos (
    pedido_id      INTEGER PRIMARY KEY REFERENCES oltp.pedidos(pedido_id),
    tipo_pagamento VARCHAR(30) NOT NULL,
    num_parcelas   SMALLINT NOT NULL
);

-- Indices sobre as chaves estrangeiras mais usadas em juncao.
-- Presentes para que a comparacao com o Data Warehouse seja justa: o esquema
-- normalizado e avaliado na sua melhor configuracao razoavel.
CREATE INDEX idx_itens_produto  ON oltp.itens_pedido(produto_id);
CREATE INDEX idx_itens_vendedor ON oltp.itens_pedido(vendedor_id);
CREATE INDEX idx_pedidos_cliente ON oltp.pedidos(cliente_id);
CREATE INDEX idx_pedidos_data    ON oltp.pedidos(data_pedido);
CREATE INDEX idx_clientes_cidade ON oltp.clientes(cidade_id);
CREATE INDEX idx_produtos_categoria ON oltp.produtos(categoria_id);
