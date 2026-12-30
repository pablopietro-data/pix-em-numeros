# Pix em Números

**O uso do Pix desde a criação, comparado com cartão de crédito, cartão de débito, boleto e TED — só com dados abertos do Banco Central do Brasil.**

Dashboard: **https://pablopietro-data.github.io/pix-em-numeros/** (ou [abra o index.html](index.html) localmente)

![Participação nas transações](charts/participacao_transacoes.png)

## O que este projeto responde

- Como o volume de Pix evoluiu mês a mês desde novembro de 2020?
- Em que trimestre o Pix passou boleto, cartão de débito e cartão de crédito?
- Quanto do valor movimentado no país passa pelo Pix, e quanto passa pelos cartões?
- Por que o ticket médio do Pix é quase 3 vezes o do cartão de crédito?
- Qual é o peso de cada meio de pagamento hoje, em quantidade e em valor?

## Principais números (2026Q3, último trimestre fechado)

| Meio de pagamento | Transações | Valor movimentado | Ticket médio | Participação nas transações |
| --- | --- | --- | --- | --- |
| Pix | 23,98 bi | R$ 11,35 tri | R$ 473,16 | 56,9% |
| Cartão de crédito | 5,99 bi | R$ 838 bi | R$ 139,87 | 14,2% |
| Cartão de débito | 4,09 bi | R$ 234 bi | R$ 57,05 | 9,7% |
| Boleto | 1,38 bi | R$ 2,48 tri | R$ 1.795,64 | 3,3% |
| TED | 0,20 bi | R$ 12,09 tri | R$ 61.286,81 | 0,5% |

Outros marcos da série:

| Métrica | Valor |
| --- | --- |
| Pix no último mês fechado (nov/2026) | 8,02 bi de transações · R$ 3,86 tri |
| Maior mês da série | out/2026 — 8,12 bi de transações |
| Crescimento desde o lançamento | 136 vezes (2020Q4 → 2026Q3) |
| Primeiro mês com mais de 1 bi de Pix | setembro de 2021 |
| Primeiro trimestre acima de R$ 1 tri | 2021Q2 |
| Pix supera boleto em quantidade | 2021Q2 |
| Pix supera cartão de crédito em quantidade | 2021Q4 |
| Ticket médio do Pix | R$ 850,68 (2020Q4) → R$ 473,16 (2026Q3) |

## O que tem aqui

```
.
├── data/
│   ├── raw/                     # JSON original baixado da API do BCB (+ metadados da coleta)
│   └── processed/               # tabelas tratadas: mensal, trimestral e participação
├── src/
│   ├── fetch.py                 # baixa os dados abertos do BCB
│   ├── analysis.py              # limpeza, métricas, gráficos, data.json e dashboard
│   └── dashboard_template.html  # template do dashboard (o script injeta os números)
├── charts/                      # gráficos em PNG gerados pelo script
├── docs/data.json               # os números do dashboard em JSON
├── assets/chart.umd.min.js      # Chart.js local, sem depender de CDN
└── index.html                   # dashboard (autocontido, abre no navegador)
```

## Como rodar

```bash
pip install pandas matplotlib
python src/fetch.py      # baixa os dados brutos do BCB para data/raw/
python src/analysis.py   # recalcula tabelas, gráficos, docs/data.json e index.html
```

O `fetch.py` guarda o JSON original exatamente como o BCB devolveu, junto com a URL, a data da
coleta e as unidades. O `analysis.py` lê esse bruto, gera os CSVs em `data/processed/`, os PNGs em
`charts/`, o `docs/data.json` e reescreve o `index.html` com os números atualizados.

## Fonte dos dados

Banco Central do Brasil, conjunto **Estatísticas de Meios de Pagamentos**, do Portal Brasileiro de
Dados Abertos, servido pela API Olinda (`MPV_DadosAbertos`, versão 1):

- `MeiosdePagamentosMensalDA` — Pix, TED, boleto, cheque, DOC e TEC (mensal).
- `MeiosdePagamentosTrimestralDA` — todos os meios, incluindo cartões de crédito, débito e pré-pago (trimestral).

Os arquivos brutos ficam versionados em `data/raw/`, para a análise ser reproduzível sem depender
da rede no momento da leitura.

Unidades publicadas pelo BCB: quantidade em **milhares de transações**, valor em **R$ milhões**.
Na exibição, o projeto converte para **bilhões de transações** e **R$ trilhões**, sempre a partir do
número original.

## Decisões de análise

- **Granularidade.** Pix, TED, boleto, cheque, DOC e TEC têm divulgação mensal; cartões têm
  divulgação trimestral. Nenhum número mensal é comparado com cartão: toda comparação que envolve
  cartão é feita em base trimestral, e a página diz isso onde aparece.
- **Trimestre do Pix = soma dos três meses.** O BCB publica a série trimestral do Pix fechada, e o
  script confere essa soma contra os meses a cada execução. A diferença é zero (arredondamento de
  centavos), e o resultado da conferência aparece no dashboard.
- **Participação** é o percentual sobre o total de transações de todos os meios monitorados pelo
  BCB naquele trimestre, não sobre um subconjunto escolhido a dedo.
- **Ticket médio** é valor total dividido pela quantidade de transações no mesmo trimestre. Não é
  média de tickets: é o valor médio por transação.
- **Escala logarítmica** nos gráficos de valor e de ticket médio, porque a TED movimenta cerca de
  R$ 12 trilhões por trimestre e achata as demais linhas numa escala linear. A escala está indicada
  no gráfico.
- **Novembro de 2020 é um mês parcial**, porque o Pix entrou em operação no dia 16.
- **Sem projeção, sem interpolação e sem ajuste sazonal.** O que não foi publicado não aparece.

## O que dá para ler nos números

- O Pix passou da metade das transações dos meios monitorados no 1º trimestre de 2025 (51,2%) e
  chegou a 56,9% em 2026Q3.
- Em quantidade de transações o Pix é 2,4 vezes os cartões de crédito e débito somados; em valor,
  os cartões ainda concentram o consumo do varejo, com ticket médio de R$ 140 no crédito e R$ 57 no
  débito.
- O ticket médio do Pix caiu 44% desde o lançamento: o instrumento deixou de ser usado só para
  valores altos e passou a cobrir pagamentos pequenos do dia a dia.
- Boleto e TED seguem relevantes em valor, não em volume: ticket médio de R$ 1.796 e R$ 61.287,
  contra R$ 473 do Pix.

---

## Checagem visual antes de publicar

Dashboard quebrado no celular passa despercebido: rótulo de eixo amontoado, tabela que estoura a tela, texto cortado. O repositório tem um validador que renderiza o `index.html` no Chrome em várias larguras e falha quando encontra esse tipo de erro.

```bash
python3 tools/visual_check.py
python3 tools/visual_check.py --widths 360,390,768,1280,1440 --screenshots out/visual
python3 tools/visual_check.py --url https://pablopietro-data.github.io/pix-em-numeros/
```

Ele acusa rolagem lateral, elemento vazando da viewport, texto cortado, rótulo de eixo sobreposto ou maior que a área do gráfico, canvas estreito demais e texto abaixo de 10 px. Sai com código 1 quando encontra erro, então serve de portão em pipeline, e roda no GitHub Actions a cada push (`.github/workflows/visual-check.yml`).

---

Feito por **Pablo Pietro** · [LinkedIn](https://www.linkedin.com/in/pablo-pietro-pcd/)
