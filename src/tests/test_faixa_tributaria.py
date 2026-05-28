"""
Testes de Mudança de Faixa Tributária — IRPF 2022
Valida o comportamento do simulador nos pontos-limite de cada faixa.
"""

import pytest
import logging
from src.analysis.analisador_irpf import AnalisadorIRPF, CalculadoraIRPF2022
from src.config import FAIXAS_IRPF_2022

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Dados dos limites de faixa (renda anual = mensal × 12)
# ─────────────────────────────────────────────────────────────────────────────

LIMITES_FAIXA = [
    # (renda_anual_abaixo, faixa_esperada_abaixo, renda_anual_acima, faixa_esperada_acima, descricao)
    (22_847.76, 1, 22_847.77, 2, "isento_para_7_5"),
    (33_919.80, 2, 33_919.81, 3, "7_5_para_15"),
    (45_012.60, 3, 45_012.61, 4, "15_para_22_5"),
    (55_976.16, 4, 55_976.17, 5, "22_5_para_27_5"),
]

ALIQUOTAS_POR_FAIXA = {
    1: 0.00,
    2: 7.50,
    3: 15.00,
    4: 22.50,
    5: 27.50,
}


class TestMudancaFaixaTributaria:
    """Testa a transição entre faixas de alíquota do IRPF 2022."""

    # ── Cálculo esperado — testes de unidade ─────────────────────────────────

    @pytest.mark.faixa_tributaria
    @pytest.mark.parametrize(
        "renda_abaixo,faixa_abaixo,renda_acima,faixa_acima,desc",
        LIMITES_FAIXA,
        ids=[l[4] for l in LIMITES_FAIXA],
    )
    def test_transicao_de_faixa_calculo(
        self, renda_abaixo, faixa_abaixo, renda_acima, faixa_acima, desc
    ):
        """
        Verifica que a calculadora interna classifica corretamente
        os valores imediatamente abaixo e acima de cada limite de faixa.
        """
        calc = CalculadoraIRPF2022()

        _, _, f_abaixo = calc.calcular_imposto_anual(renda_abaixo)
        _, _, f_acima  = calc.calcular_imposto_anual(renda_acima)

        assert f_abaixo == faixa_abaixo, (
            f"[{desc}] R$ {renda_abaixo:.2f} → esperado Faixa {faixa_abaixo}, "
            f"obtido Faixa {f_abaixo}"
        )
        assert f_acima == faixa_acima, (
            f"[{desc}] R$ {renda_acima:.2f} → esperado Faixa {faixa_acima}, "
            f"obtido Faixa {f_acima}"
        )

        logger.info(
            "[LIMITE %s] R$ %.2f → F%s | R$ %.2f → F%s",
            desc, renda_abaixo, f_abaixo, renda_acima, f_acima,
        )

    @pytest.mark.faixa_tributaria
    @pytest.mark.parametrize(
        "renda_abaixo,faixa_abaixo,renda_acima,faixa_acima,desc",
        LIMITES_FAIXA,
        ids=[l[4] for l in LIMITES_FAIXA],
    )
    def test_imposto_aumenta_na_transicao(
        self, renda_abaixo, faixa_abaixo, renda_acima, faixa_acima, desc
    ):
        """
        O imposto calculado para renda_acima deve ser maior ou praticamente
        igual ao de renda_abaixo — toleramos até R$ 0,02 de diferença de
        arredondamento nos limites exatos de faixa.
        """
        calc = CalculadoraIRPF2022()
        imp_abaixo, _, _ = calc.calcular_imposto_anual(renda_abaixo)
        imp_acima, _, _  = calc.calcular_imposto_anual(renda_acima)

        # Tolerância de R$ 0,02 para casos de arredondamento nos limites exatos
        assert imp_acima >= imp_abaixo - 0.02, (
            f"[{desc}] Imposto deve crescer (tolerância R$ 0,02): "
            f"R$ {renda_abaixo:.2f} → R$ {imp_abaixo:.2f} | "
            f"R$ {renda_acima:.2f} → R$ {imp_acima:.2f}"
        )

    @pytest.mark.faixa_tributaria
    @pytest.mark.parametrize(
        "renda_abaixo,faixa_abaixo,renda_acima,faixa_acima,desc",
        LIMITES_FAIXA,
        ids=[l[4] for l in LIMITES_FAIXA],
    )
    def test_aliquota_efetiva_abaixo_da_marginal(
        self, renda_abaixo, faixa_abaixo, renda_acima, faixa_acima, desc
    ):
        """
        A alíquota efetiva sempre deve ser menor ou igual à alíquota marginal
        da faixa (característica da tabela progressiva).
        """
        calc = CalculadoraIRPF2022()
        _, aliq_ef, faixa = calc.calcular_imposto_anual(renda_acima)
        aliq_marginal = ALIQUOTAS_POR_FAIXA[faixa]

        assert aliq_ef <= aliq_marginal + 0.01, (
            f"[{desc}] Alíquota efetiva {aliq_ef:.2f}% deve ser ≤ alíquota marginal {aliq_marginal}%"
        )

    @pytest.mark.faixa_tributaria
    def test_todas_as_faixas_sao_alcancadas(self):
        """
        Garante que, para os valores de teste, todas as 5 faixas
        da tabela IRPF 2022 são cobertas.
        """
        calc = CalculadoraIRPF2022()
        faixas_alcancadas = set()

        rendas_teste = [
            10_000,    # Faixa 1
            25_000,    # Faixa 2
            36_000,    # Faixa 3
            46_000,    # Faixa 4
            60_000,    # Faixa 5
        ]
        for r in rendas_teste:
            _, _, f = calc.calcular_imposto_anual(r)
            faixas_alcancadas.add(f)

        assert faixas_alcancadas == {1, 2, 3, 4, 5}, (
            f"Nem todas as faixas foram alcançadas: {faixas_alcancadas}"
        )

    @pytest.mark.faixa_tributaria
    def test_progressividade_completa(self):
        """
        Verifica progressividade em 50 pontos de renda distribuídos
        entre R$ 0 e R$ 200.000.
        """
        calc = CalculadoraIRPF2022()
        analisador = AnalisadorIRPF()

        passo = 200_000 / 50
        for i in range(51):
            renda = round(i * passo, 2)
            imp, aliq, _ = calc.calcular_imposto_anual(renda)
            analisador.adicionar_resultado({
                "valor_entrada": renda,
                "imposto_devido": imp,
                "aliquota_efetiva": aliq,
                "base_calculo": renda,
                "sucesso": True,
            })

        assert analisador.verificar_progressividade(), (
            "A tabela IRPF 2022 deveria ser estritamente progressiva"
        )

    @pytest.mark.faixa_tributaria
    def test_detector_de_mudancas_encontra_4_transicoes(self):
        """
        O analisador deve identificar exatamente 4 mudanças de faixa
        ao percorrer os limites da tabela.
        """
        calc = CalculadoraIRPF2022()
        analisador = AnalisadorIRPF()

        # Pares abaixo/acima de cada limite
        valores = [
            0, 22_847.76, 22_847.77,
            33_919.80, 33_919.81,
            45_012.60, 45_012.61,
            55_976.16, 55_976.17,
            100_000,
        ]
        for r in valores:
            imp, aliq, _ = calc.calcular_imposto_anual(r)
            analisador.adicionar_resultado({
                "valor_entrada": r,
                "imposto_devido": imp,
                "aliquota_efetiva": aliq,
                "base_calculo": r,
                "sucesso": True,
            })

        mudancas = analisador.detectar_mudancas_faixa()
        assert len(mudancas) == 4, (
            f"Esperadas 4 mudanças de faixa, encontradas {len(mudancas)}: {mudancas}"
        )

    # ── Integração com o simulador web ────────────────────────────────────────

    @pytest.mark.faixa_tributaria
    @pytest.mark.parametrize(
        "renda_anual,faixa_esperada,desc",
        [
            (22_847.76, 1, "teto_isencao"),
            (22_847.77, 2, "inicio_7_5"),
            (55_976.17, 5, "inicio_27_5"),
        ],
        ids=["teto_isencao", "inicio_7_5", "inicio_27_5"],
    )
    def test_simulador_web_faixa(self, simulador, renda_anual, faixa_esperada, desc):
        """
        Testa pontos-limite no simulador da Receita Federal.
        Valida que o imposto é zero para isenção e positivo para as demais faixas.
        """
        resultado = simulador.simular(renda_anual, ano=2022)
        logger.info(
            "[WEB %s] R$ %.2f → Imposto=%s | Alíquota=%s%% | OK=%s",
            desc, renda_anual,
            resultado.get("imposto_devido"),
            resultado.get("aliquota_efetiva"),
            resultado.get("sucesso"),
        )

        if not resultado.get("sucesso"):
            pytest.skip(f"Simulador indisponível ou sem dados parseáveis para {desc}")

        imp = resultado.get("imposto_devido")
        if imp is not None:
            if faixa_esperada == 1:
                assert imp < 1.00, (
                    f"[{desc}] Faixa isenta deveria ter imposto ~zero, obteve R$ {imp:.2f}"
                )
            else:
                assert imp > 0, (
                    f"[{desc}] Faixa {faixa_esperada} deveria ter imposto positivo"
                )
