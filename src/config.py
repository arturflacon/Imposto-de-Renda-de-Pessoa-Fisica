"""
Configurações centrais do projeto de automação IRPF 2022.
"""

# URL do simulador da Receita Federal
SIMULADOR_URL = "https://www27.receita.fazenda.gov.br/simulador-irpf/"

# Ano-base dos testes
ANO_SIMULACAO = 2022

# Timeout padrão para esperas explícitas (segundos)
TIMEOUT_PADRAO = 15
TIMEOUT_LONGO = 30

# ─────────────────────────────────────────────────────────────────────────────
# Tabela IRPF 2022 (ano-calendário 2021, exercício 2022)
# Fonte: Instrução Normativa RFB nº 2.065/2022
# ─────────────────────────────────────────────────────────────────────────────
FAIXAS_IRPF_2022 = [
    {"faixa": 1, "descricao": "Isento",     "limite_inferior": 0.00,      "limite_superior": 1903.98,  "aliquota": 0.00,  "deducao": 0.00},
    {"faixa": 2, "descricao": "7,5%",       "limite_inferior": 1903.99,   "limite_superior": 2826.65,  "aliquota": 7.50,  "deducao": 142.80},
    {"faixa": 3, "descricao": "15%",        "limite_inferior": 2826.66,   "limite_superior": 3751.05,  "aliquota": 15.00, "deducao": 354.80},
    {"faixa": 4, "descricao": "22,5%",      "limite_inferior": 3751.06,   "limite_superior": 4664.68,  "aliquota": 22.50, "deducao": 636.13},
    {"faixa": 5, "descricao": "27,5%",      "limite_inferior": 4664.69,   "limite_superior": float('inf'), "aliquota": 27.50, "deducao": 869.36},
]

# Pontos de limite de faixa para testes (valor anual = mensal × 12)
LIMITES_FAIXA_MENSAIS = [
    1_903.98,   # Limite superior isento
    1_903.99,   # Início 7,5%
    2_826.65,   # Limite superior 7,5%
    2_826.66,   # Início 15%
    3_751.05,   # Limite superior 15%
    3_751.06,   # Início 22,5%
    4_664.68,   # Limite superior 22,5%
    4_664.69,   # Início 27,5%
]

# Valores anuais de teste (rendimento tributável anual)
VALORES_TESTE_ANUAIS = [
    0.00,
    100.00,
    1_000.00,
    22_847.76,   # 1.903,98 × 12 — teto da isenção anual
    22_847.77,   # Primeiro centavo tributável
    33_919.80,   # 2.826,65 × 12 — teto da faixa 7,5%
    33_919.81,   # Início faixa 15%
    45_012.60,   # 3.751,05 × 12 — teto da faixa 15%
    45_012.61,   # Início faixa 22,5%
    55_976.16,   # 4.664,68 × 12 — teto da faixa 22,5%
    55_976.17,   # Início faixa 27,5%
    100_000.00,
    200_000.00,
    500_000.00,
]

# Tolerância para comparação de alíquotas efetivas (%)
TOLERANCIA_ALIQUOTA = 0.10

# Tolerância para comparação de imposto devido (R$)
TOLERANCIA_IMPOSTO = 0.02
