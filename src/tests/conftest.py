"""
conftest.py — Fixtures compartilhadas pelo suite de testes IRPF.

Estratégia de inicialização do ChromeDriver (multiplataforma):
  1. Tenta usar o ChromeDriver já no PATH do sistema (instalação manual / CI)
  2. Tenta webdriver-manager (baixa automaticamente a versão compatível)
  3. Tenta selenium.webdriver.chrome.service sem argumento (Selenium 4.6+ Manager)
  Em qualquer falha, marca o teste como SKIP com mensagem clara.
"""

import os
import sys
import json
import shutil
import logging
import platform
import pytest
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from src.pages.simulador_page import SimuladorIRPFPage

logger = logging.getLogger(__name__)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

# ─────────────────────────────────────────────────────────────────────────────
# Detecção de plataforma
# ─────────────────────────────────────────────────────────────────────────────

IS_WINDOWS = platform.system() == "Windows"
IS_LINUX   = platform.system() == "Linux"
IS_MAC     = platform.system() == "Darwin"

CHROMEDRIVER_NAMES = (
    ["chromedriver.exe"] if IS_WINDOWS
    else ["chromedriver"]
)


def _opcoes_chrome() -> Options:
    """Opções do Chrome compartilhadas por todas as estratégias."""
    opcoes = Options()
    opcoes.add_argument("--headless=new")
    opcoes.add_argument("--no-sandbox")
    opcoes.add_argument("--disable-dev-shm-usage")
    opcoes.add_argument("--disable-extensions")
    opcoes.add_argument("--disable-plugins")
    opcoes.add_argument("--window-size=1366,768")
    opcoes.add_argument("--disable-gpu")
    opcoes.add_argument("--lang=pt-BR")
    # Evita detecção de automação pelo site
    opcoes.add_experimental_option("excludeSwitches", ["enable-automation"])
    opcoes.add_experimental_option("useAutomationExtension", False)
    return opcoes


# ─────────────────────────────────────────────────────────────────────────────
# Estratégias de inicialização do driver
# ─────────────────────────────────────────────────────────────────────────────

def _estrategia_selenium_manager(opcoes: Options) -> webdriver.Chrome:
    """
    Estratégia 1: Selenium Manager (built-in no Selenium >= 4.6).
    Não requer webdriver-manager externo. Funciona no Windows, Linux e Mac.
    Faz o download automático do chromedriver compatível com o Chrome instalado.
    """
    logger.info("[Driver] Tentando Selenium Manager (built-in)…")
    driver = webdriver.Chrome(options=opcoes)
    logger.info("[Driver] Selenium Manager OK.")
    return driver


def _estrategia_path_sistema(opcoes: Options) -> webdriver.Chrome:
    """
    Estratégia 2: ChromeDriver já instalado no PATH do sistema.
    Útil quando o aluno instalou manualmente ou está em CI.
    """
    for nome in CHROMEDRIVER_NAMES:
        caminho = shutil.which(nome)
        if caminho:
            logger.info("[Driver] ChromeDriver no PATH: %s", caminho)
            service = Service(executable_path=caminho)
            driver = webdriver.Chrome(service=service, options=opcoes)
            logger.info("[Driver] PATH OK.")
            return driver
    raise FileNotFoundError("chromedriver não encontrado no PATH.")


def _estrategia_webdriver_manager(opcoes: Options) -> webdriver.Chrome:
    """
    Estratégia 3: webdriver-manager (download automático).
    Garante que o binário correto para o SO é baixado.
    """
    logger.info("[Driver] Tentando webdriver-manager…")
    try:
        from webdriver_manager.chrome import ChromeDriverManager
        from webdriver_manager.core.os_manager import ChromeType
        caminho = ChromeDriverManager().install()
        # Valida que o binário é executável (evita o WinError 193)
        if IS_WINDOWS and not caminho.lower().endswith(".exe"):
            raise OSError(f"webdriver-manager retornou binário inválido para Windows: {caminho}")
        service = Service(executable_path=caminho)
        driver = webdriver.Chrome(service=service, options=opcoes)
        logger.info("[Driver] webdriver-manager OK: %s", caminho)
        return driver
    except Exception as exc:
        raise RuntimeError(f"webdriver-manager falhou: {exc}") from exc


def _criar_driver() -> webdriver.Chrome:
    """
    Tenta cada estratégia em ordem até conseguir instanciar o driver.
    Lança RuntimeError com diagnóstico se todas falharem.
    """
    opcoes = _opcoes_chrome()
    erros = []

    for nome, estrategia in [
        ("Selenium Manager", _estrategia_selenium_manager),
        ("PATH do sistema",  _estrategia_path_sistema),
        ("webdriver-manager", _estrategia_webdriver_manager),
    ]:
        try:
            driver = estrategia(opcoes)
            driver.set_page_load_timeout(30)
            return driver
        except Exception as exc:
            logger.warning("[Driver] %s falhou: %s", nome, exc)
            erros.append(f"  • {nome}: {exc}")

    msg = (
        "\n\n❌  Não foi possível inicializar o ChromeDriver.\n"
        "Tentativas realizadas:\n" + "\n".join(erros) + "\n\n"
        "💡  Soluções para Windows:\n"
        "  1. Instale o Google Chrome (https://www.google.com/chrome)\n"
        "  2. Verifique se o Chrome está atualizado (Menu ⋮ → Ajuda → Sobre o Google Chrome)\n"
        "  3. Execute:  pip install --upgrade selenium webdriver-manager\n"
        "  4. Ou baixe o ChromeDriver manualmente em:\n"
        "     https://googlechromelabs.github.io/chrome-for-testing/\n"
        "     e coloque chromedriver.exe em alguma pasta do PATH.\n"
    )
    raise RuntimeError(msg)


# ─────────────────────────────────────────────────────────────────────────────
# Fixture auxiliar: skip automático se o driver não inicializar
# ─────────────────────────────────────────────────────────────────────────────

def _driver_ou_skip():
    """Retorna driver ou chama pytest.skip() com diagnóstico."""
    try:
        return _criar_driver()
    except Exception as exc:
        pytest.skip(str(exc))


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def driver_session():
    """Driver compartilhado na sessão (sem reinicialização entre testes)."""
    d = _driver_ou_skip()
    yield d
    d.quit()


@pytest.fixture(scope="function")
def driver():
    """Driver isolado por função — estado limpo a cada teste."""
    d = _driver_ou_skip()
    yield d
    d.quit()


@pytest.fixture(scope="function")
def simulador(driver):
    """Abre o simulador e retorna a Page Object já inicializada."""
    page = SimuladorIRPFPage(driver)
    page.abrir()
    return page


@pytest.fixture(scope="session")
def simulador_session(driver_session):
    """Page Object com driver de sessão."""
    page = SimuladorIRPFPage(driver_session)
    page.abrir()
    return page


@pytest.fixture(scope="session")
def resultados_cache():
    """Cache compartilhado de resultados entre testes da sessão."""
    cache = {}
    yield cache
    os.makedirs("reports", exist_ok=True)
    with open("reports/cache_resultados.json", "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2, default=str)
    logger.info("Cache salvo em reports/cache_resultados.json")
