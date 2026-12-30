#!/usr/bin/env python3
"""Validador visual dos dashboards: renderiza a página em várias larguras e aponta
erros de layout antes de publicar.

O que ele pega, em cada largura (padrão: 390, 768, 1280 px):

  overflow_horizontal   página mais larga que a viewport (barra de rolagem lateral)
  elemento_vazando      bloco, tabela ou gráfico passando da borda da tela
  texto_cortado         texto truncado por overflow:hidden com reticências que não aparecem
  rotulo_sobreposto     rótulos do eixo do gráfico colidindo entre si
  rotulo_cortado        rótulo de eixo maior que a área do gráfico
  grafico_apertado      canvas estreito demais para caber rótulo e legenda
  texto_miudo           texto renderizado abaixo de 10,5 px

Como funciona: injeta um auditor no HTML, abre a página no Chrome headless
(`--dump-dom`, sem dependências de Python), lê o resultado em JSON e, opcional
mente, salva um print de cada largura.

Uso:
    python3 tools/visual_check.py                      # index.html, larguras padrão
    python3 tools/visual_check.py --file outro.html
    python3 tools/visual_check.py --widths 390,768,1280 --screenshots out/visual
    python3 tools/visual_check.py --url https://exemplo.github.io/repo/
    python3 tools/visual_check.py --json                # saída para máquina

Código de saída: 0 quando não há erro, 1 quando algum erro aparece. Avisos
(`--strict` promove aviso a erro) não derrubam a checagem.

Sem dependências além do Python 3.9+ e do Chrome/Chromium já instalado.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

LARGURAS_PADRAO = "390,768,1280"
ALTURA = 900
ERROS = {
    "overflow_horizontal", "elemento_vazando", "texto_cortado",
    "rotulo_sobreposto", "rotulo_cortado", "grafico_apertado",
}
AVISOS = {"tabela_rolagem", "grafico_ausente", "legenda_apertada", "texto_miudo"}

CHROME_CANDIDATOS = [
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
    "chrome", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]

AUDITOR = r"""
function auditorVisual() {
  var OUT = {largura: window.innerWidth, altura: window.innerHeight, problemas: [], graficos: []};
  function add(tipo, detalhe) {
    if (OUT.problemas.length < 40) OUT.problemas.push({tipo: tipo, detalhe: detalhe});
  }
  function caminho(el) {
    var partes = [];
    while (el && el.nodeType === 1 && partes.length < 4) {
      var s = el.tagName.toLowerCase();
      if (el.id) { s += '#' + el.id; partes.unshift(s); break; }
      if (el.className && typeof el.className === 'string') {
        s += '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.');
      }
      partes.unshift(s);
      el = el.parentElement;
    }
    return partes.join(' > ');
  }
  function visivel(el) {
    var r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return false;
    var cs = getComputedStyle(el);
    return cs.visibility !== 'hidden' && cs.display !== 'none' && parseFloat(cs.opacity || '1') > 0.05;
  }

  /* 1. rolagem lateral */
  var de = document.documentElement;
  var larguraConteudo = Math.max(de.scrollWidth, document.body ? document.body.scrollWidth : 0);
  if (larguraConteudo > window.innerWidth + 1) {
    var culpados = [];
    var todos = document.body ? document.body.querySelectorAll('*') : [];
    for (var i = 0; i < todos.length; i++) {
      var el = todos[i];
      if (!visivel(el)) continue;
      var r = el.getBoundingClientRect();
      if (r.right > window.innerWidth + 1.5 || r.width > window.innerWidth + 1.5) {
        culpados.push(caminho(el) + ' (' + Math.round(r.width) + 'px, direita em ' + Math.round(r.right) + ')');
        if (culpados.length >= 4) break;
      }
    }
    add('overflow_horizontal', {largura_conteudo: larguraConteudo, viewport: window.innerWidth, culpados: culpados});
  }

  /* 2. texto cortado e 3. texto miudo */
  var nos = document.body ? document.body.querySelectorAll('*') : [];
  var miudos = [], cortados = [], rolagem = [];
  for (var j = 0; j < nos.length; j++) {
    var n = nos[j];
    if (!visivel(n)) continue;
    var cs = getComputedStyle(n);
    var temTextoProprio = false;
    for (var k = 0; k < n.childNodes.length; k++) {
      var c = n.childNodes[k];
      if (c.nodeType === 3 && c.textContent.trim().length > 1) { temTextoProprio = true; break; }
    }
    if (!temTextoProprio) continue;
    var fonte = parseFloat(cs.fontSize);
    if (fonte && fonte < 10) {
      miudos.push(caminho(n) + ' ' + cs.fontSize + ' "' + n.textContent.trim().slice(0, 24) + '"');
    }
    if ((cs.overflow === 'hidden' || cs.overflowX === 'hidden') &&
        n.scrollWidth > n.clientWidth + 1 && n.clientWidth > 0 &&
        cs.textOverflow !== 'ellipsis') {
      cortados.push(caminho(n) + ' ' + n.scrollWidth + '>' + n.clientWidth + ' "' +
                    n.textContent.trim().slice(0, 30) + '"');
    }
    if (cs.overflowX === 'auto' || cs.overflowX === 'scroll') {
      if (n.scrollWidth > n.clientWidth + 1) {
        rolagem.push(caminho(n) + ' ' + n.scrollWidth + '>' + n.clientWidth);
      }
    }
  }
  if (miudos.length) add('texto_miudo', miudos.slice(0, 5));
  if (cortados.length) add('texto_cortado', cortados.slice(0, 5));
  if (rolagem.length) add('tabela_rolagem', rolagem.slice(0, 4));

  /* 4-6. gráficos: rótulos sobrepostos, cortados, canvas apertado */
  var canvases = document.querySelectorAll('canvas');
  function charts() {
    if (typeof Chart === 'undefined') return [];
    if (Chart.instances) return Object.keys(Chart.instances).map(function (k) { return Chart.instances[k]; });
    if (Chart.getChart) {
      return Array.prototype.map.call(canvases, function (c) { return Chart.getChart(c); })
        .filter(function (x) { return !!x; });
    }
    return [];
  }
  var instancias = charts();
  instancias.forEach(function (ch) {
    try { ch.options.animation = false; ch.update('none'); } catch (e) {}
    var cv = ch.canvas;
    var nome = cv.id || caminho(cv);
    var larguraCv = cv.clientWidth;
    OUT.graficos.push({id: nome, largura: larguraCv, altura: cv.clientHeight});
    if (larguraCv < 220) add('grafico_apertado', nome + ' com ' + Math.round(larguraCv) + 'px de largura');

    var ctx = ch.ctx;
    Object.keys(ch.scales || {}).forEach(function (id) {
      var sc = ch.scales[id];
      if (!sc || !/^x/.test(id)) return;
      var ticks = sc.ticks || [];
      var rot = Math.abs(sc.labelRotation || 0) * Math.PI / 180;
      var fonte = (sc.options && sc.options.ticks && sc.options.ticks.font) || {};
      var tamanho = parseFloat(fonte.size) || 11;
      var caixas = [];
      for (var i = 0; i < ticks.length; i++) {
        var txt = ticks[i].label == null ? '' : String(ticks[i].label);
        if (!txt) continue;
        var w = ctx.measureText(txt).width;
        var h = tamanho * 1.2;
        var extX = Math.abs(w * Math.cos(rot)) + Math.abs(h * Math.sin(rot));
        var x = sc.getPixelForTick(i);
        caixas.push({txt: txt, x: x, esq: x - extX / 2, dir: x + extX / 2, largura: w});
      }
      caixas.sort(function (a, b) { return a.esq - b.esq; });
      var sobre = [];
      for (var k = 1; k < caixas.length; k++) {
        if (caixas[k].esq < caixas[k - 1].dir - 1) {
          sobre.push(caixas[k - 1].txt + ' / ' + caixas[k].txt +
                     ' (' + Math.round(caixas[k - 1].dir - caixas[k].esq) + 'px)');
        }
      }
      if (sobre.length) add('rotulo_sobreposto', {grafico: nome, eixo: id, pares: sobre.slice(0, 4),
                                                  rotulos: caixas.length,
                                                  rotacao: Math.round(sc.labelRotation || 0)});
      /* rótulo que passa da borda do canvas */
      var larguraCv2 = cv.clientWidth;
      var fora = caixas.filter(function (c) { return c.esq < -1 || c.dir > larguraCv2 + 1; });
      if (fora.length) add('rotulo_cortado', {grafico: nome, eixo: id,
        fora: fora.length, exemplos: fora.slice(0, 3).map(function (c) { return c.txt; }),
        canvas: Math.round(larguraCv2)});
      /* rótulo mais largo que a área do gráfico: fica ilegível mesmo sem colidir */
      var area = ch.chartArea;
      if (area) {
        var largos = caixas.filter(function (c) { return c.largura > (area.right - area.left) * 0.85; });
        if (largos.length) add('rotulo_cortado', {grafico: nome, eixo: id,
          largos: largos.slice(0, 2).map(function (c) { return c.txt + ' ' + Math.round(c.largura) + 'px'; }),
          area: Math.round(area.right - area.left)});
      }
    });
    /* legenda ocupando mais que a largura */
    var leg = ch.legend;
    if (leg && leg.legendHitBoxes) {
      var excede = leg.legendHitBoxes.some(function (b) { return b.left + b.width > larguraCv + 1; });
      if (excede) add('legenda_apertada', nome);
    }
  });
  if (canvases.length && !instancias.length) add('grafico_ausente', canvases.length + ' canvas sem instância de Chart');

  var alvo = document.createElement('script');
  alvo.type = 'application/json';
  alvo.id = '__visual_audit';
  alvo.textContent = JSON.stringify(OUT);
  document.documentElement.appendChild(alvo);
}
"""


def achar_chrome() -> str | None:
    for nome in CHROME_CANDIDATOS:
        caminho = shutil.which(nome) if os.sep not in nome else (nome if Path(nome).exists() else None)
        if caminho:
            return caminho
    return None


def injetar(conteudo: str) -> str:
    """Coloca o auditor no fim do body, depois do script da página."""
    bloco = "<script>\n" + AUDITOR + "\n</script>\n"
    if "</body>" in conteudo:
        return conteudo.replace("</body>", bloco + "</body>", 1)
    return conteudo + bloco


def preparar_html(origem: str, url: bool) -> tuple[str, tempfile.TemporaryDirectory | None]:
    """Devolve o caminho de um HTML com o auditor injetado."""
    if url:
        with urllib.request.urlopen(origem, timeout=30) as resposta:
            conteudo = resposta.read().decode("utf-8", "replace")
        base = origem.rsplit("/", 1)[0] + "/"
        if "<base " not in conteudo:
            conteudo = conteudo.replace("<head>", f'<head>\n<base href="{base}">', 1)
        tmp = tempfile.TemporaryDirectory(prefix="visual-check-")
        destino = Path(tmp.name) / "pagina.html"
        destino.write_text(conteudo, encoding="utf-8")
        return str(destino), tmp

    html_texto = Path(origem).read_text(encoding="utf-8")
    tmp = tempfile.TemporaryDirectory(prefix="visual-check-")
    destino = Path(tmp.name) / "pagina.html"
    # os caminhos relativos (assets/) precisam continuar valendo: cópia ao lado
    origem_pai = Path(origem).resolve().parent
    for item in origem_pai.iterdir():
        if item.name in ("assets", "charts", "docs", "data"):
            try:
                if item.is_dir():
                    shutil.copytree(item, Path(tmp.name) / item.name, dirs_exist_ok=True)
            except OSError:
                pass
    destino.write_text(html_texto, encoding="utf-8")
    return str(destino), tmp


MOLDE = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;padding:0;background:#fff}}
iframe{{display:block;border:0;width:{largura}px;height:{altura}px}}
</style></head><body>
<iframe id="alvo" src="{pagina}"></iframe>
<script>
var AUDITOR = {auditor};
var alvo = document.getElementById('alvo');
alvo.addEventListener('load', function () {{
  setTimeout(function () {{
    var saida = {{largura: {largura}, altura: {altura}, problemas: [], graficos: [], erro: null}};
    try {{
      var doc = alvo.contentDocument;
      var win = alvo.contentWindow;
      var s = doc.createElement('script');
      s.textContent = 'window.__AUDITOR_FN__ = ' + AUDITOR.toString() + '; window.__AUDITOR_FN__();';
      doc.body.appendChild(s);
      var no = doc.getElementById('__visual_audit');
      if (no) {{ saida = JSON.parse(no.textContent); }}
      else {{ saida.erro = 'auditor nao escreveu o resultado'; }}
    }} catch (e) {{ saida.erro = 'falha ao auditar: ' + e.message; }}
    saida.largura = {largura};
    saida.janela_interna = saida.largura_interna || null;
    var marca = document.createElement('script');
    marca.type = 'application/json';
    marca.id = '__visual_audit';
    marca.textContent = JSON.stringify(saida);
    document.documentElement.appendChild(marca);
  }}, 250);
}});
</script></body></html>"""


def auditar(chrome: str, pagina: str, largura: int, altura: int) -> dict:
    molde = Path(pagina).parent / f"__molde-{largura}.html"
    molde.write_text(MOLDE.format(largura=largura, altura=altura,
                                  pagina=Path(pagina).name, auditor=AUDITOR),
                     encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="visual-profile-") as perfil:
        comando = [
            chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
            "--disable-dev-shm-usage", "--force-device-scale-factor=1",
            f"--user-data-dir={perfil}",
            f"--window-size={largura},{altura}",
            "--virtual-time-budget=12000",
            "--run-all-compositor-stages-before-draw",
            "--allow-file-access-from-files", "--dump-dom", f"file://{molde}",
        ]
        saida = subprocess.run(comando, capture_output=True, text=True, timeout=120)
    dom = saida.stdout
    achados = re.findall(r'<script type="application/json" id="__visual_audit">(.*?)</script>', dom, re.S)
    achado = achados[-1] if achados else None
    if not achado:
        return {"largura": largura, "erro": "auditor não rodou", "stderr": saida.stderr[-400:], "problemas": []}
    try:
        return json.loads(html.unescape(achado))
    except json.JSONDecodeError as exc:
        return {"largura": largura, "erro": f"JSON inválido: {exc}", "problemas": []}


def capturar(chrome: str, pagina: str, largura: int, altura: int, destino: Path) -> bool:
    destino.parent.mkdir(parents=True, exist_ok=True)
    molde = Path(pagina).parent / f"__molde-print-{largura}-{altura}.html"
    molde.write_text(MOLDE.format(largura=largura, altura=altura,
                                  pagina=Path(pagina).name, auditor=AUDITOR),
                     encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="visual-profile-") as perfil:
        comando = [
            chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
            "--disable-dev-shm-usage", "--force-device-scale-factor=1",
            f"--user-data-dir={perfil}",
            f"--window-size={largura},{altura}",
            "--virtual-time-budget=12000",
            "--run-all-compositor-stages-before-draw",
            "--allow-file-access-from-files", f"--screenshot={destino}", f"file://{molde}",
        ]
        subprocess.run(comando, capture_output=True, text=True, timeout=120)
    return destino.exists() and destino.stat().st_size > 0


def resumir(problema: dict) -> str:
    tipo = problema["tipo"]
    detalhe = problema["detalhe"]
    if isinstance(detalhe, list):
        return f"{tipo}: " + " | ".join(str(d) for d in detalhe)
    if isinstance(detalhe, dict):
        if "pares" in detalhe:
            return f"{tipo} em {detalhe.get('grafico')} ({detalhe.get('eixo')}): " + \
                   " | ".join(detalhe["pares"]) + f" — {detalhe.get('rotulos')} rótulos"
        if "culpados" in detalhe:
            return f"{tipo}: conteúdo {detalhe.get('largura_conteudo')}px em viewport " \
                   f"{detalhe.get('viewport')}px — " + " | ".join(detalhe.get("culpados") or [])
        partes = [f"{k}={v}" for k, v in detalhe.items() if k not in ("grafico", "eixo")]
        return f"{tipo}: " + " ".join(partes)
    return f"{tipo}: {detalhe}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Checagem de layout do dashboard em várias larguras.")
    parser.add_argument("--file", default="index.html", help="HTML local a checar (padrão: index.html)")
    parser.add_argument("--url", default=None, help="URL pública a checar (baixa a página e audita)")
    parser.add_argument("--widths", default=LARGURAS_PADRAO, help="larguras em px, separadas por vírgula")
    parser.add_argument("--height", type=int, default=ALTURA, help="altura da viewport na auditoria")
    parser.add_argument("--screenshots", default=None, help="diretório para salvar um print por largura")
    parser.add_argument("--screenshot-height", type=int, default=2400, help="altura do print")
    parser.add_argument("--json", action="store_true", help="imprime o resultado em JSON")
    parser.add_argument("--strict", action="store_true", help="trata aviso como erro")
    parser.add_argument("--chrome", default=None, help="caminho do Chrome/Chromium")
    args = parser.parse_args()

    chrome = args.chrome or achar_chrome()
    if not chrome:
        print("Chrome/Chromium não encontrado. Instale o Chrome ou passe --chrome /caminho/chrome.", file=sys.stderr)
        return 2

    origem = args.url or args.file
    if not args.url and not Path(origem).exists():
        print(f"Arquivo não encontrado: {origem}", file=sys.stderr)
        return 2

    pagina, tmp = preparar_html(origem, bool(args.url))
    larguras = [int(w) for w in args.widths.split(",") if w.strip()]
    resultados = []
    falhas = 0
    for largura in larguras:
        resultado = auditar(chrome, pagina, largura, args.height)
        resultados.append(resultado)
        erros = [p for p in resultado.get("problemas", []) if p["tipo"] in ERROS]
        avisos = [p for p in resultado.get("problemas", []) if p["tipo"] in AVISOS]
        falhas += len(erros) + (len(avisos) if args.strict else 0)
        if resultado.get("erro"):
            falhas += 1
        if args.screenshots:
            destino = Path(args.screenshots) / f"largura-{largura}.png"
            capturar(chrome, pagina, largura, args.screenshot_height, destino)

    if args.json:
        print(json.dumps({"origem": origem, "resultados": resultados,
                          "falhas": falhas}, ensure_ascii=False, indent=2))
    else:
        print(f"Checagem visual: {origem}")
        for resultado in resultados:
            largura = resultado.get("largura")
            print(f"\n  {largura}px")
            if resultado.get("erro"):
                print(f"    ! {resultado['erro']}")
                continue
            problemas = resultado.get("problemas", [])
            if not problemas:
                print("    ok, nenhum problema de layout")
                continue
            for problema in problemas:
                marca = "x" if problema["tipo"] in ERROS else "-"
                print(f"    {marca} {resumir(problema)}")
        print()
        print("resultado:", "FALHOU" if falhas else "ok")

    if tmp:
        tmp.cleanup()
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
