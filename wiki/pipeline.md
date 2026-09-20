# NBC Site — Pipeline

Constrói um site estático navegável a partir dos arquivos `.doc` das Normas
Brasileiras de Contabilidade publicadas pelo CFC.

Cada norma vira um único HTML (`site/normas/<slug>/index.html`), com:

- Itens numerados ancorados (`#item-14`)
- Sumário clicável
- Links automáticos entre normas (`NBC TG 38` → link)
- Links intra-norma (`ver item 86` → link)
- Imagens e fluxogramas (via override)
- Metadados (fonte, revisão, data)

O site é 100% estático e independe do pipeline em tempo de execução.

---

## Requisitos

### Sistema

- Python 3.11+
- LibreOffice (`soffice` no PATH)
- Pandoc

Instalação no Debian/Ubuntu:

```bash
sudo apt install python3 python3-pip libreoffice pandoc
```

### Python

```bash
pip install -r requirements.txt
```

`requirements.txt`:

```
requests>=2.31
beautifulsoup4>=4.12
PyYAML>=6.0
```

---

## Estrutura de pastas

```
.
├── pipeline.py              ← o script
├── catalogo.json            ← quais normas existem, status, URL, revisão
├── dicionario.json          ← glossário global (opcional)
├── requirements.txt
│
├── data/
│   ├── raw/                 ← .doc baixados do CFC (versionados)
│   ├── bruto/               ← HTML gerado pelo Pandoc (descartável)
│   ├── assets/              ← imagens que o Pandoc não extrai (versionadas)
│   │   └── nbc-tg-25/
│   │       └── arvore-decisao.svg
│   ├── overrides/           ← regras por norma (versionadas)
│   │   └── nbc-tg-25.yaml
│   └── manifest.json        ← hashes de tudo (gerado)
│
└── site/                    ← o que vai pro GitHub Pages
    ├── index.html
    ├── css/
    ├── js/
    ├── indice-busca.json
    └── normas/
        └── nbc-tg-25/
            ├── index.html
            └── media/
```

**Regra de ouro:** você edita **só** `data/overrides/*.yaml`, `catalogo.json`
e `dicionario.json`. Todo o resto é gerado. Se um dia editar um `index.html`
na mão, algo deu errado.

---

## Comandos

### `fetch`

Baixa o `.doc` de cada norma a partir do `url_fonte` no `catalogo.json`.
Registra o SHA-256 em `manifest.json`.

- **Se o hash bater:** não faz nada.
- **Se o arquivo remoto mudou:** avisa e aborta. Você decide se aceita.

```bash
python pipeline.py fetch nbc-tg-25
```

### `convert`

Converte `.doc` → `.docx` (LibreOffice) → HTML bruto (Pandoc).
Saída: `data/bruto/<slug>.html` + `data/bruto/<slug>.media/`.

Não aplica overrides. É o material cru que você vai inspecionar.

```bash
python pipeline.py convert nbc-tg-25
```

### `build`

Aplica o override e as transformações automáticas, gerando o HTML final em
`site/normas/<slug>/index.html`.

Ordem das operações:

1. Normaliza caminhos de imagem
2. Linka o sumário
3. Aplica âncoras (`ancoras:` no override)
4. Aplica regex (`rules:` no override)
5. Copia imagens (Pandoc + `data/assets/`)
6. Gera ids em headings
7. Ancora itens numerados (`#item-N`)
8. Restaura números perdidos em itens alterados
9. Linka referências cruzadas e intra-norma
10. Injeta cabeçalho com metadados
11. Salva

```bash
python pipeline.py build nbc-tg-25
python pipeline.py build -y nbc-tg-25   # sem perguntar sobre órfãos
python pipeline.py build                # todas as convertidas
```

### `verify`

Confere se o `index.html` gerado bate com o hash registrado no `manifest.json`.
Útil pra detectar edições manuais acidentais.

```bash
python pipeline.py verify nbc-tg-25
```

### `report`

Imprime:

- Quantas normas convertidas, quantas pendentes
- Ranking das normas mais referenciadas (útil pra decidir qual converter em seguida)

```bash
python pipeline.py report
```

---

## Fluxo típico (primeira vez numa norma)

```bash
# 1. Adicionar a norma ao catalogo.json com status="convertida"

# 2. Baixar o .doc
python pipeline.py fetch nbc-tg-25

# 3. Converter pra HTML bruto
python pipeline.py convert nbc-tg-25

# 4. Olhar o que saiu (antes do override)
less data/bruto/nbc-tg-25.html

# 5. Escrever o override em data/overrides/nbc-tg-25.yaml
#    (ver seção abaixo)

# 6. Extrair imagens que o Pandoc não pega (fluxogramas, diagramas)
#    Salvar em data/assets/nbc-tg-25/ e referenciar no override

# 7. Gerar o HTML final
python pipeline.py build nbc-tg-25

# 8. Servir local
python -m http.server 8000 --directory site
# abrir http://localhost:8000/normas/nbc-tg-25/
```

---

## O override

Arquivo em `data/overrides/<slug>.yaml`. Tem quatro seções opcionais:

### `rules` — substituições por regex

Cada regra tem `name` (só pra log), `find`, `replace` e `flags` opcionais
(`multiline`, `ignorecase`, `dotall`).

```yaml
rules:
  - name: "remove cabeçalho fantasma"
    find: "^[¡¢£¤¥...]{40,}$"
    replace: ""
    flags: [multiline]

  - name: "troca bloco quebrado por SVG"
    find: |
      <p>Início</p>.*?<p>Não fazer nada</p>
    replace: |
      <figure>
        <img src="media/arvore-decisao.svg" alt="...">
      </figure>
    flags: [dotall]
```

Se `find` não casar, o pipeline avisa no log (`0 substituições`). Nada quebra.

### `ancoras` — injeta ids por texto (sem regex)

Útil pra dar `id` a seções que não têm número de item (Objetivo, Apêndices).

```yaml
ancoras:
  - id: "apendice-a"
    antes_de: "Apêndice A"
  - id: "apendice-b"
    antes_de: "Árvore de decisão"
    tag: "h2"    # opcional: restringe a um tipo de tag
```

O pipeline procura a primeira tag cujo texto **contém** o valor de `antes_de`
(case-insensitive), ignora o que está dentro do sumário e dentro de `<a>`, e
injeta o `id`. Se o id já existir, não faz nada (idempotente).

### `sumario` — mapeamento de entradas sem número

Entradas do sumário que **não têm número de item** e por isso não linkam
automaticamente.

```yaml
sumario:
  ids_manuais:
    "OBJETIVO": "objetivo"
    "APÊNDICE A": "apendice-a"
    "Apêndice B": "apendice-b"
```

Match por substring, case-insensitive. Se uma entrada do sumário não linkar
e não estiver mapeada, o log avisa: `⚠  sem link: <título>`.

### Imagens manuais

Não é uma seção do YAML, é uma convenção de pastas:

1. Extrair a imagem do `.doc` pelo LibreOffice (exportar como PNG ou SVG)
2. Salvar em `data/assets/<slug>/nome-descritivo.svg`
3. Referenciar no `rules` com `<img src="media/nome-descritivo.svg">`

O pipeline copia automaticamente pra `site/normas/<slug>/media/`.

**Importante:** o arquivo precisa estar em `data/assets/<slug>/`. Se estiver
só em `site/normas/<slug>/media/`, o pipeline detecta como órfão e pergunta
se quer apagar.

---

## catálogo

`catalogo.json` lista todas as normas conhecidas. Você edita à mão.

```json
{
  "nbc-tg-25": {
    "titulo": "Provisões, Passivos Contingentes e Ativos Contingentes",
    "arquivo_original": "NBCTG25(R2).doc",
    "url_fonte": "https://www1.cfc.org.br/sisweb/SRE/docs/NBCTG25(R2).doc",
    "revisao": "R2",
    "data_publicacao": "2017-11-24",
    "status": "convertida"
  },
  "nbc-tg-38": {
    "titulo": "Instrumentos Financeiros",
    "url_fonte": "",
    "status": "pendente"
  }
}
```

- `status: "convertida"` → o pipeline processa nos comandos sem slug
- `status: "pendente"` → ignorado, mas usado no relatório de links quebrados

---

## Acessibilidade

O site final é construído com isso em mente:

- **HTML semântico** (`<nav>`, `<header>`, `<figure>`, `<figcaption>`)
- **Números de item como texto literal** (não dependem de JS)
- **`alt` obrigatório** em imagens inseridas por override
- **Links `#item-N` funcionam sem JavaScript**
- **Ordem de leitura linear** — o HTML é uma página só por norma, sem seções carregadas dinamicamente
- **Funciona em leitor de tela** sem depender de CSS ou JS

Toda decisão de "isso vai no pipeline ou no site" segue essa diretriz:
**se é conteúdo normativo, o pipeline resolve. Se é visual, o CSS resolve.**

---

## Reprodutibilidade

Cada arquivo do projeto tem hash registrado em `data/manifest.json`:

- `.doc` de origem (`raw/<slug>`)
- HTML bruto (`bruto/<slug>`)
- HTML final (`site/<slug>`)

Se algo mudar sem ser pelo pipeline, `verify` detecta.

A ideia é que, com os mesmos inputs (`.doc` + override + código) você obtenha
byte a byte o mesmo HTML final. Se o CFC republicar uma norma, `fetch` avisa e
você decide se reaplica.

**Recomendação:** commitar no git o `.doc` baixado, o override, o HTML final e
o `manifest.json`. Assim o site continua funcionando mesmo se o CFC sair do ar.

---

## Troubleshooting

**`0 substituições (não casou)` no log de `rules`**
A regex não encontrou o trecho no HTML bruto. Abre `data/bruto/<slug>.html`,
busca o texto, e ajusta o `find`. Frequentemente falta um `&nbsp;` ou uma tag
a mais.

**`⚠  sem link: <título>` no log do sumário**
Entrada do sumário sem número de item e sem mapeamento em `sumario.ids_manuais`.
Adiciona o par `"<título>": "<id>"` e cria uma âncora pra esse id com `ancoras:`.

**`⚠  arquivos em ... não serão regenerados`**
Arquivos em `site/normas/<slug>/media/` que não vêm nem do Pandoc nem de
`data/assets/`. Provavelmente você salvou uma imagem direto em `media/` em vez
de `data/assets/<slug>/`. Move e roda de novo.

**`hash mudou!` no `fetch`**
O CFC republicou o arquivo. Revise a diferença antes de aceitar. Se for
alteração editorial, atualize o `.doc` local e rode `convert` e `build` de novo.

**Pandoc gera `<ol>` em vez de `<p>N.`**
O Pandoc às vezes trata itens numerados como lista HTML. Isso faz o número
desaparecer do texto. Verifique se os itens aparecem como `<p id="item-N">N. ...`
no HTML final. Se não aparecerem, precisaremos adicionar um passo de "achatar
listas" ao pipeline.

---

## O que ainda não funciona

- Sub-itens (`85(b)`, `72(i)`) não recebem anchor próprio — linkam só pro item pai
- Não há validação de links `#item-N` quebrados no HTML final
- Sem CSS e JS — o site é servido em HTML cru
- Sem página de fallback pra normas não convertidas