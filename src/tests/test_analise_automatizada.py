"""
Testes de Análise Automatizada — Detecção de Padrões e Anomalias IRPF 2022

Implementa análise orientada a lógica automatizada para:
  - Validar consistência dos cálculos
  - Detectar anomalias nos resultados
  - Gerar relatório completo de análise
"""

import pytest
import logging
import json
import os
from src.analysis.analisador_irpf import AnalisadorIRPF, CalculadoraIRPF2022
from src.analysis.gerador_relatorio import GeradorRelatorio
from src.config import VALORES_TESTE_ANUAIS, FAIXAS_IRPF_2022

logger = logging.getLogger(__name__)


class TestAnaliseAutomatizada:
    """Suite de análise automatizada de padrões e consistência."""

    # ── Valores de referência esperados por faixa ─────────────────────────────

    CASOS_IMPOSTO_ESPERADO = [
        # (renda_anual, imposto_esperado, tolerancia, descricao)
        # Fórmula: (renda_mensal × aliq%) − deducao_mensal × 12
        (22_847.76, 0.00,      0.01, "teto_isencao"),
        (22_847.77, 0.00,      0.01, "inicio_tributacao"),   # primeiro centavo: imposto ainda arredonda p/ 0
        (24_000.00, 86.40,     2.00, "faixa_2_basico"),      # (2000×7,5%−142,80)×12 = 86,40
        (33_919.80, 830.38,    2.00, "teto_faixa_2"),
        (33_919.81, 830.37,    2.00, "inicio_faixa_3"),
        (45_012.60, 2_494.29,  4.00, "teto_faixa_3"),
        (55_976.16, 4_961.08,  5.00, "teto_faixa_4"),
        (55_976.17, 4_961.13,  5.00, "inicio_faixa_5"),
        (100_000.0, 17_067.68, 6.00, "faixa_5_100k"),
    ]

    @pytest.mark.anomalia
    @pytest.mark.parametrize(
        "renda,imposto_esp,tolerancia,desc",
        CASOS_IMPOSTO_ESPERADO,
        ids=[c[3] for c in CASOS_IMPOSTO_ESPERADO],
    )
    def test_imposto_calculado_correto(self, renda, imposto_esp, tolerancia, desc):
        """Verifica que o cálculo interno do imposto está correto por faixa."""
        calc = CalculadoraIRPF2022()
        imposto_calc, _, _ = calc.calcular_imposto_anual(renda)
        diff = abs(imposto_calc - imposto_esp)
        assert diff <= tolerancia, (
            f"[{desc}] R$ {renda:.2f} → Imposto esperado R$ {imposto_esp:.2f}, "
            f"calculado R$ {imposto_calc:.2f} (diff R$ {diff:.2f})"
        )
        logger.info("[CÁLCULO %s] R$ %.2f → R$ %.2f (esperado R$ %.2f)", desc, renda, imposto_calc, imposto_esp)

    @pytest.mark.anomalia
    def test_analisador_detecta_imposto_negativo(self):
        """Analisador deve sinalizar imposto negativo como anomalia."""
        analisador = AnalisadorIRPF()
        ponto = analisador.adicionar_resultado({
            "valor_entrada": 50_000,
            "imposto_devido": -100.00,
            "aliquota_efetiva": -0.2,
            "base_calculo": 50_000,
            "sucesso": True,
        })
        assert any("NEGATIVO" in a or "DIVERGENCIA" in a for a in ponto.anomalias), (
            "Imposto negativo deveria gerar anomalia"
        )

    @pytest.mark.anomalia
    def test_analisador_detecta_aliquota_acima_maximo(self):
        """Alíquota efetiva > 27,5% deve ser detectada como anomalia."""
        analisador = AnalisadorIRPF()
        ponto = analisador.adicionar_resultado({
            "valor_entrada": 100_000,
            "imposto_devido": 40_000,
            "aliquota_efetiva": 40.0,
            "base_calculo": 100_000,
            "sucesso": True,
        })
        assert any("MAXIMO" in a or "DIVERGENCIA" in a for a in ponto.anomalias), (
            "Alíquota > 27,5% deveria gerar anomalia"
        )

    @pytest.mark.anomalia
    def test_analisador_detecta_isento_com_imposto(self):
        """Faixa isenta com imposto positivo deve ser anomalia."""
        analisador = AnalisadorIRPF()
        ponto = analisador.adicionar_resultado({
            "valor_entrada": 15_000,       # abaixo do teto de isenção
            "imposto_devido": 500.00,      # incoerente!
            "aliquota_efetiva": 3.33,
            "base_calculo": 15_000,
            "sucesso": True,
        })
        assert any("ISENTO" in a or "DIVERGENCIA" in a for a in ponto.anomalias), (
            "Isento com imposto deveria gerar anomalia"
        )

    @pytest.mark.anomalia
    def test_analisador_resultado_sem_anomalia_para_dados_corretos(self):
        """Dados fisicamente corretos não devem gerar anomalias."""
        calc = CalculadoraIRPF2022()
        analisador = AnalisadorIRPF()
        rendas = [10_000, 25_000, 36_000, 46_000, 70_000, 150_000]

        for r in rendas:
            imp, aliq, _ = calc.calcular_imposto_anual(r)
            ponto = analisador.adicionar_resultado({
                "valor_entrada": r,
                "imposto_devido": imp,
                "aliquota_efetiva": aliq,
                "base_calculo": r,
                "sucesso": True,
            })
            assert not ponto.anomalias, (
                f"Dados corretos para R$ {r:.2f} não deveriam ter anomalias: {ponto.anomalias}"
            )

    @pytest.mark.anomalia
    def test_relatorio_gerado_com_consistencia_alta(self):
        """
        Ao simular todos os valores de teste com cálculos corretos,
        a consistência geral do relatório deve ser 100%.
        """
        calc = CalculadoraIRPF2022()
        analisador = AnalisadorIRPF()

        for r in VALORES_TESTE_ANUAIS:
            if r == 0:
                continue
            imp, aliq, _ = calc.calcular_imposto_anual(r)
            analisador.adicionar_resultado({
                "valor_entrada": r,
                "imposto_devido": imp,
                "aliquota_efetiva": aliq,
                "base_calculo": r,
                "sucesso": True,
            })

        relatorio = analisador.gerar_relatorio()
        assert relatorio.consistencia_geral == 100.0, (
            f"Esperada consistência 100%, obtida {relatorio.consistencia_geral}%"
        )
        assert relatorio.progressividade_ok, "Progressividade deveria estar OK"

    @pytest.mark.anomalia
    def test_relatorio_identifica_4_mudancas_faixa(self):
        """O relatório deve detectar exatamente 4 mudanças de faixa."""
        calc = CalculadoraIRPF2022()
        analisador = AnalisadorIRPF()
        for r in VALORES_TESTE_ANUAIS:
            if r == 0:
                continue
            imp, aliq, _ = calc.calcular_imposto_anual(r)
            analisador.adicionar_resultado({
                "valor_entrada": r,
                "imposto_devido": imp,
                "aliquota_efetiva": aliq,
                "sucesso": True,
            })
        relatorio = analisador.gerar_relatorio()
        assert len(relatorio.mudancas_faixa_detectadas) == 4, (
            f"Esperadas 4 mudanças de faixa, encontradas {len(relatorio.mudancas_faixa_detectadas)}"
        )

    @pytest.mark.anomalia
    def test_geracao_relatorio_html_e_json(self, tmp_path):
        """Verifica que os arquivos de relatório são gerados corretamente."""
        calc = CalculadoraIRPF2022()
        analisador = AnalisadorIRPF()
        for r in [0, 25_000, 40_000, 60_000, 100_000]:
            imp, aliq, _ = calc.calcular_imposto_anual(r if r > 0 else 1)
            analisador.adicionar_resultado({
                "valor_entrada": r,
                "imposto_devido": imp,
                "aliquota_efetiva": aliq,
                "sucesso": True,
            })

        relatorio = analisador.gerar_relatorio()
        gerador = GeradorRelatorio(relatorio)

        html_path = str(tmp_path / "relatorio_analise.html")
        json_path = str(tmp_path / "relatorio_analise.json")

        gerador.salvar_html(html_path)
        gerador.salvar_json(json_path)

        assert os.path.exists(html_path), "Relatório HTML não foi criado"
        assert os.path.exists(json_path), "Relatório JSON não foi criado"

        with open(json_path, encoding="utf-8") as f:
            dados = json.load(f)

        assert "total_pontos" in dados
        assert dados["total_pontos"] > 0
        assert "anomalias" in dados
        assert "mudancas_faixa" in dados

        logger.info("Relatório HTML: %s bytes", os.path.getsize(html_path))
        logger.info("Relatório JSON: %s bytes", os.path.getsize(json_path))


class TestAnaliseComSimuladorWeb:
    """
    Suite de testes que combina coleta via Selenium e análise automatizada.
    Coleta resultados reais do simulador e os analisa com o AnalisadorIRPF.
    """

    VALORES_WEB = [
        22_847.76,
        22_847.77,
        33_919.80,
        55_976.17,
        100_000.00,
    ]

    @pytest.mark.anomalia
    def test_coleta_e_analise_web_completa(self, simulador):
        """
        Fluxo end-to-end: coleta dados do simulador web e executa análise.
        Gera relatório HTML e JSON ao final.
        """
        analisador = AnalisadorIRPF()
        resultados_brutos = []

        for valor in self.VALORES_WEB:
            resultado = simulador.simular(valor, ano=2022)
            resultados_brutos.append(resultado)

            ponto = analisador.adicionar_resultado(resultado)
            logger.info(
                "Ponto [R$ %.2f]: sucesso=%s | imposto=%s | aliquota=%s%% | anomalias=%s",
                valor,
                resultado.get("sucesso"),
                resultado.get("imposto_devido"),
                resultado.get("aliquota_efetiva"),
                ponto.anomalias or "nenhuma",
            )

        relatorio = analisador.gerar_relatorio()
        os.makedirs("reports", exist_ok=True)

        gerador = GeradorRelatorio(relatorio)
        html = gerador.salvar_html("reports/relatorio_analise.html")
        json_f = gerador.salvar_json("reports/relatorio_analise.json")

        logger.info("Relatório HTML salvo: %s", html)
        logger.info("Relatório JSON salvo: %s", json_f)

        # Assertions de sanidade (independente de o site estar acessível)
        assert relatorio.total_pontos == len(self.VALORES_WEB), (
            f"Esperados {len(self.VALORES_WEB)} pontos, obtidos {relatorio.total_pontos}"
        )

        # Se pelo menos 1 ponto foi coletado com sucesso, verifica progressividade
        if relatorio.pontos_validos > 1:
            assert relatorio.progressividade_ok, (
                "Progressividade violada nos dados coletados do simulador"
            )

        # Salva raw para debug
        with open("reports/resultados_brutos_web.json", "w", encoding="utf-8") as f:
            json.dump(resultados_brutos, f, ensure_ascii=False, indent=2, default=str)

        logger.info(
            "Análise concluída — Consistência: %.1f%% | Anomalias: %d | Mudanças de faixa: %d",
            relatorio.consistencia_geral,
            len(relatorio.anomalias),
            len(relatorio.mudancas_faixa_detectadas),
        )
