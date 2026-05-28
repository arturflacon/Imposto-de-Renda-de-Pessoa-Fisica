"""
conftest.py — Fixtures compartilhadas pelo suite de testes IRPF.
"""

import os
import json
import logging
import pytest
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from src.pages.simulador_page import SimuladorIRPFPage
from src.config import SIMULADOR_URL, ANO_SIMULACAO

logger = logging.getLogger(__name__)

# ── Configuração de logging ───────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


def _criar_driver() -> webdriver.Chrome:
    """Instancia o Chrome em modo headless sem extensões."""
    opcoes = Options()
    opcoes.add_argument("--headless=new")
    opcoes.add_argument("--no-sandbox")
    opcoes.add_argument("--disable-dev-shm-usage")
    opcoes.add_argument("--disable-extensions")
    opcoes.add_argument("--disable-plugins")
    opcoes.add_argument("--window-size=1366,768")
    opcoes.add_argument("--disable-gpu")
    opcoes.add_argument("--lang=pt-BR")
    opcoes.add_experimental_option("excludeSwitches", ["enable-automation"])

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=opcoes)
    driver.set_page_load_timeout(30)
    return driver


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def driver_session():
    """
    Driver compartilhado na sessão — economiza tempo de inicialização.
    Usado pelos testes que NÃO necessitam de estado limpo entre si.
    """
    driver = _criar_driver()
    yield driver
    driver.quit()


@pytest.fixture(scope="function")
def driver():
    """Driver isolado por função — garante estado limpo a cada teste."""
    d = _criar_driver()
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
    """Page Object com driver de sessão (mais rápido, sem reinicialização)."""
    page = SimuladorIRPFPage(driver_session)
    page.abrir()
    return page


@pytest.fixture(scope="session")
def resultados_cache():
    """
    Cache compartilhado de resultados entre testes da sessão.
    Permite que a análise de IA acesse todos os dados coletados.
    """
    cache = {}
    yield cache
    # Persiste cache ao final da sessão
    os.makedirs("reports", exist_ok=True)
    with open("reports/cache_resultados.json", "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2, default=str)
    logger.info("Cache de resultados salvo em reports/cache_resultados.json")
