# Checagem visual do dashboard

`visual_check.py` abre o `index.html` no Chrome headless em várias larguras e
aponta erro de layout antes de publicar: rolagem lateral, elemento vazando da
tela, texto cortado, rótulo de eixo sobreposto ou maior que a área do gráfico,
canvas estreito demais e texto abaixo de 10 px.

```bash
python3 tools/visual_check.py
python3 tools/visual_check.py --widths 360,390,768,1280,1440
python3 tools/visual_check.py --screenshots out/visual
python3 tools/visual_check.py --url https://usuario.github.io/repo/
python3 tools/visual_check.py --json --strict
```

Sai com código 1 quando encontra erro, então serve de portão em pipeline. Sem
dependência de Python: usa o Chrome ou Chromium já instalado (ou `--chrome
/caminho/do/chrome`). O print de cada largura, quando pedido, fica em
`out/visual/largura-<px>.png`.

O script é o mesmo nos quatro projetos do perfil. Se mudar aqui, copie para os
outros para eles continuarem checando as mesmas coisas.
