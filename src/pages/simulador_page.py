"""
Page Object Model para o Simulador IRPF da Receita Federal.
Encapsula toda a interação com a interface web.
"""

import time
import logging
from typing import Optional
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    ElementNotInteractableException,
)
from src.config import SIMULADOR_URL, TIMEOUT_PADRAO, TIMEOUT_LONGO

logger = logging.getLogger(__name__)


class SimuladorIRPFPage:
    """
    Page Object que abstrai a interação com o Simulador IRPF 2022
    da Receita Federal do Brasil.
    """

    # ── Seletores ────────────────────────────────────────────────────────────
    # Seletor do campo de ano
    SEL_SELECT_ANO = (By.CSS_SELECTOR, "select[name='ano'], select#ano, select.ano")
    SEL_SELECT_ANO_XPATH = (By.XPATH, "//select[contains(@name,'ano') or contains(@id,'ano')]")

    # Campo de rendimento tributável
    SEL_CAMPO_RENDIMENTO = (
        By.XPATH,
        "//input[contains(@name,'rendimento') or contains(@id,'rendimento') "
        "or contains(@placeholder,'rendimento') or contains(@name,'renda') "
        "or contains(@id,'renda')]",
    )

    # Botões de ação
    SEL_BTN_CALCULAR = (
        By.XPATH,
        "//button[contains(translate(text(),'CALCULAR','calcular'),'calcular')] "
        "| //input[@type='submit' and contains(translate(@value,'CALCULAR','calcular'),'calcular')] "
        "| //a[contains(translate(text(),'CALCULAR','calcular'),'calcular')]",
    )
    SEL_BTN_LIMPAR = (
        By.XPATH,
        "//button[contains(translate(text(),'LIMPAR','limpar'),'limpar')] "
        "| //input[@type='reset'] "
        "| //a[contains(translate(text(),'LIMPAR','limpar'),'limpar')]",
    )

    # Resultados
    SEL_RESULTADO_IMPOSTO = (
        By.XPATH,
        "//*[contains(@id,'imposto') or contains(@name,'imposto') "
        "or contains(@class,'imposto') or contains(@id,'resultado')]",
    )
    SEL_RESULTADO_ALIQUOTA = (
        By.XPATH,
        "//*[contains(@id,'aliquota') or contains(@name,'aliquota') "
        "or contains(@class,'aliquota') or contains(text(),'%')]",
    )

    def __init__(self, driver: webdriver.Chrome):
        self.driver = driver
        self.wait = WebDriverWait(driver, TIMEOUT_PADRAO)
        self.wait_longo = WebDriverWait(driver, TIMEOUT_LONGO)

    # ── Navegação ────────────────────────────────────────────────────────────
    def abrir(self) -> None:
        """Abre o simulador e aguarda o carregamento inicial."""
        logger.info("Abrindo simulador: %s", SIMULADOR_URL)
        self.driver.get(SIMULADOR_URL)
        self._aguardar_pagina_carregar()

    def _aguardar_pagina_carregar(self) -> None:
        """Aguarda o DOM ficar pronto."""
        self.wait_longo.until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
        time.sleep(1.5)  # margem extra para JS dinâmico

    # ── Seleção de ano ───────────────────────────────────────────────────────
    def selecionar_ano(self, ano: int = 2022) -> bool:
        """
        Seleciona o ano-exercício no simulador.
        Retorna True se conseguiu selecionar, False caso contrário.
        """
        logger.info("Selecionando ano: %s", ano)

        # Tenta encontrar e interagir com um <select> de ano
        for seletor in [self.SEL_SELECT_ANO, self.SEL_SELECT_ANO_XPATH]:
            try:
                elemento = self.wait.until(EC.presence_of_element_located(seletor))
                select = Select(elemento)
                # Tenta por valor, texto visível e texto parcial
                for metodo in [
                    lambda s: s.select_by_value(str(ano)),
                    lambda s: s.select_by_visible_text(str(ano)),
                    lambda s: [
                        s.select_by_index(i)
                        for i, o in enumerate(s.options)
                        if str(ano) in o.text
                    ],
                ]:
                    try:
                        metodo(select)
                        logger.info("Ano %s selecionado com sucesso.", ano)
                        time.sleep(0.8)
                        return True
                    except Exception:
                        continue
            except (TimeoutException, NoSuchElementException):
                continue

        # Tenta encontrar links/botões com o ano
        try:
            link_ano = self.driver.find_element(
                By.XPATH, f"//a[contains(text(),'{ano}')] | //button[contains(text(),'{ano}')]"
            )
            link_ano.click()
            time.sleep(1)
            logger.info("Ano %s selecionado via link/botão.", ano)
            return True
        except NoSuchElementException:
            pass

        logger.warning("Não foi possível selecionar o ano %s — verificar estrutura da página.", ano)
        return False

    # ── Interação com campos ─────────────────────────────────────────────────
    def preencher_rendimento(self, valor: float) -> bool:
        """
        Preenche o campo de rendimento tributável.
        Retorna True em caso de sucesso.
        """
        valor_formatado = f"{valor:.2f}".replace(".", ",")
        logger.info("Preenchendo rendimento: R$ %s", valor_formatado)

        # Lista de estratégias de localização do campo
        estrategias = [
            self.SEL_CAMPO_RENDIMENTO,
            (By.XPATH, "//input[@type='text'][1]"),
            (By.CSS_SELECTOR, "input[type='text']"),
            (By.XPATH, "//input[not(@type='hidden') and not(@type='submit') and not(@type='button')]"),
        ]

        for seletor in estrategias:
            try:
                campos = self.driver.find_elements(*seletor)
                for campo in campos:
                    if campo.is_displayed() and campo.is_enabled():
                        campo.clear()
                        campo.send_keys(Keys.CONTROL + "a")
                        campo.send_keys(Keys.DELETE)
                        campo.send_keys(valor_formatado)
                        time.sleep(0.3)
                        # Verifica se o valor foi inserido
                        if campo.get_attribute("value"):
                            logger.debug("Campo preenchido: %s", campo.get_attribute("value"))
                            return True
            except Exception as e:
                logger.debug("Estratégia falhou: %s", e)
                continue

        logger.error("Não foi possível preencher o campo de rendimento.")
        return False

    def clicar_calcular(self) -> bool:
        """Clica no botão de calcular/simular."""
        logger.info("Clicando em Calcular.")

        try:
            btn = self.wait.until(EC.element_to_be_clickable(self.SEL_BTN_CALCULAR))
            btn.click()
            time.sleep(2)
            return True
        except TimeoutException:
            pass

        # Fallback: Enter no formulário
        try:
            form = self.driver.find_element(By.TAG_NAME, "form")
            form.submit()
            time.sleep(2)
            return True
        except Exception:
            pass

        # Fallback: JS submit
        try:
            self.driver.execute_script(
                "document.querySelector('form') && document.querySelector('form').submit();"
            )
            time.sleep(2)
            return True
        except Exception:
            logger.error("Não foi possível submeter o formulário.")
            return False

    def clicar_limpar(self) -> None:
        """Limpa o formulário para um novo teste."""
        try:
            btn = self.wait.until(EC.element_to_be_clickable(self.SEL_BTN_LIMPAR))
            btn.click()
            time.sleep(0.8)
        except Exception:
            self.driver.refresh()
            self._aguardar_pagina_carregar()

    # ── Extração de resultados ────────────────────────────────────────────────
    def obter_resultado_completo(self) -> dict:
        """
        Extrai todos os dados de resultado visíveis na página.
        Retorna um dicionário com imposto_devido, aliquota_efetiva,
        base_calculo e texto_completo.
        """
        time.sleep(1.5)  # aguarda atualização do DOM
        resultado = {
            "imposto_devido": None,
            "aliquota_efetiva": None,
            "base_calculo": None,
            "faixa_detectada": None,
            "texto_completo": "",
            "sucesso": False,
        }

        try:
            # Captura o corpo inteiro da página para parsing
            body_text = self.driver.find_element(By.TAG_NAME, "body").text
            resultado["texto_completo"] = body_text

            # Extrai valores monetários e percentuais do texto
            resultado["imposto_devido"] = self._extrair_valor_monetario(body_text, "imposto")
            resultado["aliquota_efetiva"] = self._extrair_percentual(body_text, "aliquota")
            resultado["base_calculo"] = self._extrair_valor_monetario(body_text, "base")
            resultado["sucesso"] = resultado["imposto_devido"] is not None

        except Exception as e:
            logger.error("Erro ao extrair resultados: %s", e)

        return resultado

    # ── Helpers de parsing ────────────────────────────────────────────────────
    @staticmethod
    def _extrair_valor_monetario(texto: str, contexto: str) -> Optional[float]:
        """
        Tenta extrair valor monetário próximo a palavras-chave de contexto.
        Aceita formatos: 1.234,56 / 1234.56 / 1234,56
        """
        import re

        linhas = texto.lower().split("\n")
        for i, linha in enumerate(linhas):
            if contexto.lower() in linha:
                # Procura valor na mesma linha e nas duas seguintes
                bloco = " ".join(linhas[i : i + 3])
                # Padrão brasileiro: 1.234.567,89
                matches = re.findall(r"\d{1,3}(?:\.\d{3})*,\d{2}", bloco)
                if matches:
                    try:
                        return float(matches[0].replace(".", "").replace(",", "."))
                    except ValueError:
                        pass
                # Padrão americano: 1234567.89
                matches = re.findall(r"\d+\.\d{2}", bloco)
                if matches:
                    try:
                        return float(matches[0])
                    except ValueError:
                        pass
        return None

    @staticmethod
    def _extrair_percentual(texto: str, contexto: str) -> Optional[float]:
        """Extrai valor percentual próximo ao contexto informado."""
        import re

        linhas = texto.lower().split("\n")
        for i, linha in enumerate(linhas):
            if contexto.lower() in linha:
                bloco = " ".join(linhas[i : i + 3])
                matches = re.findall(r"(\d{1,2}(?:[,\.]\d{1,4})?)\s*%", bloco)
                if matches:
                    try:
                        return float(matches[0].replace(",", "."))
                    except ValueError:
                        pass
        return None

    # ── Screenshot ───────────────────────────────────────────────────────────
    def capturar_screenshot(self, nome_arquivo: str) -> str:
        """Salva screenshot e retorna o caminho."""
        import os
        caminho = os.path.join("reports", f"{nome_arquivo}.png")
        os.makedirs("reports", exist_ok=True)
        self.driver.save_screenshot(caminho)
        logger.info("Screenshot salvo: %s", caminho)
        return caminho

    # ── Simulação completa ────────────────────────────────────────────────────
    def simular(self, valor_anual: float, ano: int = 2022) -> dict:
        """
        Realiza o fluxo completo: seleciona ano → preenche rendimento → calcula → retorna resultado.
        """
        logger.info("=" * 60)
        logger.info("Simulando: R$ %.2f (ano %s)", valor_anual, ano)
        logger.info("=" * 60)

        resultado = {
            "valor_entrada": valor_anual,
            "ano": ano,
            "imposto_devido": None,
            "aliquota_efetiva": None,
            "base_calculo": None,
            "texto_completo": "",
            "sucesso": False,
            "erro": None,
        }

        try:
            self.selecionar_ano(ano)
            if not self.preencher_rendimento(valor_anual):
                resultado["erro"] = "Falha ao preencher rendimento"
                return resultado
            if not self.clicar_calcular():
                resultado["erro"] = "Falha ao calcular"
                return resultado

            dados = self.obter_resultado_completo()
            resultado.update(dados)

        except Exception as e:
            resultado["erro"] = str(e)
            logger.exception("Erro inesperado na simulação de R$ %.2f", valor_anual)

        return resultado
