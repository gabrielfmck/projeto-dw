"""
Etapa 1 - Geracao da base de dados sintetica (sistema transacional simulado).

Simula a extracao de um sistema OLTP de e-commerce, produzindo arquivos CSV
que representam o "dump" das tabelas operacionais. A estrutura reproduz a
organizacao do conjunto publico Brazilian E-Commerce (Olist), porem gerada
localmente para garantir reprodutibilidade exata e dispensar downloads.

Distribuicoes propositalmente nao uniformes:
  - concentracao de vendas em poucos produtos/clientes (efeito Pareto);
  - sazonalidade mensal (pico em novembro/dezembro);
  - crescimento de volume ao longo dos anos;
  - queda de volume em finais de semana.

Saida: dados/bruto/*.csv
"""

import time
import numpy as np
import pandas as pd

from config import (
    DIR_BRUTO, SEMENTE, N_ESTADOS, N_CIDADES, N_CATEGORIAS, N_CLIENTES,
    N_PRODUTOS, N_VENDEDORES, N_PEDIDOS, DATA_INICIO, DATA_FIM,
)

rng = np.random.default_rng(SEMENTE)

UF = ["AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS",
      "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC",
      "SP", "SE", "TO"]
NOME_UF = ["Acre", "Alagoas", "Amapa", "Amazonas", "Bahia", "Ceara",
           "Distrito Federal", "Espirito Santo", "Goias", "Maranhao",
           "Mato Grosso", "Mato Grosso do Sul", "Minas Gerais", "Para",
           "Paraiba", "Parana", "Pernambuco", "Piaui", "Rio de Janeiro",
           "Rio Grande do Norte", "Rio Grande do Sul", "Rondonia", "Roraima",
           "Santa Catarina", "Sao Paulo", "Sergipe", "Tocantins"]
REGIAO = ["Norte", "Nordeste", "Norte", "Norte", "Nordeste", "Nordeste",
          "Centro-Oeste", "Sudeste", "Centro-Oeste", "Nordeste",
          "Centro-Oeste", "Centro-Oeste", "Sudeste", "Norte", "Nordeste",
          "Sul", "Nordeste", "Nordeste", "Sudeste", "Nordeste", "Sul",
          "Norte", "Norte", "Sul", "Sudeste", "Nordeste", "Norte"]

DEPARTAMENTOS = ["Casa e Decoracao", "Eletronicos", "Esporte e Lazer",
                 "Informatica", "Moda", "Beleza e Saude", "Livros e Papelaria",
                 "Automotivo"]
TERMOS_CAT = ["basico", "premium", "compacto", "profissional", "infantil",
              "portatil", "classico", "moderno", "economico", "importado"]

TIPOS_PAGAMENTO = ["cartao_credito", "boleto", "pix", "cartao_debito",
                   "voucher"]
PESO_PAGAMENTO = [0.55, 0.17, 0.18, 0.06, 0.04]

STATUS = ["entregue", "enviado", "cancelado", "processando"]
PESO_STATUS = [0.88, 0.06, 0.03, 0.03]


def _zipf(n_itens, n_amostras, alfa=0.75):
    """
    Sorteia indices em [1, n_itens] seguindo uma lei de potencia (Zipf).

    A probabilidade do i-esimo item mais popular e proporcional a 1/i^alfa.
    Quanto maior alfa, maior a concentracao. Isso reproduz o comportamento
    tipico de catalogos de varejo (poucos itens respondem por boa parte do
    faturamento) sem colapsar toda a massa em um unico item, o que
    distorceria as agregacoes.

    A ordem de popularidade e embaralhada para que ela nao fique correlacionada
    com o identificador do registro.
    """
    pesos = 1.0 / np.arange(1, n_itens + 1) ** alfa
    pesos /= pesos.sum()
    posicoes = rng.choice(n_itens, size=n_amostras, p=pesos)
    embaralhado = rng.permutation(n_itens)
    return embaralhado[posicoes].astype(np.int32) + 1


def gerar():
    t0 = time.perf_counter()
    print("=" * 72)
    print("ETAPA 1 - Geracao da base transacional sintetica")
    print("=" * 72)

    # ------------- Geografia (normalizada em 3 tabelas encadeadas) ----------
    estados = pd.DataFrame({
        "estado_id": np.arange(1, N_ESTADOS + 1),
        "uf": UF,
        "nome_estado": NOME_UF,
        "regiao": REGIAO,
    })

    peso_estado = rng.dirichlet(np.ones(N_ESTADOS) * 0.9)
    cidades = pd.DataFrame({
        "cidade_id": np.arange(1, N_CIDADES + 1),
        "nome_cidade": [f"Cidade {i:03d}" for i in range(1, N_CIDADES + 1)],
        "estado_id": rng.choice(np.arange(1, N_ESTADOS + 1), N_CIDADES,
                                p=peso_estado),
    })

    # ------------- Categorias e produtos ------------------------------------
    categorias = pd.DataFrame({
        "categoria_id": np.arange(1, N_CATEGORIAS + 1),
        "nome_categoria": [
            f"{DEPARTAMENTOS[i % len(DEPARTAMENTOS)].split()[0].lower()}"
            f"_{TERMOS_CAT[i % len(TERMOS_CAT)]}_{i:02d}"
            for i in range(1, N_CATEGORIAS + 1)
        ],
        "departamento": [DEPARTAMENTOS[i % len(DEPARTAMENTOS)]
                         for i in range(1, N_CATEGORIAS + 1)],
    })

    preco_base = np.round(np.exp(rng.normal(4.2, 0.9, N_PRODUTOS)) + 9.9, 2)
    produtos = pd.DataFrame({
        "produto_id": np.arange(1, N_PRODUTOS + 1),
        "nome_produto": [f"Produto {i:05d}" for i in range(1, N_PRODUTOS + 1)],
        "categoria_id": rng.integers(1, N_CATEGORIAS + 1, N_PRODUTOS),
        "preco_base": np.clip(preco_base, 9.9, 4999.0),
        "peso_gramas": rng.integers(50, 15000, N_PRODUTOS),
    })

    # ------------- Clientes e vendedores ------------------------------------
    clientes = pd.DataFrame({
        "cliente_id": np.arange(1, N_CLIENTES + 1),
        "nome_cliente": [f"Cliente {i:06d}" for i in range(1, N_CLIENTES + 1)],
        "cidade_id": rng.integers(1, N_CIDADES + 1, N_CLIENTES),
        "data_cadastro": pd.to_datetime(DATA_INICIO) - pd.to_timedelta(
            rng.integers(0, 900, N_CLIENTES), unit="D"),
    })

    vendedores = pd.DataFrame({
        "vendedor_id": np.arange(1, N_VENDEDORES + 1),
        "nome_vendedor": [f"Vendedor {i:04d}"
                          for i in range(1, N_VENDEDORES + 1)],
        "cidade_id": rng.integers(1, N_CIDADES + 1, N_VENDEDORES),
    })

    # ------------- Pedidos ---------------------------------------------------
    dias = pd.date_range(DATA_INICIO, DATA_FIM, freq="D")
    n_dias = len(dias)
    idx = np.arange(n_dias)

    crescimento = 1.0 + 0.35 * (idx / n_dias)
    mes = dias.month.to_numpy()
    sazonal = np.where(mes == 11, 1.9,
              np.where(mes == 12, 1.6,
              np.where(mes == 1, 0.8, 1.0)))
    fds = np.where(dias.dayofweek.to_numpy() >= 5, 0.75, 1.0)
    peso_dia = crescimento * sazonal * fds
    peso_dia = peso_dia / peso_dia.sum()

    dia_sorteado = np.sort(rng.choice(n_dias, size=N_PEDIDOS, p=peso_dia))

    pedidos = pd.DataFrame({
        "pedido_id": np.arange(1, N_PEDIDOS + 1),
        "cliente_id": _zipf(N_CLIENTES, N_PEDIDOS, alfa=0.6),
        "data_pedido": dias.to_numpy()[dia_sorteado],
        "status_pedido": rng.choice(STATUS, N_PEDIDOS, p=PESO_STATUS),
    })

    # ------------- Itens de pedido (grao da futura tabela fato) -------------
    n_itens_pedido = rng.choice([1, 2, 3, 4], N_PEDIDOS,
                                p=[0.42, 0.33, 0.17, 0.08])
    total_itens = int(n_itens_pedido.sum())

    pedido_id_rep = np.repeat(pedidos["pedido_id"].to_numpy(), n_itens_pedido)
    inicio_bloco = np.cumsum(n_itens_pedido) - n_itens_pedido
    item_seq = (np.arange(total_itens)
                - np.repeat(inicio_bloco, n_itens_pedido) + 1).astype(np.int16)

    produto_do_item = _zipf(N_PRODUTOS, total_itens, alfa=0.75)
    preco_tabela = produtos["preco_base"].to_numpy()[produto_do_item - 1]
    fator = np.clip(rng.normal(1.0, 0.06, total_itens), 0.85, 1.15)
    preco_unitario = np.round(preco_tabela * fator, 2)
    desconto_pct = np.where(rng.random(total_itens) < 0.28,
                            rng.uniform(0.05, 0.35, total_itens), 0.0)

    itens_pedido = pd.DataFrame({
        "pedido_id": pedido_id_rep,
        "item_seq": item_seq,
        "produto_id": produto_do_item,
        "vendedor_id": _zipf(N_VENDEDORES, total_itens, alfa=0.8),
        "quantidade": rng.choice([1, 2, 3, 4, 5], total_itens,
                                 p=[0.62, 0.21, 0.10, 0.05, 0.02]),
        "preco_unitario": preco_unitario,
        "desconto_pct": np.round(desconto_pct, 4),
        "valor_frete": np.round(rng.gamma(2.0, 7.0, total_itens) + 4.9, 2),
    })

    # ------------- Pagamentos ------------------------------------------------
    pagamentos = pd.DataFrame({
        "pedido_id": pedidos["pedido_id"],
        "tipo_pagamento": rng.choice(TIPOS_PAGAMENTO, N_PEDIDOS,
                                     p=PESO_PAGAMENTO),
        "num_parcelas": rng.choice([1, 2, 3, 4, 6, 10, 12], N_PEDIDOS,
                                   p=[0.48, 0.14, 0.12, 0.08, 0.09, 0.05,
                                      0.04]),
    })

    # ------------- Gravacao --------------------------------------------------
    tabelas = {
        "estados": estados, "cidades": cidades, "categorias": categorias,
        "produtos": produtos, "clientes": clientes, "vendedores": vendedores,
        "pedidos": pedidos, "itens_pedido": itens_pedido,
        "pagamentos": pagamentos,
    }

    for nome, df in tabelas.items():
        caminho = DIR_BRUTO / f"{nome}.csv"
        df.to_csv(caminho, index=False)
        print(f"  {nome:<15} {len(df):>10,} linhas  ->  dados/bruto/{caminho.name}")

    print(f"\n  Grao da tabela fato: {total_itens:,} itens de pedido")
    print(f"  Concluido em {time.perf_counter() - t0:.1f} s\n")
    return total_itens


if __name__ == "__main__":
    gerar()
