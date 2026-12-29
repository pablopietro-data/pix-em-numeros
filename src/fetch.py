#!/usr/bin/env python3
"""
Baixa os dados abertos do Banco Central do Brasil usados neste projeto e
versiona o arquivo bruto em data/raw/.

Fonte: API Olinda / conjunto "Estatísticas de Meios de Pagamentos" (MPV)
https://dadosabertos.bcb.gov.br/dataset/estatisticas-meios-pagamentos
https://olinda.bcb.gov.br/olinda/servico/MPV_DadosAbertos/versao/v1/odata/

- MeiosdePagamentosTrimestralDA: cartões (crédito, débito, pré-pago), Pix, TED,
  boleto, cheque, DOC, TEC, transferências intrabancárias, convênios, débito
  direto e saques. Periodicidade trimestral.
- MeiosdePagamentosMensalDA: Pix, TED, boleto, cheque, DOC e TEC.
  Periodicidade mensal. Cartões não entram nessa visão.

Unidades publicadas pelo BCB: quantidades em milhares de transações,
valores em R$ milhões.
"""
import json
import os
import time
import urllib.request
from datetime import datetime, timezone

BASE = "https://olinda.bcb.gov.br/olinda/servico/MPV_DadosAbertos/versao/v1/odata"
TRIM_URL = BASE + "/MeiosdePagamentosTrimestralDA(trimestre=@trimestre)?@trimestre='{q}'&$format=json"
MENSAL_URL = BASE + "/MeiosdePagamentosMensalDA(AnoMes=@AnoMes)?@AnoMes='{m}'&$format=json"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")

# Primeiro trimestre com Pix: o Pix entrou em produção em 16/11/2020,
# então pedimos a série a partir de 2020Q1 para ter a base de comparação.
TRIM_START = "20201"
MENSAL_START = "202011"


def get(url, tries=5):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "pix-em-numeros/1.0 (projeto de analise de dados)"}
            )
            with urllib.request.urlopen(req, timeout=120) as r:
                body = r.read().decode("utf-8")
                if r.status != 200:
                    raise RuntimeError("HTTP %s" % r.status)
                return json.loads(body)
        except Exception as exc:  # noqa: BLE001 - rede do BCB oscila, tentamos de novo
            last = exc
            print("  tentativa %d falhou: %s" % (i + 1, exc))
            time.sleep(4)
    raise SystemExit("Falha ao baixar %s: %s" % (url, last))


def save(name, payload, url, rows):
    os.makedirs(RAW, exist_ok=True)
    path = os.path.join(RAW, name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)
    meta = {
        "arquivo": name,
        "url": url,
        "fonte": "Banco Central do Brasil - API Olinda (MPV_DadosAbertos v1)",
        "coletado_em_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "registros": rows,
        "unidades": {
            "quantidade": "milhares de transacoes",
            "valor": "R$ milhoes",
        },
    }
    with open(os.path.join(RAW, name.replace(".json", ".meta.json")), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
    print("  salvo %s (%d registros)" % (path, rows))


def main():
    print("Baixando serie trimestral a partir de %s ..." % TRIM_START)
    url = TRIM_URL.format(q=TRIM_START)
    data = get(url)
    rows = data.get("value", [])
    if not rows:
        raise SystemExit("serie trimestral vazia")
    save("mpv_trimestral.json", data, url, len(rows))
    print("  trimestres: %s a %s" % (rows[-1]["datatrimestre"], rows[0]["datatrimestre"]))

    print("Baixando serie mensal a partir de %s ..." % MENSAL_START)
    url = MENSAL_URL.format(m=MENSAL_START)
    data = get(url)
    rows = data.get("value", [])
    if not rows:
        raise SystemExit("serie mensal vazia")
    save("mpv_mensal.json", data, url, len(rows))
    print("  meses: %s a %s" % (rows[-1]["AnoMes"], rows[0]["AnoMes"]))


if __name__ == "__main__":
    main()
