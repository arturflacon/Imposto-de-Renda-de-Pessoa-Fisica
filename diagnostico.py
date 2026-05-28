#!/usr/bin/env python3
"""
diagnostico.py — Verifica o ambiente antes de executar os testes.

Execute com:
    python diagnostico.py

Verifica:
  - Versão do Python
  - Google Chrome instalado e sua versão
  - ChromeDriver disponível e compatível
  - Selenium e webdriver-manager instalados
  - Conectividade com o simulador da Receita Federal
"""

import sys
import os
import shutil
import platform
import subprocess
import importlib

SEP = "=" * 65
OK  = "  ✅"
ERR = "  ❌"
WRN = "  ⚠️ "


def titulo(texto):
    print(f"\n{SEP}")
    print(f"  {texto}")
    print(SEP)


# ─────────────────────────────────────────────────────────────────────────────
# 1. Python
# ─────────────────────────────────────────────────────────────────────────────
titulo("1. Python")
print(f"  Versão  : {sys.version}")
print(f"  Plataforma: {platform.system()} {platform.machine()}")

if sys.version_info < (3, 9):
    print(f"{ERR} Python 3.9+ necessário.")
    sys.exit(1)
else:
    print(f"{OK} Python {sys.version_info.major}.{sys.version_info.minor} OK")


# ─────────────────────────────────────────────────────────────────────────────
# 2. Dependências Python
# ─────────────────────────────────────────────────────────────────────────────
titulo("2. Dependências Python")

DEPS = ["selenium", "webdriver_manager", "pytest"]
todos_ok = True
for dep in DEPS:
    try:
        mod = importlib.import_module(dep)
        versao = getattr(mod, "__version__", "?")
        print(f"{OK} {dep} == {versao}")
    except ImportError:
        print(f"{ERR} {dep} NÃO instalado  →  pip install {dep.replace('_', '-')}")
        todos_ok = False

if not todos_ok:
    print(f"\n{ERR} Execute:  pip install -r requirements.txt")
    sys.exit(1)


# ─────────────────────────────────────────────────────────────────────────────
# 3. Google Chrome
# ─────────────────────────────────────────────────────────────────────────────
titulo("3. Google Chrome")

IS_WIN = platform.system() == "Windows"

def versao_chrome_windows():
    """Lê a versão do Chrome a partir do registro do Windows."""
    try:
        import winreg
        for chave in [
            r"SOFTWARE\Google\Chrome\BLBeacon",
            r"SOFTWARE\WOW6432Node\Google\Chrome\BLBeacon",
        ]:
            try:
                reg = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, chave)
                versao, _ = winreg.QueryValueEx(reg, "version")
                return versao
            except Exception:
                continue
    except ImportError:
        pass
    # Fallback: localização padrão
    caminhos = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ]
    for c in caminhos:
        if os.path.exists(c):
            try:
                out = subprocess.check_output(
                    f'"{c}" --version', shell=True, stderr=subprocess.DEVNULL
                ).decode().strip()
                return out.replace("Google Chrome ", "")
            except Exception:
                return f"encontrado em {c}"
    return None

def versao_chrome_unix():
    for cmd in ["google-chrome", "google-chrome-stable", "chromium-browser", "chromium"]:
        path = shutil.which(cmd)
        if path:
            try:
                out = subprocess.check_output(
                    [path, "--version"], stderr=subprocess.DEVNULL
                ).decode().strip()
                return out
            except Exception:
                return f"encontrado em {path}"
    return None

versao = versao_chrome_windows() if IS_WIN else versao_chrome_unix()

if versao:
    print(f"{OK} Chrome detectado: {versao}")
    CHROME_VERSAO = versao
else:
    print(f"{ERR} Google Chrome NÃO encontrado!")
    print("     Instale em: https://www.google.com/chrome")
    CHROME_VERSAO = None


# ─────────────────────────────────────────────────────────────────────────────
# 4. ChromeDriver
# ─────────────────────────────────────────────────────────────────────────────
titulo("4. ChromeDriver")

driver_nome = "chromedriver.exe" if IS_WIN else "chromedriver"
driver_path = shutil.which(driver_nome)

if driver_path:
    print(f"{OK} ChromeDriver no PATH: {driver_path}")
    try:
        out = subprocess.check_output(
            [driver_path, "--version"], stderr=subprocess.DEVNULL
        ).decode().strip()
        print(f"     Versão: {out}")
    except Exception:
        pass
else:
    print(f"{WRN} ChromeDriver não encontrado no PATH.")
    print("     O Selenium Manager tentará baixar automaticamente.")
    print("     Se falhar, baixe em:")
    print("     https://googlechromelabs.github.io/chrome-for-testing/")


# ─────────────────────────────────────────────────────────────────────────────
# 5. Teste real do Selenium
# ─────────────────────────────────────────────────────────────────────────────
titulo("5. Teste de inicialização do Selenium")

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options

    opcoes = Options()
    opcoes.add_argument("--headless=new")
    opcoes.add_argument("--no-sandbox")
    opcoes.add_argument("--disable-dev-shm-usage")
    opcoes.add_argument("--disable-gpu")
    opcoes.add_argument("--window-size=1024,768")

    print("  Iniciando Chrome headless…")
    driver = webdriver.Chrome(options=opcoes)
    driver.get("about:blank")
    print(f"{OK} Chrome headless OK  (ua: {driver.execute_script('return navigator.userAgent')[:60]}…)")
    driver.quit()
    SELENIUM_OK = True

except Exception as e:
    print(f"{ERR} Falha: {e}")
    SELENIUM_OK = False

    if IS_WIN and "193" in str(e):
        print()
        print("  💡 WinError 193 — O ChromeDriver no cache é para Linux.")
        print("     Solução rápida:")
        print("     1. Apague a pasta do cache:")
        print("        %USERPROFILE%\\.wdm\\   (ou C:\\Users\\<Aluno>\\.wdm\\)")
        print("     2. Execute novamente: python diagnostico.py")
        print("     O Selenium Manager irá baixar a versão correta.")
        print()
        print("     Se persistir, baixe manualmente:")
        print("     https://googlechromelabs.github.io/chrome-for-testing/")
        print("     e coloque chromedriver.exe em C:\\Windows\\System32\\")


# ─────────────────────────────────────────────────────────────────────────────
# 6. Conectividade com o simulador
# ─────────────────────────────────────────────────────────────────────────────
titulo("6. Conectividade — Simulador Receita Federal")

try:
    import urllib.request
    url = "https://www27.receita.fazenda.gov.br/simulador-irpf/"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    resp = urllib.request.urlopen(req, timeout=10)
    print(f"{OK} Site acessível  (HTTP {resp.status})")
    SITE_OK = True
except Exception as e:
    print(f"{WRN} Site indisponível: {e}")
    print("     Os testes web serão marcados como SKIP automaticamente.")
    SITE_OK = False


# ─────────────────────────────────────────────────────────────────────────────
# Resumo
# ─────────────────────────────────────────────────────────────────────────────
titulo("RESUMO")

status = {
    "Python OK"        : True,
    "Dependências OK"  : todos_ok,
    "Chrome detectado" : CHROME_VERSAO is not None,
    "Selenium OK"      : SELENIUM_OK,
    "Site acessível"   : SITE_OK,
}

for item, ok in status.items():
    icone = OK if ok else (ERR if item != "Site acessível" else WRN)
    print(f"{icone} {item}")

print()
if SELENIUM_OK:
    print("✅  Ambiente pronto! Execute os testes:")
    print("    pytest -k 'not web'    # apenas cálculo (sem Chrome)")
    print("    pytest                 # suite completa")
else:
    print("❌  Corrija os erros acima antes de executar os testes.")

print()
