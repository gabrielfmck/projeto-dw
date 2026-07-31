"""Funcoes auxiliares compartilhadas entre as etapas do projeto."""

import re
import time
from pathlib import Path

import duckdb

from config import BANCO, DIR_SQL


def conectar(somente_leitura: bool = False):
    """Abre conexao com o banco DuckDB do projeto."""
    return duckdb.connect(str(BANCO), read_only=somente_leitura)


def ler_sql(nome_arquivo: str) -> str:
    return (DIR_SQL / nome_arquivo).read_text(encoding="utf-8")


def blocos_sql(nome_arquivo: str):
    """
    Divide um arquivo .sql em blocos nomeados.

    Blocos sao delimitados por comentarios no formato:
        -- @@bloco: nome_do_bloco
    Retorna uma lista de tuplas (nome, comando_sql).
    """
    texto = ler_sql(nome_arquivo)
    partes = re.split(r"^--\s*@@bloco:\s*(\S+)\s*$", texto, flags=re.MULTILINE)
    # partes[0] e o cabecalho antes do primeiro marcador
    resultado = []
    for i in range(1, len(partes), 2):
        nome = partes[i].strip()
        corpo = partes[i + 1].strip()
        if corpo:
            resultado.append((nome, corpo))
    return resultado


def consultas_nomeadas(nome_arquivo: str) -> dict:
    """
    Le um arquivo de consultas anotado com marcadores:
        -- @@consulta: Q1 | Titulo legivel da consulta
    Retorna {"Q1": {"titulo": ..., "sql": ...}, ...}
    """
    texto = ler_sql(nome_arquivo)
    partes = re.split(r"^--\s*@@consulta:\s*(\S+)\s*\|\s*(.+?)\s*$",
                      texto, flags=re.MULTILINE)
    consultas = {}
    for i in range(1, len(partes), 3):
        cod = partes[i].strip()
        titulo = partes[i + 1].strip()
        sql = partes[i + 2].strip().rstrip(";")
        if sql:
            consultas[cod] = {"titulo": titulo, "sql": sql}
    return consultas


def cronometrar(funcao, *args, **kwargs):
    """Executa `funcao` e devolve (resultado, tempo_em_segundos)."""
    t0 = time.perf_counter()
    r = funcao(*args, **kwargs)
    return r, time.perf_counter() - t0


def tamanho_mb(caminho: Path) -> float:
    return caminho.stat().st_size / (1024 * 1024)


def titulo(texto: str):
    print()
    print("=" * 72)
    print(texto)
    print("=" * 72)
