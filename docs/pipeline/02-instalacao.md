# 02 — Instalação

Este arquivo descreve os pré-requisitos e o procedimento de instalação
do pipeline.

## Requisitos

O pipeline depende de três programas externos e de um conjunto de
bibliotecas Python.

**Programas externos:**

- Python 3.11 ou superior
- LibreOffice, com o executável `soffice` disponível no `PATH`
- Pandoc

**Bibliotecas Python:**

- `requests` — download dos arquivos `.doc`
- `beautifulsoup4` — manipulação de HTML
- `PyYAML` — leitura dos arquivos de override

As versões mínimas estão em `requirements.txt`.

Os programas externos só são necessários para os comandos que os
invocam:

- `fetch` — só `requests` (biblioteca Python). Não precisa de
  LibreOffice nem de Pandoc.
- `convert` — precisa de `soffice` e `pandoc` no `PATH`.
- `build` — não precisa de `soffice` nem de `pandoc`. Se
  `data/bruto/<slug>.html` já existe, o `build` roda só com as
  bibliotecas Python.
- `verify` e `report` — só leem arquivos. Nenhum programa externo.

## Instalação dos programas externos

Em distribuições derivadas do Debian, como Ubuntu:

```bash
sudo apt install python3 python3-pip python3-venv libreoffice pandoc
```

A instalação do LibreOffice é grande e demora alguns minutos. O Pandoc
é bem menor.

## Ambiente virtual Python

Recomenda-se criar um ambiente virtual no diretório do projeto para
isolar as dependências.

```bash
cd /caminho/do/projeto
python3 -m venv venv
source venv/bin/activate
```

A partir desse ponto, o prompt exibe o nome do ambiente virtual como
prefixo. Todos os comandos `python` e `pip` executados nesse terminal
usam a versão isolada.

Para sair do ambiente virtual, use `deactivate`. Para reativá-lo numa
nova sessão de terminal, execute novamente o comando `source`.

### Nota sobre distros imutáveis

Em distribuições imutáveis (Silverblue, Kinoite, Bazzite) ou dentro de
distrobox, `python3 -m venv` pode gerar um venv **sem `pip`**
(`ensurepip` indisponível) — nesse caso `pip install` falha com
`No module named pip`.

## Instalação das bibliotecas Python

Com o ambiente virtual ativo:

```bash
pip install -r requirements.txt
```

O `requirements.txt` na raiz do projeto contém:

```
requests>=2.31
beautifulsoup4>=4.12
PyYAML>=6.0
```

## Verificação

Confirme que os três programas externos estão no `PATH`:

```bash
which soffice
which pandoc
python --version
```

A saída esperada é o caminho completo de cada executável e a versão do
Python. Se `which soffice` ou `which pandoc` não retornar nada, o
programa não está instalado ou não está no `PATH`. Nesse caso,
`convert` falha com mensagem clara; os outros comandos não são
afetados (`build` continua funcionando se `data/bruto/` já existe).

Para conferir que as bibliotecas Python foram instaladas:

```bash
python -c "import requests, bs4, yaml; print('ok')"
```

A saída deve ser `ok`.

## Estrutura de arquivos esperada

Após a instalação, o repositório contém:

```
pipeline.py
catalogo.json
index.html
sobre.html
faq.html
busca.html
requirements.txt
data/
docs/
site/
venv/
```

Nem todos os diretórios precisam existir de imediato. `data/` e
`site/` são criados pelo pipeline conforme necessário. `docs/`
contém este manual.

Dentro de `data/`, o pipeline espera (ou cria):

- `data/raw/` — os `.doc` originais, criados por `fetch`.
- `data/bruto/` — HTML bruto do Pandoc, criado por `convert`.
- `data/overrides/` — regras de correção por norma (manual).
- `data/assets/` — imagens manuais por norma (manual).
- `data/layout/` — parciais de layout: `header.html` e `footer.html`
  (manual). Usados pelo pipeline em todas as páginas geradas.
- `data/manifest.json` — hashes para verificação (gerado).

Dentro de `site/`, o pipeline gera (mas não versiona):

- `site/normas/<slug>/index.html` e `site/normas/<slug>/media/`.
- `site/normas/pendente.html` e `site/normas/todas.html`.
- `site/indice-busca.json`.

E também ficam em `site/` (manuais, não gerados pelo pipeline):

- `site/css/`, `site/js/`, `site/img/`.
- `site/dicionario.json`.

## Observação sobre versões

O pipeline foi desenvolvido e testado com:

- Python 3.13
- LibreOffice 26.x
- Pandoc 3.x
- BeautifulSoup 4.15
- PyYAML 6.x
- requests 2.x

Versões muito antigas do Pandoc podem gerar HTML com diferenças
estruturais que quebram as expressões regulares do pipeline. Se a
conversão produzir resultados inesperados, verifique a versão do
Pandoc com `pandoc --version` antes de investigar outras causas.