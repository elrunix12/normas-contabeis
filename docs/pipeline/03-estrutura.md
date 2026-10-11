# 03 — Estrutura

Este arquivo descreve a organização dos diretórios e arquivos do
repositório. A distinção fundamental é entre arquivos editados
manualmente e arquivos gerados pelo pipeline.

## Visão geral

```
.
├── index.html              página inicial (editada à mão)
├── catalogo.json           catálogo de normas (editado à mão)
├── requirements.txt        dependências Python
├── pipeline.py             o script de build
│
├── data/                   entradas do pipeline
│   ├── raw/                .doc baixados do CFC (não versionado)
│   ├── overrides/          regras por norma
│   ├── assets/             imagens manuais, por norma
│   ├── bruto/              HTML cru do Pandoc (descartável)
│   └── manifest.json       hashes de verificação
│
├── site/                   saída do pipeline
│   ├── normas/             uma pasta por norma
│   ├── css/                folhas de estilo
│   ├── js/                 scripts do site
│   ├── indice-busca.json   índice consumido pela busca
│   └── dicionario.json     glossário (editado à mão)
│
├── docs/                   este manual
│   └── pipeline/
│
└── venv/                   ambiente virtual Python (não versionado)
```

## Arquivos editados manualmente

Cinco arquivos ou diretórios são mantidos à mão.

`index.html` — a página inicial do site. Fica na raiz do repositório,
porque o GitHub Pages a serve nesse endereço. Não é gerada pelo
pipeline. Quando você editar essa página, lembre-se de que os links
internos devem apontar para `site/normas/...`, e não para
`normas/...`, já que o conteúdo do site está dentro de `site/`.

`catalogo.json` — a lista de normas conhecidas pelo pipeline. Cada
norma é uma chave, com metadados como título, revisão, URL de origem
e status. Descrito em detalhe no arquivo
[04-catalogo.md](04-catalogo.md).

`site/dicionario.json` — o glossário global. Uma lista de termos com
definição, exemplo e norma de origem. Consumido pelo site para gerar
as janelas de definição ao passar o mouse sobre os termos. Fica em
`site/` porque é onde o site o consome. É a única exceção à regra de
não editar arquivos dentro de `site/`.

`data/overrides/` — um arquivo YAML por norma, com as regras de
correção. A ausência de um arquivo de override para uma norma não é
erro: o pipeline processa a norma apenas com as transformações
automáticas. Descrito em detalhe no arquivo
[05-override.md](05-override.md).

`data/assets/` — imagens que o pipeline não extrai do `.doc`, como
fluxogramas. Cada norma tem sua subpasta, nomeada com o slug. Os
arquivos dessa pasta são copiados para `site/normas/<slug>/media/`
durante a build.

## Diretórios gerados

Três diretórios são gerados pelo pipeline. Podem ser apagados sem
perda de trabalho, desde que os arquivos de entrada estejam
preservados.

`data/raw/` — os `.doc` baixados do CFC, com o nome original do
arquivo publicado. Por exemplo: `NBCTG25(R2).doc`. São a fonte
primária da conversão. Não são versionados no git por questão de
tamanho.

`data/bruto/` — o HTML produzido pelo Pandoc, antes das correções e
transformações. Útil para inspecionar o que a conversão produziu antes
dos overrides. Pode ser apagado a qualquer momento; o comando
`convert` regenera.

`site/` — o conteúdo publicado. Cada norma tem uma pasta própria
dentro de `site/normas/`. A build regenera os arquivos desta pasta,
com uma exceção: `site/dicionario.json` é editado à mão e não é
regenerado. Edições manuais em qualquer outro arquivo dentro de
`site/` são perdidas na próxima execução.

## `data/manifest.json`

Arquivo gerado e atualizado pelo pipeline. Contém os hashes SHA-256
dos arquivos de entrada e de saída. Usado pelos comandos `fetch` e
`verify` para verificar integridade e reprodutibilidade.

Não edite este arquivo manualmente. Ele é regravado a cada execução.

## `venv/`

Ambiente virtual Python. Não faz parte do repositório — deve ser
adicionado ao `.gitignore`. Contém as bibliotecas instaladas via
`pip`. Pode ser apagado e recriado a qualquer momento seguindo o
procedimento descrito em [02-instalacao.md](02-instalacao.md).

## Regra de ouro

A única coisa que se edita são os cinco itens da seção "Arquivos
editados manualmente". Todo o restante é gerado pelo pipeline.

Se um arquivo dentro de `data/raw/`, `data/bruto/` ou `site/`
apresentar problema, a correção não deve ser feita no arquivo. Ela
deve ser feita no override correspondente, ou no pipeline, dependendo
do caso. A edição direta é desfeita na execução seguinte.

A exceção é o `site/dicionario.json`, que é mantido à mão dentro de
`site/` por ser consumido apenas pelo site.