#!/usr/bin/env python3
"""
run_tests.py — Ponto de entrada para execução completa da suite de testes IRPF 2022.

Uso:
  python run_tests.py                    # executa todos os testes
  python run_tests.py --apenas-calculo   # pula testes web (mais rápido)
  python run_tests.py --apenas-web       # apenas testes de integração web
  python run_tests.py --analise          # gera relatório de análise sem pytest
"""

import sys
import os
import argparse
import logging
import json
import subprocess
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# Garante que o src/ esteja no path
sys.path.insert(0, os.path.dirname(__file__))


def executar_pytest(marcadores: str = None, extras: list = None) -> int:
    """Executa o pytest e retorna o código de saída."""
    cmd = [sys.executable, "-m", "pytest"]
    if marcadores:
        cmd += ["-m", marcadores]
    if extras:
        cmd += extras
    logger.info("Comando: %s", " ".join(cmd))
    return subprocess.call(cmd)


def executar_analise_standalone():
    """
    Executa análise usando apenas a calculadora (sem Selenium).
    Útil quando o site está indisponível.
    """
    from src.analysis.analisador_irpf import AnalisadorIRPF, CalculadoraIRPF2022
    from src.analysis.gerador_relatorio import GeradorRelatorio
    from src.config import VALORES_TESTE_ANUAIS

    logger.info("=" * 60)
    logger.info("ANÁLISE STANDALONE — Calculadora IRPF 2022")
    logger.info("=" * 60)

    calc = CalculadoraIRPF2022()
    analisador = AnalisadorIRPF()

    for renda in VALORES_TESTE_ANUAIS:
        if renda == 0:
            imp, aliq, faixa = 0.0, 0.0, 1
        else:
            imp, aliq, faixa = calc.calcular_imposto_anual(renda)

        resultado = {
            "valor_entrada": renda,
            "imposto_devido": imp,
            "aliquota_efetiva": aliq,
            "base_calculo": renda,
            "sucesso": True,
            "fonte": "calculadora_local",
        }
        ponto = analisador.adicionar_resultado(resultado)
        logger.info(
            "R$ %10.2f | Faixa %d | Imposto R$ %8.2f | Alíquota %5.2f%% | %s",
            renda, ponto.faixa_esperada, imp, aliq,
            "✅" if not ponto.anomalias else f"⚠️  {ponto.anomalias}",
        )

    relatorio = analisador.gerar_relatorio()
    os.makedirs("reports", exist_ok=True)
    gerador = GeradorRelatorio(relatorio)
    html = gerador.salvar_html()
    json_f = gerador.salvar_json()

    logger.info("Relatório HTML: %s", html)
    logger.info("Relatório JSON: %s", json_f)
    return relatorio


def main():
    parser = argparse.ArgumentParser(description="Executa testes IRPF 2022")
    parser.add_argument("--apenas-calculo", action="store_true",
                        help="Executa apenas testes de cálculo (sem Selenium)")
    parser.add_argument("--apenas-web", action="store_true",
                        help="Executa apenas testes de integração web")
    parser.add_argument("--analise", action="store_true",
                        help="Executa análise standalone sem pytest")
    args = parser.parse_args()

    logger.info("=" * 60)
    logger.info("Suite IRPF 2022 — %s", datetime.now().strftime("%d/%m/%Y %H:%M"))
    logger.info("=" * 60)

    if args.analise:
        relatorio = executar_analise_standalone()
        sys.exit(0 if not relatorio.anomalias else 1)

    if args.apenas_calculo:
        marcadores = "valor_minimo or faixa_tributaria or anomalia"
        # Exclui testes que requerem web
        codigo = executar_pytest(
            marcadores=None,
            extras=["--ignore=src/tests", "-k", "not web"],
        )
    elif args.apenas_web:
        codigo = executar_pytest(extras=["-k", "web"])
    else:
        # Execução completa
        codigo = executar_pytest()

    # Exibe resumo dos relatórios gerados
    if os.path.exists("reports"):
        arquivos = os.listdir("reports")
        logger.info("Arquivos gerados em /reports:")
        for a in arquivos:
            tam = os.path.getsize(os.path.join("reports", a))
            logger.info("  %-40s %6d bytes", a, tam)

    sys.exit(codigo)


if __name__ == "__main__":
    main()
