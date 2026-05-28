"""
Módulo de Análise Automatizada de Alíquotas IRPF 2022.

Implementa análise orientada a IA/lógica automatizada para:
  - Identificar padrões de progressividade
  - Detectar mudanças de faixa tributária
  - Apontar anomalias nos resultados coletados
  - Validar consistência dos cálculos contra a tabela oficial
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import List, Optional, Tuple
from src.config import FAIXAS_IRPF_2022, TOLERANCIA_ALIQUOTA, TOLERANCIA_IMPOSTO

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Estruturas de dados
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class PontoSimulacao:
    """Representa um resultado individual coletado do simulador."""
    valor_anual: float
    imposto_devido: Optional[float]
    aliquota_efetiva: Optional[float]
    base_calculo: Optional[float]
    faixa_esperada: int = 0
    aliquota_esperada: float = 0.0
    imposto_esperado: float = 0.0
    sucesso: bool = False
    anomalias: List[str] = field(default_factory=list)


@dataclass
class ResultadoAnalise:
    """Resumo completo da análise de um conjunto de simulações."""
    total_pontos: int = 0
    pontos_validos: int = 0
    mudancas_faixa_detectadas: List[Tuple[float, int, int]] = field(default_factory=list)
    anomalias: List[dict] = field(default_factory=list)
    consistencia_geral: float = 0.0       # 0–100 %
    progressividade_ok: bool = True
    detalhes: List[dict] = field(default_factory=list)


# ─────────────────────────────────────────────────────────────────────────────
# Calculadora fiscal (tabela 2022)
# ─────────────────────────────────────────────────────────────────────────────

class CalculadoraIRPF2022:
    """
    Calcula o IRPF esperado com base na tabela progressiva 2022.
    Permite comparar os resultados do simulador oficial com os valores teóricos.
    """

    @staticmethod
    def faixa_para_renda_anual(renda_anual: float) -> dict:
        """Retorna a faixa correspondente à renda anual informada."""
        renda_mensal = renda_anual / 12
        for faixa in FAIXAS_IRPF_2022:
            if faixa["limite_inferior"] <= renda_mensal <= faixa["limite_superior"]:
                return faixa
        return FAIXAS_IRPF_2022[-1]  # 27,5%

    @staticmethod
    def calcular_imposto_anual(renda_anual: float) -> Tuple[float, float, int]:
        """
        Calcula imposto anual, alíquota efetiva e número da faixa.

        Fórmula correta (tabela progressiva mensal × 12):
          imposto_mensal = max(0, renda_mensal × aliquota − deducao)
          imposto_anual  = imposto_mensal × 12

        Nota: para exatamente o primeiro centavo acima do teto de isenção
        o imposto ainda arredonda para zero (diferença < R$ 0,01).

        Retorna: (imposto_anual, aliquota_efetiva_pct, numero_faixa)
        """
        if renda_anual <= 0:
            return 0.0, 0.0, 1

        renda_mensal = renda_anual / 12.0
        faixa = FAIXAS_IRPF_2022[-1]  # default: maior faixa

        for f in FAIXAS_IRPF_2022:
            if renda_mensal <= f["limite_superior"]:
                faixa = f
                break

        imposto_mensal = max(0.0, renda_mensal * (faixa["aliquota"] / 100.0) - faixa["deducao"])
        imposto_anual = round(imposto_mensal * 12.0, 2)

        aliquota_efetiva = round((imposto_anual / renda_anual) * 100.0, 4) if renda_anual > 0 else 0.0

        return imposto_anual, aliquota_efetiva, faixa["faixa"]


# ─────────────────────────────────────────────────────────────────────────────
# Motor de análise
# ─────────────────────────────────────────────────────────────────────────────

class AnalisadorIRPF:
    """
    Motor de análise orientada a lógica automatizada.
    Recebe os resultados brutos do simulador e produz diagnósticos.
    """

    def __init__(self):
        self.calculadora = CalculadoraIRPF2022()
        self.pontos: List[PontoSimulacao] = []

    # ── Ingestão de dados ─────────────────────────────────────────────────────

    def adicionar_resultado(self, resultado_simulador: dict) -> PontoSimulacao:
        """
        Converte um resultado bruto do simulador em PontoSimulacao,
        enriquece com os valores esperados e detecta anomalias.
        """
        valor = resultado_simulador.get("valor_entrada", 0)
        imp_obt = resultado_simulador.get("imposto_devido")
        aliq_obt = resultado_simulador.get("aliquota_efetiva")
        base_obt = resultado_simulador.get("base_calculo")

        imp_esp, aliq_esp, faixa_esp = self.calculadora.calcular_imposto_anual(valor)

        ponto = PontoSimulacao(
            valor_anual=valor,
            imposto_devido=imp_obt,
            aliquota_efetiva=aliq_obt,
            base_calculo=base_obt,
            faixa_esperada=faixa_esp,
            aliquota_esperada=aliq_esp,
            imposto_esperado=imp_esp,
            sucesso=resultado_simulador.get("sucesso", False),
        )

        ponto.anomalias = self._detectar_anomalias_ponto(ponto)
        self.pontos.append(ponto)
        return ponto

    # ── Detecção de anomalias por ponto ──────────────────────────────────────

    def _detectar_anomalias_ponto(self, ponto: PontoSimulacao) -> List[str]:
        """Regras de detecção de anomalias para um único ponto."""
        anomalias = []

        if not ponto.sucesso:
            anomalias.append("FALHA_SIMULACAO: simulador não retornou resultado válido")
            return anomalias

        # 1. Divergência no imposto
        if ponto.imposto_devido is not None:
            diff_imp = abs(ponto.imposto_devido - ponto.imposto_esperado)
            if diff_imp > TOLERANCIA_IMPOSTO:
                anomalias.append(
                    f"DIVERGENCIA_IMPOSTO: obtido=R${ponto.imposto_devido:.2f} "
                    f"esperado=R${ponto.imposto_esperado:.2f} diff=R${diff_imp:.2f}"
                )

        # 2. Divergência na alíquota efetiva
        if ponto.aliquota_efetiva is not None:
            diff_aliq = abs(ponto.aliquota_efetiva - ponto.aliquota_esperada)
            if diff_aliq > TOLERANCIA_ALIQUOTA:
                anomalias.append(
                    f"DIVERGENCIA_ALIQUOTA: obtida={ponto.aliquota_efetiva:.2f}% "
                    f"esperada={ponto.aliquota_esperada:.2f}% diff={diff_aliq:.2f}%"
                )

        # 3. Imposto negativo
        if ponto.imposto_devido is not None and ponto.imposto_devido < 0:
            anomalias.append(f"IMPOSTO_NEGATIVO: R${ponto.imposto_devido:.2f}")

        # 4. Alíquota efetiva > alíquota marginal máxima (27,5%)
        if ponto.aliquota_efetiva is not None and ponto.aliquota_efetiva > 27.5:
            anomalias.append(
                f"ALIQUOTA_ACIMA_MAXIMO: {ponto.aliquota_efetiva:.2f}% > 27,5%"
            )

        # 5. Isento mas com imposto
        if ponto.valor_anual <= 22_847.76 and ponto.imposto_devido and ponto.imposto_devido > 0.05:
            anomalias.append(
                f"ISENTO_COM_IMPOSTO: renda={ponto.valor_anual:.2f} "
                f"imposto=R${ponto.imposto_devido:.2f}"
            )

        return anomalias

    # ── Análise de série temporal ─────────────────────────────────────────────

    def detectar_mudancas_faixa(self) -> List[Tuple[float, int, int]]:
        """
        Detecta transições de faixa ao longo da série de pontos ordenada por renda.
        Retorna lista de (valor_anual, faixa_anterior, faixa_atual).
        """
        ordenados = sorted(self.pontos, key=lambda p: p.valor_anual)
        mudancas = []
        faixa_ant = None

        for p in ordenados:
            if faixa_ant is not None and p.faixa_esperada != faixa_ant:
                mudancas.append((p.valor_anual, faixa_ant, p.faixa_esperada))
                logger.info(
                    "Mudança de faixa detectada em R$ %.2f: Faixa %s → Faixa %s",
                    p.valor_anual, faixa_ant, p.faixa_esperada,
                )
            faixa_ant = p.faixa_esperada

        return mudancas

    def verificar_progressividade(self) -> bool:
        """
        Verifica se a alíquota efetiva é monotonicamente não decrescente.
        Violações indicam regressividade — uma anomalia grave.
        """
        ordenados = sorted(
            [p for p in self.pontos if p.aliquota_efetiva is not None],
            key=lambda p: p.valor_anual,
        )
        ok = True
        for i in range(1, len(ordenados)):
            ant = ordenados[i - 1]
            cur = ordenados[i]
            if cur.aliquota_efetiva < ant.aliquota_efetiva - TOLERANCIA_ALIQUOTA:
                logger.warning(
                    "REGRESSIVIDADE: R$ %.2f → %.2f%% depois R$ %.2f → %.2f%%",
                    ant.valor_anual, ant.aliquota_efetiva,
                    cur.valor_anual, cur.aliquota_efetiva,
                )
                ok = False
        return ok

    # ── Relatório final ───────────────────────────────────────────────────────

    def gerar_relatorio(self) -> ResultadoAnalise:
        """Consolida toda a análise em um ResultadoAnalise."""
        relatorio = ResultadoAnalise()
        relatorio.total_pontos = len(self.pontos)
        relatorio.pontos_validos = sum(1 for p in self.pontos if p.sucesso)
        relatorio.mudancas_faixa_detectadas = self.detectar_mudancas_faixa()
        relatorio.progressividade_ok = self.verificar_progressividade()

        todas_anomalias = []
        for p in self.pontos:
            for a in p.anomalias:
                todas_anomalias.append({"valor": p.valor_anual, "anomalia": a})
        relatorio.anomalias = todas_anomalias

        pontos_ok = sum(1 for p in self.pontos if p.sucesso and not p.anomalias)
        relatorio.consistencia_geral = (
            round(pontos_ok / relatorio.total_pontos * 100, 1)
            if relatorio.total_pontos > 0 else 0.0
        )

        relatorio.detalhes = [
            {
                "valor_anual": p.valor_anual,
                "imposto_obtido": p.imposto_devido,
                "imposto_esperado": p.imposto_esperado,
                "aliquota_obtida": p.aliquota_efetiva,
                "aliquota_esperada": p.aliquota_esperada,
                "faixa_esperada": p.faixa_esperada,
                "anomalias": p.anomalias,
                "sucesso": p.sucesso,
            }
            for p in sorted(self.pontos, key=lambda p: p.valor_anual)
        ]

        self._logar_relatorio(relatorio)
        return relatorio

    @staticmethod
    def _logar_relatorio(r: ResultadoAnalise) -> None:
        logger.info("=" * 70)
        logger.info("RELATÓRIO DE ANÁLISE IRPF 2022")
        logger.info("=" * 70)
        logger.info("Pontos simulados  : %s", r.total_pontos)
        logger.info("Pontos válidos    : %s", r.pontos_validos)
        logger.info("Consistência geral: %.1f%%", r.consistencia_geral)
        logger.info("Progressividade OK: %s", r.progressividade_ok)
        logger.info("Mudanças de faixa : %s", len(r.mudancas_faixa_detectadas))
        for v, fa, fb in r.mudancas_faixa_detectadas:
            logger.info("  → R$ %.2f  Faixa %s → Faixa %s", v, fa, fb)
        logger.info("Anomalias totais  : %s", len(r.anomalias))
        for a in r.anomalias:
            logger.warning("  [R$ %.2f] %s", a["valor"], a["anomalia"])
        logger.info("=" * 70)
