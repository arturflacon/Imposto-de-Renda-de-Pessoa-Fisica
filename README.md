# 🇧🇷 Análise de Valor Limite — Simulador IRPF 2022 (Receita Federal)

Automação com **Selenium WebDriver** + análise lógica automatizada para o simulador de IRPF da Receita Federal do Brasil, com foco no **ano-exercício 2022**.

---

## 📋 Visão Geral

Este projeto automatiza a interação com o [Simulador IRPF](https://www27.receita.fazenda.gov.br/simulador-irpf/), coletando resultados de imposto devido e alíquota efetiva para diferentes rendas tributáveis, e aplica um motor de análise lógica para:

- ✅ Verificar comportamento para **valores mínimos** (faixa de isenção)
- ✅ Detectar **mudanças de faixa tributária** nos pontos-limite
- ✅ Validar **consistência** dos cálculos contra a tabela oficial
- ✅ Identificar **anomalias** (imposto negativo, regressividade, alíquota acima do máximo)
- ✅ Gerar **relatórios HTML e JSON** com os achados

---

## 🗂️ Estrutura do Projeto

```
irpf-simulador-tests/
├── src/
│   ├── config.py                      # Configurações e tabela IRPF 2022
│   ├── pages/
│   │   └── simulador_page.py          # Page Object — Simulador RFB
│   ├── tests/
│   │   ├── conftest.py                # Fixtures pytest (driver, simulador)
│   │   ├── test_valor_minimo.py       # Testes de faixa isenta
│   │   ├── test_faixa_tributaria.py   # Testes de mudança de faixa
│   │   └── test_analise_automatizada.py # Análise IA + relatório
│   └── analysis/
│       ├── analisador_irpf.py         # Motor de análise lógica
│       └── gerador_relatorio.py       # Geração de relatórios HTML/JSON
├── reports/                           # Gerado em tempo de execução
│   ├── relatorio_testes.html          # Relatório pytest-html
│   ├── relatorio_analise.html         # Relatório de análise personalizado
│   └── relatorio_analise.json         # Dados estruturados
├── run_tests.py                       # Script de execução
├── pytest.ini                         # Configuração do pytest
└── requirements.txt                   # Dependências
```

---

## 🚀 Instalação e Execução

### Pré-requisitos

- Python 3.9+
- Google Chrome instalado e atualizado
- ChromeDriver compatível (gerenciado automaticamente — veja abaixo)

---

### Passo a passo (Windows)

```bat
REM 1. Instalar dependências
pip install -r requirements.txt

REM 2. Verificar o ambiente (resolve WinError 193 e outros problemas)
python diagnostico.py

REM 3. Executar testes de cálculo (sem Chrome — sempre funciona)
pytest -k "not web"

REM 4. Executar suite completa (requer Chrome)
pytest
```

### Passo a passo (Linux / macOS)

```bash
pip install -r requirements.txt
python diagnostico.py
pytest -k "not web"   # ou pytest para tudo
```

---

### Comandos úteis

```bash
pytest -k "not web"            # apenas cálculo (sem navegador)
pytest -m valor_minimo         # testes de isenção
pytest -m faixa_tributaria     # testes de limite de faixa
pytest -m anomalia             # testes de detecção de anomalias
python run_tests.py --analise  # relatório standalone (sem pytest)
```

---

### ❗ Solução: WinError 193 no Windows

O erro `OSError: [WinError 193] %1 não é um aplicativo Win32 válido` ocorre quando
o cache do `webdriver-manager` contém um ChromeDriver para Linux.

**Solução em 2 passos:**

```bat
REM Passo 1 — Apagar o cache do webdriver-manager
rmdir /s /q "%USERPROFILE%\.wdm"

REM Passo 2 — Reinstalar e verificar
pip install --upgrade selenium webdriver-manager
python diagnostico.py
```

**Por que acontece?**  
O Selenium 4.6+ inclui o *Selenium Manager* nativo, que detecta o SO
corretamente e baixa o ChromeDriver `.exe` para Windows automaticamente.
O `conftest.py` deste projeto tenta as três estratégias em sequência:

```
1. Selenium Manager (built-in) ← tenta primeiro
2. ChromeDriver no PATH do sistema
3. webdriver-manager (download automático)
```

Se o Chrome não estiver instalado, os testes web são automaticamente
marcados como `SKIP` — os 41 testes de cálculo continuam funcionando.

---

## 📊 Tabela Progressiva IRPF 2022

| Faixa | Renda Mensal (R$)              | Alíquota | Dedução (R$) |
|-------|-------------------------------|----------|--------------|
| 1     | Até 1.903,98                  | —        | —            |
| 2     | 1.903,99 a 2.826,65           | 7,5%     | 142,80       |
| 3     | 2.826,66 a 3.751,05           | 15%      | 354,80       |
| 4     | 3.751,06 a 4.664,68           | 22,5%    | 636,13       |
| 5     | Acima de 4.664,68             | 27,5%    | 869,36       |

Fonte: IN RFB nº 2.065/2022

---

## 🤖 Análise Automatizada

O módulo `AnalisadorIRPF` implementa:

### Detecção de Mudança de Faixa
Percorre os pontos de simulação ordenados por renda e detecta automaticamente as 4 transições de faixa:

```
R$ 22.847,77 → Faixa 1 ➜ Faixa 2  (início 7,5%)
R$ 33.919,81 → Faixa 2 ➜ Faixa 3  (início 15%)
R$ 45.012,61 → Faixa 3 ➜ Faixa 4  (início 22,5%)
R$ 55.976,17 → Faixa 4 ➜ Faixa 5  (início 27,5%)
```

### Verificação de Progressividade
Confirma que a alíquota efetiva é monotonicamente não decrescente em toda a série (característica fundamental da tabela progressiva).

### Detecção de Anomalias
| Tipo | Condição |
|------|----------|
| `DIVERGENCIA_IMPOSTO` | Diferença > R$ 0,02 vs. tabela oficial |
| `DIVERGENCIA_ALIQUOTA` | Diferença > 0,10% vs. calculado |
| `IMPOSTO_NEGATIVO` | Imposto < R$ 0 |
| `ALIQUOTA_ACIMA_MAXIMO` | Alíquota efetiva > 27,5% |
| `ISENTO_COM_IMPOSTO` | Renda isenta com imposto > R$ 0,05 |
| `FALHA_SIMULACAO` | Simulador sem resposta parseável |

---

## 🏗️ Arquitetura

```
Selenium WebDriver
      │
      ▼
SimuladorIRPFPage (Page Object)
      │  ── abrir()
      │  ── selecionar_ano(2022)
      │  ── preencher_rendimento(valor)
      │  ── clicar_calcular()
      │  ── obter_resultado_completo()
      │
      ▼
dict {imposto_devido, aliquota_efetiva, ...}
      │
      ▼
AnalisadorIRPF (Motor de Análise)
      │  ── adicionar_resultado()
      │  ── detectar_mudancas_faixa()
      │  ── verificar_progressividade()
      │  ── gerar_relatorio()
      │
      ▼
ResultadoAnalise ──► GeradorRelatorio
                          │
                          ├── relatorio_analise.html
                          └── relatorio_analise.json
```

---

## 📝 Notas

- Os testes web (`-k web`) dependem da disponibilidade do site da Receita Federal. Em caso de indisponibilidade, são automaticamente marcados como `SKIP`.
- Os testes de cálculo (`-k "not web"`) são totalmente independentes e sempre executáveis.
- O projeto **não utiliza** extensões de navegador, plugins ou ferramentas visuais externas — apenas **Selenium WebDriver puro**.

---

## 👤 Autor

Projeto desenvolvido para a disciplina de Teste de Software.
Tecnologias: Python · Selenium WebDriver · pytest · pytest-html
