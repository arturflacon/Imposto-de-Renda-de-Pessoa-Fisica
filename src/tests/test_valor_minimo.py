"""
Testes de Valor Mínimo — IRPF 2022
Verifica o comportamento do simulador para rendas na faixa de isenção.
"""

import pytest
import logging
from src.analysis.analisador_irpf import AnalisadorIRPF, CalculadoraIRPF2022

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Casos de teste: valores mínimos e isenção
# ─────────────────────────────────────────────────────────────────────────────

CASOS_ISENCAO = [
    pytest.param(0.00,       id="renda_zero"),
    pytest.param(100.00,     id="renda_minima"),
    pytest.param(1_000.00,   id="renda_baixa"),
    pytest.param(12_000.00,  id="renda_mensal_1000"),
    pytest.param(22_847.76,  id="teto_isencao_anual"),  # R$ 1.903,98 × 12
]

CASOS_INICIO_TRIBUTACAO = [
    pytest.param(22_847.77,  id="primeiro_centavo_tributavel"),
    pytest.param(23_000.00,  id="logo_acima_isencao"),
]


class TestValorMinimo:
    """Testa se o simulador respeita a faixa de isenção (Faixa 1)."""

    # ── Testes puramente de cálculo (sem automação web) ──────────────────────

    @pytest.mark.valor_minimo
    @pytest.mark.parametrize("renda_anual", CASOS_ISENCAO)
    def test_calculo_isencao_esperado(self, renda_anual):
        """
        Verifica que a calculadora interna retorna imposto zero
        para rendas abaixo do teto de isenção anual (R$ 22.847,76).
        """
        calc = CalculadoraIRPF2022()
        imposto, aliquota, faixa = calc.calcular_imposto_anual(renda_anual)

        assert faixa == 1, (
            f"Renda R$ {renda_anual:.2f} deveria estar na Faixa 1 (isenta), "
            f"mas ficou na Faixa {faixa}"
        )
        assert imposto == 0.00, (
            f"Imposto para renda isenta R$ {renda_anual:.2f} deveria ser R$ 0,00, "
            f"mas foi R$ {imposto:.2f}"
        )
        assert aliquota == 0.00, (
            f"Alíquota efetiva para renda isenta deveria ser 0%, mas foi {aliquota:.2f}%"
        )
        logger.info("[ISENTO] R$ %.2f → Imposto=R$ %.2f | Alíq=%.2f%%", renda_anual, imposto, aliquota)

    @pytest.mark.valor_minimo
    def test_renda_zero_sem_imposto(self):
        """Renda zero não deve gerar imposto nem lançar exceção."""
        calc = CalculadoraIRPF2022()
        imposto, aliquota, faixa = calc.calcular_imposto_anual(0.0)
        assert imposto == 0.0
        assert aliquota == 0.0
        assert faixa == 1

    @pytest.mark.valor_minimo
    @pytest.mark.parametrize("renda_anual", CASOS_INICIO_TRIBUTACAO)
    def test_inicio_tributacao_esperado(self, renda_anual):
        """
        Verifica que rendas acima do teto de isenção entram na Faixa 2 (7,5%).
        Nota: no primeiro centavo acima do teto (R$ 22.847,77) o imposto ainda
        arredonda para R$ 0,00 — toleramos isso e validamos apenas a faixa.
        """
        calc = CalculadoraIRPF2022()
        imposto, aliquota, faixa = calc.calcular_imposto_anual(renda_anual)

        assert faixa == 2, (
            f"Renda R$ {renda_anual:.2f} deveria estar na Faixa 2 (7,5%), "
            f"mas ficou na Faixa {faixa}"
        )
        assert imposto >= 0, (
            f"Imposto não pode ser negativo para renda R$ {renda_anual:.2f}"
        )
        # Para valores significativamente acima do teto de isenção esperamos imposto > 0
        if renda_anual >= 23_000:
            assert imposto > 0, (
                f"Renda R$ {renda_anual:.2f} deveria gerar imposto positivo, "
                f"mas foi R$ {imposto:.2f}"
            )
        logger.info(
            "[INICIO TRIBUTAÇÃO] R$ %.2f → Faixa %d | Imposto=R$ %.2f | Alíq=%.4f%%",
            renda_anual, faixa, imposto, aliquota,
        )

    @pytest.mark.valor_minimo
    def test_teto_isencao_exato(self):
        """Exatamente no teto de isenção: deve ser isento."""
        calc = CalculadoraIRPF2022()
        imposto, _, faixa = calc.calcular_imposto_anual(22_847.76)
        assert faixa == 1, "Teto de isenção exato deve estar na Faixa 1"
        assert imposto == 0.00, "Teto de isenção exato deve ter imposto zero"

    @pytest.mark.valor_minimo
    def test_analisador_sem_anomalia_em_rendas_isentas(self):
        """O analisador não deve gerar anomalias para rendas na faixa isenta."""
        analisador = AnalisadorIRPF()
        for renda in [0, 1000, 10000, 22847.76]:
            calc = CalculadoraIRPF2022()
            imp, aliq, _ = calc.calcular_imposto_anual(renda)
            resultado = {
                "valor_entrada": renda,
                "imposto_devido": imp,
                "aliquota_efetiva": aliq,
                "base_calculo": renda,
                "sucesso": True,
            }
            ponto = analisador.adicionar_resultado(resultado)
            assert not ponto.anomalias, (
                f"Renda isenta R$ {renda:.2f} não deveria ter anomalias, "
                f"mas encontrou: {ponto.anomalias}"
            )

    # ── Testes de integração com o simulador web ──────────────────────────────

    @pytest.mark.valor_minimo
    @pytest.mark.parametrize("renda_anual", [
        pytest.param(0.00,       id="renda_zero_web"),
        pytest.param(22_847.76,  id="teto_isencao_web"),
    ])
    def test_simulador_web_isencao(self, simulador, renda_anual):
        """
        Testa o fluxo completo no simulador da Receita:
        preenche renda → coleta resultado → valida isenção.

        NOTA: Se o simulador não devolver dados parseáveis,
        o teste registra aviso mas não falha (limitação de acesso ao site).
        """
        resultado = simulador.simular(renda_anual, ano=2022)

        logger.info(
            "Web → R$ %.2f | Imposto obtido: %s | Alíquota obtida: %s%% | Sucesso: %s",
            renda_anual,
            resultado.get("imposto_devido"),
            resultado.get("aliquota_efetiva"),
            resultado.get("sucesso"),
        )

        # Se o simulador retornou resultado parseável, validamos
        if resultado.get("sucesso") and resultado.get("imposto_devido") is not None:
            assert resultado["imposto_devido"] >= 0, (
                "Imposto não pode ser negativo"
            )
            # Na faixa isenta esperamos imposto zero ou próximo de zero
            assert resultado["imposto_devido"] < 1.00, (
                f"Renda isenta R$ {renda_anual:.2f} não deveria ter "
                f"imposto, mas obteve R$ {resultado['imposto_devido']:.2f}"
            )
        else:
            pytest.skip(
                f"Simulador não retornou dados parseáveis para R$ {renda_anual:.2f} "
                "(verificar disponibilidade do site e seletores HTML)"
            )
