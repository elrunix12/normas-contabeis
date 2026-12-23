```markdown
# 03 — Estrutura

Este arquivo descreve a organização dos diretórios e arquivos do
repositório. A distinção fundamental é entre arquivos editados
manualmente e arquivos gerados pelo pipeline.

## Visão geral

```
.
├── index.html              página inicial (manual)
├── sobre.html              página Sobre (manual)
├── faq.html                página FAQ (manual)
├── busca.html              página de busca (manual)
├── wiki.html               wiki com a documentação (manual)
├── catalogo.json           catálogo de normas (manual)
├── requirements.txt        dependências Python (manual)
├── pipeline.py             o script de build (manual)
├── Containerfile           receita da imagem de reprodutibilidade (manual)
├── podman-pipeline.sh      wrapper que executa o pipeline em container (manual)
│
├── data/                   entradas do pipeline
│   ├── raw/                .doc baixados do CFC (não versionado)
│   ├── overrides/          regras por norma (manual)
│   ├── assets/             imagens manuais, por norma (manual)
│   ├── layout/             parciais de layout (manual)
│   │   ├── header.html
│   │   └── footer.html
│   ├── bruto/              HTML cru do Pandoc (descartável)
│   └── manifest.json       hashes de verificação (gerado)
│
├── site/                   saída do pipeline + assets manuais
│   ├── normas/             uma pasta por norma (gerado)
│   │   ├── <slug>/
│   │   │   ├── index.html
│   │   │   └── media/
│   │   ├── pendente.html
│   │   └── todas.html
│   ├── css/                folhas de estilo (manual)
│   ├── js/                 scripts do site (manual)
│   ├── img/                ícones e imagens (manual)
│   ├── indice-busca.json   índice consumido pela busca (gerado)
│   └── dicionario.json     glossário (manual)
│
├── docs/                   este manual
│   └── pipeline/
│
└── venv/                   ambiente virtual Python (não versionado)
```

## Arquivos de conteúdo editados manualmente

São mantidos à mão:

**Páginas estáticas da raiz:**

- `index.html` — página inicial do site. Fica na raiz porque o GitHub
  Pages a serve nesse endereço. Os links internos devem apontar para
  `site/normas/...`, e não para `normas/...`.
- `sobre.html` — página Sobre.
- `faq.html` — página de perguntas frequentes.
- `busca.html` — página de busca. Consome `site/indice-busca.json` e
  referencia `site/js/busca.js`.
- `wiki.html` — página da wiki. Renderiza os documentos de
  `docs/pipeline/` e o `README.md`, com busca por substring.

**Catálogo e glossário:**

- `catalogo.json` — a lista de normas conhecidas pelo pipeline. Cada
  norma é uma chave, com metadados como título, revisão, URL de origem
  e status. Descrito em [04-catalogo.md](04-catalogo.md).
- `site/dicionario.json` — o glossário global. Lista de termos com
  definição, exemplo e norma de origem. Consumido pelo site para gerar
  as janelas de definição ao passar o mouse sobre os termos. Fica em
  `site/` porque é onde o site o consome.

**Assets do site:**

- `site/css/` — a folha de estilo.
- `site/js/` — os scripts do cliente (`tema.js`, `navegacao.js`,
  `projetor.js`, `busca.js`).
- `site/img/` — ícones e imagens do site.

**Conteúdo por norma:**

- `data/overrides/` — um arquivo YAML por norma, com as regras de
  correção. A ausência de um arquivo de override para uma norma não é
  erro: o pipeline processa a norma apenas com as transformações
  automáticas. Descrito em [05-override.md](05-override.md).
- `data/assets/` — imagens que o pipeline não extrai do `.doc`, como
  fluxogramas. Cada norma tem sua subpasta, nomeada com o slug. Os
  arquivos dessa pasta são copiados para `site/normas/<slug>/media/`
  durante a build.

**Parciais de layout:**

- `data/layout/header.html` — cabeçalho comum a todas as páginas
  geradas. Contém o `{{BASE}}` como placeholder de caminho relativo.
- `data/layout/footer.html` — rodapé comum a todas as páginas geradas.

**Código, configuração e documentação:**

- `pipeline.py` — o script de build.
- `requirements.txt` — dependências Python.
- `Containerfile` — receita da imagem de reprodutibilidade: base
  Debian 13.8-slim com digest fixo, versões pinadas de LibreOffice e
  Pandoc, venv em `/opt/venv` com as bibliotecas de
  `requirements.txt`. Ver [09-reprodutibilidade.md](09-reprodutibilidade.md),
  seção "Reprodutibilidade em container".
- `podman-pipeline.sh` — wrapper que constrói a imagem (se
  necessário) e executa o pipeline dentro dela. Aceita os mesmos
  subcomandos e argumentos que o `pipeline.py`.
- `docs/` — este manual.
- `README.md` — apresentação do repositório.

## Arquivos e diretórios gerados

Podem ser apagados sem perda de trabalho, desde que os arquivos de
entrada estejam preservados.

- `data/raw/` — os `.doc` baixados do CFC, com o nome original do
  arquivo publicado (ex: `NBCTG25(R2).doc`). Fonte primária da
  conversão. Não versionados no git por questão de tamanho. Gerados
  por `fetch`.
- `data/bruto/` — HTML produzido pelo Pandoc, antes das correções e
  transformações. Útil para inspecionar o que a conversão produziu
  antes dos overrides. Pode ser apagado a qualquer momento; o comando
  `convert` regenera.
- `data/manifest.json` — hashes SHA-256 dos arquivos de entrada e de
  saída. Usado por `fetch` e `verify`. Regravado a cada execução.
- `site/normas/` — o conteúdo publicado das normas. Cada norma tem
  uma pasta própria com `index.html` e `media/`. A build também gera
  `site/normas/pendente.html` e `site/normas/todas.html`.
- `site/indice-busca.json` — índice consumido por `busca.html`.
  Regerado ao fim de cada `build`, agregando as normas cujo
  `index.html` existe em `site/normas/`.

A build regenera tudo o que está dentro de `site/normas/` e o
`site/indice-busca.json`. Fora isso, `site/` tem os assets manuais
(`css/`, `js/`, `img/`) e o `dicionario.json`, que não são
regenerados.

## `venv/`

Ambiente virtual Python do host. Não faz parte do repositório — deve
ser adicionado ao `.gitignore`. Contém as bibliotecas instaladas via
`pip`. Pode ser apagado e recriado a qualquer momento seguindo o
procedimento descrito em [02-instalacao.md](02-instalacao.md).

Quando o pipeline roda em container (via `podman-pipeline.sh`), o
`venv/` do host é montado em `/work/venv` mas **não é usado** — o
container tem o seu próprio venv em `/opt/venv`. Você pode apagar o
`venv/` do host se só for usar o container.

## Regra de ouro

Edita-se manualmente apenas o que está listado em "Arquivos de
conteúdo editados manualmente". Todo o resto é gerado pelo pipeline.

Se um arquivo dentro de `data/raw/`, `data/bruto/` ou
`site/normas/` apresentar problema, a correção não deve ser feita no
arquivo. Ela deve ser feita no override correspondente, ou no
pipeline, dependendo do caso. A edição direta é desfeita na execução
seguinte.

Exceção parcial: nas páginas estáticas da raiz (`index.html`,
`sobre.html`, `faq.html`, `busca.html`, `wiki.html`), os blocos
`<header class="site-header">` e `<footer class="site-footer">` são
**sincronizados** pelo `build` a partir de `data/layout/header.html`
e `data/layout/footer.html` (com `{{BASE}}` → `./`). O resto de cada
página (conteúdo do `<main>`, título, scripts específicos) continua
manual.