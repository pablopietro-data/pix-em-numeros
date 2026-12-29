#!/usr/bin/env python3
"""
Pix em Números - análise dos meios de pagamento no Brasil.

Lê os arquivos brutos do Banco Central em data/raw/, gera:
  - data/processed/*.csv   (tabelas tratadas)
  - charts/*.png           (gráficos para o README)
  - docs/data.json         (os números do dashboard)
  - index.html             (dashboard autocontido, com os números embutidos)

Unidades de origem (BCB): quantidades em milhares de transações,
valores em R$ milhões. Aqui a exibição usa bilhões de transações e
R$ trilhões (ou R$ bilhões quando indicado).
"""
import json
import os
from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
PROC = os.path.join(ROOT, "data", "processed")
CHARTS = os.path.join(ROOT, "charts")
DOCS = os.path.join(ROOT, "docs")

# instrumento -> (coluna de quantidade, coluna de valor, cor no gráfico)
INSTRUMENTOS = [
    ("Pix", "quantidadePix", "valorPix", "#2ee6a8"),
    ("Cartão de crédito", "quantidadeCartaoCredito", "valorCartaoCredito", "#6ea8fe"),
    ("Cartão de débito", "quantidadeCartaoDebito", "valorCartaoDebito", "#ffb454"),
    ("Boleto", "quantidadeBoleto", "valorBoleto", "#c792ea"),
    ("TED", "quantidadeTED", "valorTED", "#ff7b72"),
    ("Cartão pré-pago", "quantidadeCartaoPrePago", "valorCartaoPrePago", "#8b949e"),
    ("Cheque", "quantidadeCheque", "valorCheque", "#7ee787"),
    ("DOC", "quantidadeDOC", "valorDOC", "#a5d6ff"),
    ("TEC", "quantidadeTEC", "valorTEC", "#d2a8ff"),
    ("Transferência intrabancária", "quantidadeTransIntrabancaria", "valorTransIntrabancaria", "#ffa657"),
    ("Convênios", "quantidadeConvenios", "valorConvenios", "#79c0ff"),
    ("Débito direto", "quantidadeDebitoDireto", "valorDebitoDireto", "#ffc9c9"),
    ("Saques", "quantidadeSaques", "valorSaques", "#9ecbff"),
]

FOCO = ["Pix", "Cartão de crédito", "Cartão de débito", "Boleto", "TED"]

MESES_CURTOS = ["jan", "fev", "mar", "abr", "mai", "jun",
                "jul", "ago", "set", "out", "nov", "dez"]


def trimestre_de(iso_date):
    """'2026-09-30' -> ('2026Q3', 2026, 3)"""
    ano = int(iso_date[:4])
    mes = int(iso_date[5:7])
    tri = (mes - 1) // 3 + 1
    return "%dQ%d" % (ano, tri), ano, tri


def mes_de(yyyymm):
    """'202611' -> ('nov/26', '2026-11')"""
    ano = int(yyyymm[:4])
    mes = int(yyyymm[4:6])
    return "%s/%s" % (MESES_CURTOS[mes - 1], str(ano)[2:]), "%d-%02d" % (ano, mes)


def num(v):
    return float(v or 0)


def carrega(nome):
    with open(os.path.join(RAW, nome), encoding="utf-8") as fh:
        return json.load(fh)["value"]


def br(n, casas=2):
    s = ("%.*f" % (casas, n))
    return s.replace(".", ",")


def main():
    os.makedirs(PROC, exist_ok=True)
    os.makedirs(CHARTS, exist_ok=True)
    os.makedirs(DOCS, exist_ok=True)

    trim_raw = sorted(carrega("mpv_trimestral.json"), key=lambda r: r["datatrimestre"])
    mens_raw = sorted(carrega("mpv_mensal.json"), key=lambda r: r["AnoMes"])

    # ---------------- série trimestral ----------------
    tri_labels = []
    tri = {nome: {"qtd": [], "valor": [], "ticket": []} for nome, *_ in INSTRUMENTOS}
    total_qtd, total_valor = [], []

    for r in trim_raw:
        label, _, _ = trimestre_de(r["datatrimestre"])
        tri_labels.append(label)
        soma_q = soma_v = 0.0
        for nome, cq, cv, _cor in INSTRUMENTOS:
            q = num(r.get(cq)) / 1e6  # milhares -> bilhões de transações
            v = num(r.get(cv)) / 1e6  # R$ milhões -> R$ trilhões
            tri[nome]["qtd"].append(round(q, 6))
            tri[nome]["valor"].append(round(v, 6))
            tri[nome]["ticket"].append(round((num(r.get(cv)) / num(r.get(cq)) * 1000), 2) if num(r.get(cq)) else 0)
            soma_q += q
            soma_v += v
        total_qtd.append(round(soma_q, 6))
        total_valor.append(round(soma_v, 6))

    for nome in tri:
        tri[nome]["share_qtd"] = [round(100 * tri[nome]["qtd"][i] / total_qtd[i], 2) if total_qtd[i] else 0
                                  for i in range(len(tri_labels))]
        tri[nome]["share_valor"] = [round(100 * tri[nome]["valor"][i] / total_valor[i], 2) if total_valor[i] else 0
                                    for i in range(len(tri_labels))]

    # ---------------- série mensal ----------------
    men_labels, men_mes_iso = [], []
    men_pix_qtd, men_pix_valor = [], []
    men_outros = {k: {"qtd": [], "valor": []} for k in ("TED", "Boleto", "Cheque", "DOC", "TEC")}
    mapa_mensal = {
        "TED": ("quantidadeTED", "valorTED"),
        "Boleto": ("quantidadeBoleto", "valorBoleto"),
        "Cheque": ("quantidadeCheque", "valorCheque"),
        "DOC": ("quantidadeDOC", "valorDOC"),
        "TEC": ("quantidadeTEC", "valorTEC"),
    }
    for r in mens_raw:
        label, iso = mes_de(r["AnoMes"])
        men_labels.append(label)
        men_mes_iso.append(iso)
        men_pix_qtd.append(round(num(r["quantidadePix"]) / 1e6, 6))
        men_pix_valor.append(round(num(r["valorPix"]) / 1e6, 6))
        for nome, (cq, cv) in mapa_mensal.items():
            men_outros[nome]["qtd"].append(round(num(r[cq]) / 1e6, 6))
            men_outros[nome]["valor"].append(round(num(r[cv]) / 1e6, 6))

    # ---------------- validação: trimestre = soma dos meses ----------------
    idx_mes = {iso: i for i, iso in enumerate(men_mes_iso)}
    validacao = []
    for i, r in enumerate(trim_raw):
        label, ano, t = trimestre_de(r["datatrimestre"])
        meses = ["%d-%02d" % (ano, 3 * (t - 1) + k) for k in (1, 2, 3)]
        if not all(m in idx_mes for m in meses):
            continue
        soma_q = sum(men_pix_qtd[idx_mes[m]] for m in meses)
        soma_v = sum(men_pix_valor[idx_mes[m]] for m in meses)
        validacao.append({
            "trimestre": label,
            "soma_meses_transacoes_bi": round(soma_q, 4),
            "trimestre_transacoes_bi": round(tri["Pix"]["qtd"][i], 4),
            "soma_meses_valor_tri": round(soma_v, 4),
            "trimestre_valor_tri": round(tri["Pix"]["valor"][i], 4),
            "diferenca_relativa_pct": round(100 * abs(soma_q - tri["Pix"]["qtd"][i]) / tri["Pix"]["qtd"][i], 4) if tri["Pix"]["qtd"][i] else None,
        })

    # ---------------- destaques calculados ----------------
    i_ult = len(tri_labels) - 1
    i_pix_ini = next(i for i, v in enumerate(tri["Pix"]["qtd"]) if v > 0)

    def primeiro_indice(serie, cond):
        for i, v in enumerate(serie):
            if cond(v):
                return i
        return None

    destaques = []

    i1bi = primeiro_indice(men_pix_qtd, lambda v: v >= 1.0)
    if i1bi is not None:
        destaques.append({
            "titulo": "Primeiro mês com mais de 1 bilhão de Pix",
            "texto": "%s de %s: %s bilhões de transações." % (
                men_labels[i1bi].split("/")[0], men_labels[i1bi].split("/")[1], br(men_pix_qtd[i1bi])),
        })

    i1tri = primeiro_indice(tri["Pix"]["valor"], lambda v: v >= 1.0)
    if i1tri is not None:
        destaques.append({
            "titulo": "Primeiro trimestre acima de R$ 1 trilhão em Pix",
            "texto": "%s: R$ %s trilhão movimentado." % (tri_labels[i1tri], br(tri["Pix"]["valor"][i1tri])),
        })

    for nome in ("Boleto", "Cartão de débito", "Cartão de crédito", "TED"):
        for metrica, rotulo in (("qtd", "em quantidade de transações"), ("valor", "em valor movimentado")):
            idx = primeiro_indice(
                list(range(len(tri_labels))),
                lambda i: tri["Pix"][metrica][i] > tri[nome][metrica][i] and i > i_pix_ini,
            )
            if idx is not None:
                destaques.append({
                    "titulo": "Pix supera %s %s" % (nome.lower(), rotulo),
                    "texto": "Aconteceu em %s e a diferença só aumentou desde então." % tri_labels[idx],
                })

    i_meta = primeiro_indice(tri["Pix"]["share_qtd"], lambda v: v >= 50.0)
    if i_meta is not None:
        destaques.append({
            "titulo": "Pix passa da metade das transações",
            "texto": "%s: %s%% de todas as transações dos meios monitorados. Em %s, são %s%%." % (
                tri_labels[i_meta], br(tri["Pix"]["share_qtd"][i_meta], 1),
                tri_labels[i_ult], br(tri["Pix"]["share_qtd"][i_ult], 1)),
        })

    t_ini = tri["Pix"]["ticket"][i_pix_ini]
    t_fim = tri["Pix"]["ticket"][i_ult]
    destaques.append({
        "titulo": "Ticket médio do Pix caiu",
        "texto": "De R$ %s em %s para R$ %s em %s (-%s%%): mais gente usando para valores menores." % (
            br(t_ini), tri_labels[i_pix_ini], br(t_fim), tri_labels[i_ult], br(100 * (1 - t_fim / t_ini), 0)),
    })

    i_max_mes = max(range(len(men_pix_qtd)), key=lambda i: men_pix_qtd[i])
    destaques.append({
        "titulo": "Maior mês da série",
        "texto": "%s: %s bilhões de transações e R$ %s trilhão." % (
            men_labels[i_max_mes], br(men_pix_qtd[i_max_mes]), br(men_pix_valor[i_max_mes])),
    })

    crescimento = tri["Pix"]["qtd"][i_ult] / tri["Pix"]["qtd"][i_pix_ini]
    destaques.append({
        "titulo": "Crescimento desde o lançamento",
        "texto": "De %s milhões de transações em %s para %s bilhões em %s: %s vezes em %d trimestres." % (
            br(tri["Pix"]["qtd"][i_pix_ini] * 1000, 1), tri_labels[i_pix_ini],
            br(tri["Pix"]["qtd"][i_ult]), tri_labels[i_ult],
            br(crescimento, 0), i_ult - i_pix_ini),
    })

    # ---------------- KPIs ----------------
    ano_ant = i_ult - 4
    var_qtd = 100 * (tri["Pix"]["qtd"][i_ult] / tri["Pix"]["qtd"][ano_ant] - 1) if ano_ant >= 0 else None
    var_val = 100 * (tri["Pix"]["valor"][i_ult] / tri["Pix"]["valor"][ano_ant] - 1) if ano_ant >= 0 else None
    cartoes_qtd = tri["Cartão de crédito"]["qtd"][i_ult] + tri["Cartão de débito"]["qtd"][i_ult]

    kpis = [
        {"label": "Transações Pix em %s" % tri_labels[i_ult],
         "valor": br(tri["Pix"]["qtd"][i_ult]) + " bi",
         "detalhe": ("+%s%% vs %s" % (br(var_qtd, 1), tri_labels[ano_ant])) if var_qtd is not None else "série trimestral"},
        {"label": "Valor movimentado em Pix",
         "valor": "R$ " + br(tri["Pix"]["valor"][i_ult]) + " tri",
         "detalhe": ("+%s%% vs %s" % (br(var_val, 1), tri_labels[ano_ant])) if var_val is not None else ""},
        {"label": "Participação do Pix nas transações",
         "valor": br(tri["Pix"]["share_qtd"][i_ult], 1) + "%",
         "detalhe": "de todos os meios monitorados pelo BCB"},
        {"label": "Participação do Pix no valor",
         "valor": br(tri["Pix"]["share_valor"][i_ult], 1) + "%",
         "detalhe": "do valor total movimentado"},
        {"label": "Ticket médio do Pix",
         "valor": "R$ " + br(tri["Pix"]["ticket"][i_ult]),
         "detalhe": "crédito R$ %s · débito R$ %s" % (br(tri["Cartão de crédito"]["ticket"][i_ult]),
                                                     br(tri["Cartão de débito"]["ticket"][i_ult]))},
        {"label": "Pix por transação de cartão",
         "valor": br(tri["Pix"]["qtd"][i_ult] / cartoes_qtd, 1) + "x",
         "detalhe": "crédito + débito somados, em quantidade"},
    ]

    # ---------------- tabela dos últimos trimestres ----------------
    tabela_labels = tri_labels[-8:]
    tabela = {
        "labels": tabela_labels,
        "linhas": [
            {"nome": "Pix", "qtd": tri["Pix"]["qtd"][-8:], "valor": tri["Pix"]["valor"][-8:],
             "share_qtd": tri["Pix"]["share_qtd"][-8:], "ticket": tri["Pix"]["ticket"][-8:]},
            {"nome": "Cartão de crédito", "qtd": tri["Cartão de crédito"]["qtd"][-8:],
             "valor": tri["Cartão de crédito"]["valor"][-8:],
             "share_qtd": tri["Cartão de crédito"]["share_qtd"][-8:],
             "ticket": tri["Cartão de crédito"]["ticket"][-8:]},
            {"nome": "Cartão de débito", "qtd": tri["Cartão de débito"]["qtd"][-8:],
             "valor": tri["Cartão de débito"]["valor"][-8:],
             "share_qtd": tri["Cartão de débito"]["share_qtd"][-8:],
             "ticket": tri["Cartão de débito"]["ticket"][-8:]},
            {"nome": "Boleto", "qtd": tri["Boleto"]["qtd"][-8:], "valor": tri["Boleto"]["valor"][-8:],
             "share_qtd": tri["Boleto"]["share_qtd"][-8:], "ticket": tri["Boleto"]["ticket"][-8:]},
            {"nome": "TED", "qtd": tri["TED"]["qtd"][-8:], "valor": tri["TED"]["valor"][-8:],
             "share_qtd": tri["TED"]["share_qtd"][-8:], "ticket": tri["TED"]["ticket"][-8:]},
        ],
    }

    # ---------------- CSVs ----------------
    with open(os.path.join(PROC, "pix_mensal.csv"), "w", encoding="utf-8", newline="") as fh:
        import csv as _csv
        w = _csv.writer(fh, delimiter=";")
        w.writerow(["mes", "transacoes_pix_bilhoes", "valor_pix_trilhoes",
                    "transacoes_ted_bilhoes", "valor_ted_trilhoes",
                    "transacoes_boleto_bilhoes", "valor_boleto_trilhoes",
                    "transacoes_cheque_bilhoes", "valor_cheque_trilhoes",
                    "transacoes_doc_bilhoes", "valor_doc_trilhoes",
                    "transacoes_tec_bilhoes", "valor_tec_trilhoes"])
        for i, iso in enumerate(men_mes_iso):
            w.writerow([iso,
                        men_pix_qtd[i], men_pix_valor[i],
                        men_outros["TED"]["qtd"][i], men_outros["TED"]["valor"][i],
                        men_outros["Boleto"]["qtd"][i], men_outros["Boleto"]["valor"][i],
                        men_outros["Cheque"]["qtd"][i], men_outros["Cheque"]["valor"][i],
                        men_outros["DOC"]["qtd"][i], men_outros["DOC"]["valor"][i],
                        men_outros["TEC"]["qtd"][i], men_outros["TEC"]["valor"][i]])

    with open(os.path.join(PROC, "meios_trimestral.csv"), "w", encoding="utf-8", newline="") as fh:
        import csv as _csv
        w = _csv.writer(fh, delimiter=";")
        cab = ["trimestre"]
        for nome, *_ in INSTRUMENTOS:
            cab += ["%s_transacoes_bilhoes" % nome, "%s_valor_trilhoes" % nome]
        w.writerow(cab)
        for i, label in enumerate(tri_labels):
            linha = [label]
            for nome, *_ in INSTRUMENTOS:
                linha += [tri[nome]["qtd"][i], tri[nome]["valor"][i]]
            w.writerow(linha)

    with open(os.path.join(PROC, "participacao_trimestral.csv"), "w", encoding="utf-8", newline="") as fh:
        import csv as _csv
        w = _csv.writer(fh, delimiter=";")
        w.writerow(["trimestre", "total_transacoes_bilhoes", "total_valor_trilhoes",
                    "pix_participacao_transacoes_pct", "pix_participacao_valor_pct",
                    "cartao_credito_participacao_transacoes_pct", "cartao_debito_participacao_transacoes_pct",
                    "boleto_participacao_transacoes_pct", "ted_participacao_transacoes_pct"])
        for i, label in enumerate(tri_labels):
            w.writerow([label, total_qtd[i], total_valor[i],
                        tri["Pix"]["share_qtd"][i], tri["Pix"]["share_valor"][i],
                        tri["Cartão de crédito"]["share_qtd"][i], tri["Cartão de débito"]["share_qtd"][i],
                        tri["Boleto"]["share_qtd"][i], tri["TED"]["share_qtd"][i]])

    # ---------------- data.json ----------------
    meta_trim = json.load(open(os.path.join(RAW, "mpv_trimestral.meta.json"), encoding="utf-8"))
    meta_men = json.load(open(os.path.join(RAW, "mpv_mensal.meta.json"), encoding="utf-8"))

    payload = {
        "meta": {
            "gerado_em": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "coletado_em": meta_trim["coletado_em_utc"],
            "fonte": "Banco Central do Brasil — Estatísticas de Meios de Pagamentos (API Olinda / MPV_DadosAbertos v1)",
            "url_fonte": "https://dadosabertos.bcb.gov.br/dataset/estatisticas-meios-pagamentos",
            "primeiro_trimestre": tri_labels[0],
            "ultimo_trimestre": tri_labels[-1],
            "primeiro_mes": men_labels[0],
            "ultimo_mes": men_labels[-1],
            "unidades": "quantidades em bilhões de transações; valores em R$ trilhões",
        },
        "kpis": kpis,
        "destaques": destaques,
        "mensal": {
            "labels": men_labels,
            "pix_transacoes_bi": men_pix_qtd,
            "pix_valor_tri": men_pix_valor,
        },
        "trimestral": {
            "labels": tri_labels,
            "total_transacoes_bi": total_qtd,
            "total_valor_tri": total_valor,
            "series": [
                {"nome": nome, "cor": cor,
                 "qtd": tri[nome]["qtd"], "valor": tri[nome]["valor"],
                 "share_qtd": tri[nome]["share_qtd"], "share_valor": tri[nome]["share_valor"],
                 "ticket": tri[nome]["ticket"]}
                for nome, _cq, _cv, cor in INSTRUMENTOS if nome in FOCO
            ],
        },
        "tabela": tabela,
        "validacao": validacao[-6:],
    }

    with open(os.path.join(DOCS, "data.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)

    # ---------------- dashboard autocontido ----------------
    tpl_path = os.path.join(ROOT, "src", "dashboard_template.html")
    if os.path.exists(tpl_path):
        tpl = open(tpl_path, encoding="utf-8").read()
        html = tpl.replace("__DATA_JSON__", json.dumps(payload, ensure_ascii=False))
        with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8") as fh:
            fh.write(html)

    # ---------------- gráficos ----------------
    plt.rcParams.update({
        "figure.facecolor": "#0b0f14",
        "axes.facecolor": "#0b0f14",
        "savefig.facecolor": "#0b0f14",
        "text.color": "#e6edf3",
        "axes.labelcolor": "#9aa7b4",
        "xtick.color": "#9aa7b4",
        "ytick.color": "#9aa7b4",
        "axes.edgecolor": "#1f2937",
        "font.size": 11,
        "axes.titlesize": 14,
        "axes.titleweight": "bold",
    })

    def estilo(ax, titulo, ylabel):
        ax.set_title(titulo, loc="left", pad=14)
        ax.set_ylabel(ylabel)
        ax.grid(True, color="#1f2937", linewidth=0.8)
        ax.set_axisbelow(True)
        for lado in ("top", "right"):
            ax.spines[lado].set_visible(False)

    # 1. Pix mês a mês
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(men_labels, men_pix_qtd, color="#2ee6a8", linewidth=2.2)
    ax.fill_between(range(len(men_labels)), men_pix_qtd, color="#2ee6a8", alpha=0.12)
    ax.set_xticks(range(0, len(men_labels), 6))
    ax.set_xticklabels([men_labels[i] for i in range(0, len(men_labels), 6)], rotation=0)
    estilo(ax, "Transações Pix por mês (bilhões)", "bilhões de transações")
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS, "pix_transacoes_mensal.png"), dpi=140)
    plt.close(fig)

    # 2. Participação nas transações
    fig, ax = plt.subplots(figsize=(11, 5))
    for serie in payload["trimestral"]["series"]:
        ax.plot(tri_labels, serie["share_qtd"], marker="o", markersize=3,
                linewidth=2, color=serie["cor"], label=serie["nome"])
    ax.set_xticks(range(0, len(tri_labels), 2))
    ax.set_xticklabels([tri_labels[i] for i in range(0, len(tri_labels), 2)])
    estilo(ax, "Participação nas transações dos meios monitorados (%)", "% das transações")
    ax.legend(frameon=False, ncol=3, fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS, "participacao_transacoes.png"), dpi=140)
    plt.close(fig)

    # 3. Valor por meio
    fig, ax = plt.subplots(figsize=(11, 5))
    for serie in payload["trimestral"]["series"]:
        ax.plot(tri_labels, serie["valor"], marker="o", markersize=3,
                linewidth=2, color=serie["cor"], label=serie["nome"])
    ax.set_xticks(range(0, len(tri_labels), 2))
    ax.set_xticklabels([tri_labels[i] for i in range(0, len(tri_labels), 2)])
    estilo(ax, "Valor movimentado por meio de pagamento (R$ trilhões por trimestre)", "R$ trilhões")
    ax.legend(frameon=False, ncol=3, fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS, "valor_por_meio.png"), dpi=140)
    plt.close(fig)

    # 4. Ticket médio
    fig, ax = plt.subplots(figsize=(11, 5))
    for serie in payload["trimestral"]["series"]:
        ax.plot(tri_labels, serie["ticket"], marker="o", markersize=3,
                linewidth=2, color=serie["cor"], label=serie["nome"])
    ax.set_xticks(range(0, len(tri_labels), 2))
    ax.set_xticklabels([tri_labels[i] for i in range(0, len(tri_labels), 2)])
    estilo(ax, "Ticket médio por transação (R$)", "R$ por transação")
    ax.legend(frameon=False, ncol=3, fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS, "ticket_medio.png"), dpi=140)
    plt.close(fig)

    # 5. Transações por meio
    fig, ax = plt.subplots(figsize=(11, 5))
    for serie in payload["trimestral"]["series"]:
        ax.plot(tri_labels, serie["qtd"], marker="o", markersize=3,
                linewidth=2, color=serie["cor"], label=serie["nome"])
    ax.set_xticks(range(0, len(tri_labels), 2))
    ax.set_xticklabels([tri_labels[i] for i in range(0, len(tri_labels), 2)])
    estilo(ax, "Transações por meio de pagamento (bilhões por trimestre)", "bilhões de transações")
    ax.legend(frameon=False, ncol=3, fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS, "transacoes_por_meio.png"), dpi=140)
    plt.close(fig)

    # ---------------- resumo no terminal ----------------
    print("trimestres: %s a %s (%d)" % (tri_labels[0], tri_labels[-1], len(tri_labels)))
    print("meses: %s a %s (%d)" % (men_labels[0], men_labels[-1], len(men_labels)))
    print()
    for k in kpis:
        print("KPI  %-46s %-16s %s" % (k["label"], k["valor"], k["detalhe"]))
    print()
    for d in destaques:
        print("DESTAQUE %-52s %s" % (d["titulo"], d["texto"]))
    print()
    print("validacao mensal x trimestral (ultimos):")
    for v in validacao[-4:]:
        print("  ", v)
    print()
    print("participacao Pix nas transacoes:", tri["Pix"]["share_qtd"][-5:])
    print("ticket medio (ultimo tri):", {n: tri[n]["ticket"][-1] for n in FOCO})
    print("qtd (ultimo tri):", {n: tri[n]["qtd"][-1] for n in FOCO})
    print("valor (ultimo tri):", {n: tri[n]["valor"][-1] for n in FOCO})
    print("share valor Pix ultimos:", tri["Pix"]["share_valor"][-3:])


if __name__ == "__main__":
    main()
