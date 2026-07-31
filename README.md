# Data Warehouse na prática

Comparação medida entre **modelagem normalizada (3FN)**, **esquema estrela** e
**agregação materializada**, sobre a mesma base de dados e o mesmo motor.

> Projeto Final da disciplina de **Banco de Dados II** — Sistemas de Informação,
> Universidade Federal de Uberlândia.
> Gabriel Fernandes e Rafael de Carvalho Lemos · Prof. Igor da Penha Natal.

---

## O que este projeto faz

1. Gera uma base transacional sintética de e-commerce (~955 mil itens de pedido).
2. Carrega essa base em um **esquema normalizado em 3FN**, com PK, FK e índices.
3. Executa um **ETL** que constrói um **esquema estrela** (1 fato + 5 dimensões).
4. Materializa uma **tabela agregada** sobre o esquema estrela.
5. Roda cinco consultas analíticas nas três configurações, **verificando que os
   resultados são equivalentes** antes de medir tempo.
6. Mede tempo, espaço em disco, custo de carga e planos de execução, gravando
   tudo em `resultados/`.

## Como executar

```bash
pip install -r requirements.txt
python run_all.py
```

Leva de 1 a 3 minutos em um notebook comum. Ao final:

| Onde | O que |
|---|---|
| `dados/bruto/` | CSVs da base transacional simulada |
| `dados/loja.duckdb` | banco com os três esquemas |
| `resultados/` | benchmark, equivalência, planos, operadores, armazenamento, ambiente |

### Demonstração das operações OLAP

```bash
python src/demo_olap.py --pausa
```

Executa e explica roll-up, drill-down, slice, dice, pivot e ranking com função
de janela. É o que usamos na apresentação.

### Executar etapas isoladas

```bash
cd src
python gerar_dados.py          # 1. base sintética
python carregar_oltp.py        # 2. esquema 3FN
python etl_dw.py               # 3. ETL + esquema estrela + agregado
python benchmark.py            # 4. experimento
```

## Estrutura

```
projeto-dw/
├── run_all.py                  pipeline completo
├── requirements.txt
├── src/
│   ├── config.py               parâmetros (volume, semente, repetições)
│   ├── gerar_dados.py          gerador da base transacional
│   ├── carregar_oltp.py        esquema normalizado 3FN
│   ├── etl_dw.py               ETL + validação da carga
│   ├── benchmark.py            protocolo de medição
│   ├── demo_olap.py            demonstração das operações OLAP
│   └── util.py
└── sql/
    ├── 01_esquema_oltp.sql
    ├── 02_esquema_dw.sql
    ├── 03_esquema_agregado.sql
    ├── 04_etl_carga_dw.sql
    ├── 05_consultas_oltp.sql
    ├── 06_consultas_dw.sql
    └── 07_consultas_agregado.sql
```

## Resultados obtidos

Medido em Linux, 2 núcleos, DuckDB 1.5.5, com 925.895 linhas na tabela fato.
Os valores absolutos dependem da máquina; as relações entre eles, não tanto.

| | OLTP (3FN) | DW (estrela) | DW + agregado |
|---|---|---|---|
| Tempo médio das consultas | 45,5 ms | 17,2 ms | 2,6 ms |
| Ganho médio | linha de base | **3,1×** | **16,1×** |
| Ganho máximo | — | 7,5× (Q5) | 26,5× (Q5) |
| Espaço em disco | 14,0 MB | 16,3 MB | 1,26 MB |
| Junções na Q1 | 4 | 2 | 0 |

O agregado responde quatro das cinco consultas: a Q4 pede o grão de produto, mais
fino que o grão em que ele foi materializado. As médias da coluna do agregado
consideram apenas essas quatro. É a limitação estrutural das tabelas agregadas —
elas respondem no seu grão ou acima dele, e por isso o detalhe precisa continuar
existindo ao lado.

O ETL completo custa cerca de 7,2 s — pago uma vez por ciclo de carga.

> Ambiente da medição: AMD Ryzen 5 3600, 2 núcleos lógicos disponíveis ao processo,
> 3,8 GB de memória, Python 3.10.12, DuckDB 1.5.5. Ao reexecutar em outra máquina
> os valores mudam; as **relações** entre eles são estáveis.

## Notas de implementação

**Por que dados sintéticos.** A semente é fixa (`SEMENTE = 42` em
`src/config.py`), então qualquer execução em qualquer máquina produz exatamente
a mesma base. A estrutura reproduz a do conjunto público Olist, sem exigir
download nem cadastro. O volume é parâmetro, o que permite variar a escala.

**Por que DuckDB.** É colunar e vetorizado, portanto representativo da classe de
motor usada em Data Warehouse — e é embarcado, sem servidor. Mais importante:
as três configurações vivem no mesmo banco e no mesmo processo, de modo que a
diferença medida isola a modelagem.

**Verificação de equivalência.** Antes de medir tempo, o benchmark compara os
resultados das três configurações linha a linha. Se divergirem, ele avisa. Isso
existe porque a primeira versão do experimento comparava consultas que davam
resultados ligeiramente diferentes por arredondamento — e os tempos pareciam
corretos.

**Variável de ambiente `DW_BANCO`.** Se a pasta do projeto estiver em um drive
de rede ou sincronizado (OneDrive, Google Drive), o DuckDB pode falhar ao
gravar o arquivo de log. Nesse caso, aponte o banco para um caminho local:

```bash
# Windows (PowerShell)
$env:DW_BANCO = "C:\temp\loja.duckdb"; python run_all.py
# Linux / macOS
DW_BANCO=/tmp/loja.duckdb python run_all.py
```

## Ajustar a escala do experimento

Em `src/config.py`:

```python
N_PEDIDOS    = int(500_000 * _ESCALA)   # ~955 mil itens de pedido
N_REPETICOES = 11                       # execuções por consulta
N_DESCARTE   = 3                        # execuções de aquecimento descartadas
```

Descartadas as 3 primeiras de cada série, cada média reportada vem de 8 execuções.

Para um teste rápido sem editar o arquivo, a variável `DW_ESCALA` multiplica o
volume gerado: `DW_ESCALA=0.05 python run_all.py` roda em segundos.

## Licença

Trabalho acadêmico. Uso livre para fins educacionais.
