"""
Gerador de relatórios HTML e JSON para os resultados da análise IRPF.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from typing import List
from src.analysis.analisador_irpf import ResultadoAnalise


TEMPLATE_HTML = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Relatório Análise IRPF 2022</title>
<style>
  :root {{
    --verde: #27ae60; --vermelho: #e74c3c; --azul: #2980b9;
    --cinza: #ecf0f1; --escuro: #2c3e50;
  }}
  body {{ font-family: Arial, sans-serif; margin: 0; background: #f5f5f5; color: #333; }}
  header {{ background: var(--escuro); color: white; padding: 20px 40px; }}
  header h1 {{ margin: 0; font-size: 1.6em; }}
  header p {{ margin: 4px 0 0; opacity: .7; font-size: .9em; }}
  .container {{ max-width: 1100px; margin: 30px auto; padding: 0 20px; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin-bottom: 30px; }}
  .card {{ background: white; border-radius: 8px; padding: 20px; box-shadow: 0 2px 6px rgba(0,0,0,.08); text-align: center; }}
  .card .valor {{ font-size: 2em; font-weight: bold; }}
  .card .label {{ font-size: .85em; color: #777; margin-top: 4px; }}
  .ok {{ color: var(--verde); }} .erro {{ color: var(--vermelho); }} .info {{ color: var(--azul); }}
  section {{ background: white; border-radius: 8px; padding: 24px; margin-bottom: 24px; box-shadow: 0 2px 6px rgba(0,0,0,.08); }}
  h2 {{ margin-top: 0; border-bottom: 2px solid var(--cinza); padding-bottom: 10px; color: var(--escuro); }}
  table {{ width: 100%; border-collapse: collapse; font-size: .88em; }}
  th {{ background: var(--escuro); color: white; padding: 10px; text-align: left; }}
  td {{ padding: 9px 10px; border-bottom: 1px solid #eee; }}
  tr:hover td {{ background: #fafafa; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 12px; font-size: .75em; font-weight: bold; }}
  .badge-ok {{ background: #d5f5e3; color: var(--verde); }}
  .badge-err {{ background: #fadbd8; color: var(--vermelho); }}
  .badge-warn {{ background: #fdebd0; color: #e67e22; }}
  .anomalia-lista {{ list-style: none; padding: 0; }}
  .anomalia-lista li {{ padding: 8px 12px; margin: 4px 0; background: #fadbd8; border-left: 4px solid var(--vermelho); border-radius: 4px; font-size: .87em; }}
  .faixa-item {{ padding: 10px 14px; margin: 6px 0; background: #d6eaf8; border-left: 4px solid var(--azul); border-radius: 4px; }}
  footer {{ text-align: center; padding: 20px; color: #999; font-size: .82em; }}
</style>
</head>
<body>
<header>
  <h1>🇧🇷 Análise de Alíquotas Efetivas — Simulador IRPF 2022</h1>
  <p>Receita Federal do Brasil · Gerado em {data_hora}</p>
</header>
<div class="container">

  <!-- Cards de resumo -->
  <div class="cards">
    <div class="card">
      <div class="valor info">{total_pontos}</div>
      <div class="label">Pontos Simulados</div>
    </div>
    <div class="card">
      <div class="valor ok">{pontos_validos}</div>
      <div class="label">Resultados Válidos</div>
    </div>
    <div class="card">
      <div class="valor {classe_consist}">{consistencia}%</div>
      <div class="label">Consistência Geral</div>
    </div>
    <div class="card">
      <div class="valor {classe_prog}">{progressividade}</div>
      <div class="label">Progressividade</div>
    </div>
    <div class="card">
      <div class="valor info">{n_mudancas}</div>
      <div class="label">Mudanças de Faixa</div>
    </div>
    <div class="card">
      <div class="valor {classe_anom}">{n_anomalias}</div>
      <div class="label">Anomalias</div>
    </div>
  </div>

  <!-- Mudanças de faixa -->
  <section>
    <h2>📊 Mudanças de Faixa Detectadas</h2>
    {bloco_mudancas}
  </section>

  <!-- Anomalias -->
  <section>
    <h2>⚠️ Anomalias Identificadas</h2>
    {bloco_anomalias}
  </section>

  <!-- Tabela de resultados -->
  <section>
    <h2>📋 Resultados Detalhados</h2>
    <table>
      <thead>
        <tr>
          <th>Renda Anual (R$)</th>
          <th>Faixa Esperada</th>
          <th>Imposto Esperado (R$)</th>
          <th>Imposto Obtido (R$)</th>
          <th>Alíq. Efet. Esperada (%)</th>
          <th>Alíq. Efet. Obtida (%)</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        {linhas_tabela}
      </tbody>
    </table>
  </section>

  <!-- Tabela IRPF 2022 de referência -->
  <section>
    <h2>📖 Tabela Progressiva IRPF 2022 (Referência)</h2>
    <table>
      <thead>
        <tr><th>Faixa</th><th>Renda Mensal (R$)</th><th>Alíquota</th><th>Dedução Mensal (R$)</th></tr>
      </thead>
      <tbody>
        <tr><td>1</td><td>Até R$ 1.903,98</td><td>—  Isento</td><td>—</td></tr>
        <tr><td>2</td><td>R$ 1.903,99 a R$ 2.826,65</td><td>7,5%</td><td>R$ 142,80</td></tr>
        <tr><td>3</td><td>R$ 2.826,66 a R$ 3.751,05</td><td>15%</td><td>R$ 354,80</td></tr>
        <tr><td>4</td><td>R$ 3.751,06 a R$ 4.664,68</td><td>22,5%</td><td>R$ 636,13</td></tr>
        <tr><td>5</td><td>Acima de R$ 4.664,68</td><td>27,5%</td><td>R$ 869,36</td></tr>
      </tbody>
    </table>
  </section>

</div>
<footer>Projeto de Automação IRPF 2022 — Selenium WebDriver + Análise Automatizada</footer>
</body>
</html>
"""


class GeradorRelatorio:
    """Gera relatórios HTML e JSON a partir de ResultadoAnalise."""

    def __init__(self, relatorio: ResultadoAnalise):
        self.r = relatorio

    def _linhas_tabela(self) -> str:
        linhas = []
        for d in self.r.detalhes:
            badge = (
                '<span class="badge badge-ok">✓ OK</span>'
                if not d["anomalias"] and d["sucesso"]
                else '<span class="badge badge-err">✗ Anomalia</span>'
                if d["anomalias"]
                else '<span class="badge badge-warn">? Sem dado</span>'
            )
            imp_obt = f'{d["imposto_obtido"]:.2f}' if d["imposto_obtido"] is not None else "—"
            aliq_obt = f'{d["aliquota_obtida"]:.2f}' if d["aliquota_obtida"] is not None else "—"
            linhas.append(
                f"<tr>"
                f"<td>R$ {d['valor_anual']:,.2f}</td>"
                f"<td>{d['faixa_esperada']}</td>"
                f"<td>R$ {d['imposto_esperado']:,.2f}</td>"
                f"<td>R$ {imp_obt}</td>"
                f"<td>{d['aliquota_esperada']:.2f}%</td>"
                f"<td>{aliq_obt}%</td>"
                f"<td>{badge}</td>"
                f"</tr>"
            )
        return "\n".join(linhas)

    def _bloco_mudancas(self) -> str:
        if not self.r.mudancas_faixa_detectadas:
            return "<p>Nenhuma mudança de faixa detectada nos pontos testados.</p>"
        itens = []
        for v, fa, fb in self.r.mudancas_faixa_detectadas:
            itens.append(
                f'<div class="faixa-item">'
                f'<strong>R$ {v:,.2f}</strong> — Faixa {fa} → Faixa {fb}'
                f"</div>"
            )
        return "\n".join(itens)

    def _bloco_anomalias(self) -> str:
        if not self.r.anomalias:
            return '<p class="ok">✅ Nenhuma anomalia detectada.</p>'
        itens = [
            f'<li><strong>R$ {a["valor"]:,.2f}</strong>: {a["anomalia"]}</li>'
            for a in self.r.anomalias
        ]
        return f'<ul class="anomalia-lista">{"".join(itens)}</ul>'

    def salvar_html(self, caminho: str = "reports/relatorio_analise.html") -> str:
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        consist = self.r.consistencia_geral
        html = TEMPLATE_HTML.format(
            data_hora=datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            total_pontos=self.r.total_pontos,
            pontos_validos=self.r.pontos_validos,
            consistencia=consist,
            classe_consist="ok" if consist >= 80 else "erro",
            progressividade="✅ SIM" if self.r.progressividade_ok else "❌ NÃO",
            classe_prog="ok" if self.r.progressividade_ok else "erro",
            n_mudancas=len(self.r.mudancas_faixa_detectadas),
            n_anomalias=len(self.r.anomalias),
            classe_anom="ok" if not self.r.anomalias else "erro",
            bloco_mudancas=self._bloco_mudancas(),
            bloco_anomalias=self._bloco_anomalias(),
            linhas_tabela=self._linhas_tabela(),
        )
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(html)
        return caminho

    def salvar_json(self, caminho: str = "reports/relatorio_analise.json") -> str:
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        dados = {
            "gerado_em": datetime.now().isoformat(),
            "total_pontos": self.r.total_pontos,
            "pontos_validos": self.r.pontos_validos,
            "consistencia_geral_pct": self.r.consistencia_geral,
            "progressividade_ok": self.r.progressividade_ok,
            "mudancas_faixa": [
                {"valor_anual": v, "faixa_anterior": fa, "faixa_nova": fb}
                for v, fa, fb in self.r.mudancas_faixa_detectadas
            ],
            "anomalias": self.r.anomalias,
            "detalhes": self.r.detalhes,
        }
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2, default=str)
        return caminho
