# Normas Brasileiras de Contabilidade — Site e Pipeline

Este repositório contém duas coisas:

- **O site** — apresentação em HTML das Normas Brasileiras de
  Contabilidade (NBCs) publicadas pelo Conselho Federal de
  Contabilidade (CFC). É o que está em `site/` e nas páginas da raiz
  (`index.html`, `sobre.html`, `faq.html`, `busca.html`, `wiki.html`).
- **O pipeline** — o script (`pipeline.py`) que gera **o conteúdo
  normativo** do site a partir dos arquivos `.doc` originais do CFC,
  com correções manuais por norma. O resto do site (páginas estáticas,
  CSS, JS, imagens) é mantido manualmente.

O site é o produto. O pipeline é a ferramenta que constrói a parte
das normas.

## O site

O site apresenta as NBCs em formato HTML navegável. O conteúdo é
obtido dos arquivos `.doc` originais publicados pelo CFC e convertido
pelo pipeline. O texto normativo preserva a redação oficial. O que o
pipeline adiciona são recursos de navegação que os arquivos originais
não oferecem:

- Cada norma em uma página própria, com URL estável.
- Sumário clicável, com links diretos para os itens.
- Âncora em cada item numerado. É possível linkar para um item
  específico de uma norma.
- Links automáticos para outras normas citadas no texto.
- Links internos entre itens, para referências do tipo "ver item 14".
- Índice de busca que cobre o texto de todas as normas convertidas.
- Página de normas ainda não convertidas, com link para o original
  no CFC.
- Página com a lista completa de normas catalogadas.
- Cabeçalho em cada norma com título, revisão, data de publicação e
  fonte.
- Modo projetor (letras maiores, sem header/footer).
- Alternância de tema claro/escuro, com persistência entre visitas.
- Wiki com a documentação do pipeline.

## O pipeline

O pipeline converte os `.doc` do CFC em HTML e **gera o conteúdo
normativo do site** — não o site inteiro. Especificamente:

- `site/normas/<slug>/index.html` + `media/` (uma por norma convertida)
- `site/normas/pendente.html` (a partir do catálogo)
- `site/normas/todas.html` (a partir do catálogo)
- `site/indice-busca.json` (agregado das normas convertidas)

O que o pipeline **não** gera: as páginas estáticas da raiz
(`index.html`, `sobre.html`, `faq.html`, `busca.html`, `wiki.html`) e
os assets do site (`site/css/`, `site/js/`, `site/img/`,
`site/dicionario.json`). Esses arquivos são mantidos manualmente.

Fluxo:

```
[.doc do CFC]
      │
      ▼
[LibreOffice]   .doc → .docx
      │
      ▼
[Pandoc]        .docx → HTML bruto
      │
      ▼
[Pipeline]      overrides + transformações automáticas
      │
      ▼
site/normas/<slug>/index.html
```

As transformações automáticas incluem: limpeza de marcadores de
tradução (Trados), achatamento de listas numeradas em itens
ancoráveis, linkagem de sumário e de referências entre normas,
geração de cabeçalho, cópia de imagens. Correções específicas de uma
norma vão num arquivo YAML de override em
`data/overrides/<slug>.yaml`.

O pipeline é idempotente: rodar duas vezes com os mesmos inputs
produz o mesmo HTML. Os hashes SHA-256 de cada arquivo (entrada e
saída) ficam em `data/manifest.json` e são conferidos pelo comando
`verify`.

## Motivação

Os arquivos publicados pelo CFC são distribuídos em `.doc` e `.pdf`,
formatos voltados para impressão. Neles, não há links entre normas,
não há âncoras por item, e a busca se limita a uma pesquisa textual
por página. Um leitor que precise consultar a NBC TG 25 e, a partir
dela, seguir para a NBC TG 38 citada no texto, precisa abrir outro
arquivo e localizar manualmente a seção referenciada.

Este projeto converte as normas para HTML semântico, preservando o
conteúdo original e adicionando uma camada de navegação.

## Acessibilidade

O conteúdo normativo é projetado para funcionar sem depender de
JavaScript. Os números de item, o sumário e os links internos são
gerados no HTML final. Um leitor de tela lê o conteúdo de forma
linear, sem necessidade de ativar scripts. 

Recursos de conveniência (tema, modo projetor, menu em telas
pequenas, busca) usam JavaScript, mas a ausência de scripts não
impede a leitura do texto das normas.

Mais detalhes sobre as decisões de acessibilidade estão em
[docs/pipeline/01-conceitos.md](docs/pipeline/01-conceitos.md).

## Estrutura do repositório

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

## Como rodar o pipeline

Se você só quer ler o site publicado, não precisa disto — basta
abrir os HTMLs (ou servir `site/` com qualquer servidor estático) ou acessar o site [aqui](https://elrunix12.github.io/normas-contabeis/).
Esta seção é para quem quer regerar **o conteúdo normativo** do
site a partir dos arquivos originais do CFC.

### Requisitos

- Python 3.11 ou superior
- LibreOffice (`soffice` no `PATH`)
- Pandoc

Instalação em distribuições derivadas do Debian:

```bash
sudo apt install python3 python3-pip libreoffice pandoc
```

### Ambiente e dependências

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

> Em distribuições imutáveis (Silverblue, Kinoite, Bazzite) ou dentro
> de distrobox, o venv pode ser criado sem `pip`. Detalhes e
> alternativas em
> [docs/pipeline/02-instalacao.md](docs/pipeline/02-instalacao.md).

### Ciclo básico

```bash
# Baixa os .doc do CFC
python pipeline.py fetch

# Converte para HTML bruto
python pipeline.py convert

# Gera o conteúdo normativo em site/normas/
python pipeline.py build
```

O `build` gera `site/normas/<slug>/index.html` para cada norma
convertida, além de `site/normas/pendente.html`,
`site/normas/todas.html` e `site/indice-busca.json`. As páginas
estáticas da raiz e os assets do site não são tocados pelo `build`.

Para servir o resultado localmente:

```bash
python -m http.server 8000
```

Depois, acessar `http://localhost:8000/`.

## Documentação

O manual completo do pipeline está em
[docs/pipeline/indice.md](docs/pipeline/indice.md). Ele cobre:

- As decisões de projeto que definem como o pipeline funciona.
- Como instalar e operar.
- Como catalogar normas.
- Como escrever overrides para corrigir problemas específicos.
- Referência dos comandos.
- Fluxos de trabalho do dia a dia.
- Troubleshooting.
- Reprodutibilidade e verificação.

A mesma documentação também está disponível como wiki do site, em
`wiki.html`.

## Fonte dos dados

Os arquivos `.doc` usados como entrada são baixados diretamente do
site do CFC, a partir das URLs registradas em `catalogo.json`. O
conteúdo das normas pertence ao Conselho Federal de Contabilidade.
Este projeto apenas converte o formato para HTML, preservando o texto
original.

Os arquivos `.doc` originais **não** são versionados em `data/raw/`
(ver `.gitignore`). Eles podem ser rebaixados a partir das URLs em
`catalogo.json` enquanto o CFC mantiver os arquivos disponíveis. O
hash de cada um fica registrado em `data/manifest.json`, que serve
como referência histórica para detectar mudanças na fonte.

## Estado atual

O projeto está em desenvolvimento. A conversão de novas normas é
feita de forma incremental. Normas ainda não convertidas aparecem em
`site/normas/pendente.html` (com link para o arquivo original no
CFC). A lista completa de normas catalogadas, convertidas ou não,
está em `site/normas/todas.html`.

<a id="notas-legais"></a>

## Notas legais

### Independência

Este projeto é independente. Não possui vínculo, patrocínio,
aprovação, parceria ou qualquer forma de afiliação com o Conselho
Federal de Contabilidade (CFC), com o Comitê de Pronunciamentos
Contábeis (CPC), ou com qualquer outra entidade contábil, órgão
público, instituição de ensino ou empresa.

O projeto não é mantido, financiado nem endossado por nenhuma dessas
entidades.

### Natureza do conteúdo

Os textos das Normas Brasileiras de Contabilidade são atos oficiais
emitidos pelo CFC. Conforme o Artigo 8º, inciso IV, da Lei nº
9.610/98 (Lei de Direitos Autorais).

Este projeto converte esses textos para HTML e adiciona recursos de
navegação. O conteúdo normativo em si permanece fiel ao original
publicado pelo CFC.

### Projeto voluntário

Este projeto é mantido de forma voluntária, sem fins comerciais. Não
há cobrança pelo acesso, não há publicidade, não há venda de dados e
não há patrocínio comercial.

### Precisão e limitações

A conversão entre `.doc` e HTML é feita por software, com curadoria
manual em pontos específicos. Erros de conversão, omissões ou
divergências podem ocorrer, sobretudo em normas ainda em fase de
ajuste.

Este site não substitui a leitura das normas em suas fontes oficiais.
Para qualquer uso oficial, jurídico, contábil ou regulatório, consulte
o texto publicado pelo CFC.

Em caso de divergência entre o conteúdo deste site e o arquivo
original publicado pelo CFC, o arquivo original prevalece.

### Correções

Se você encontrar um erro, uma divergência ou uma omissão,
contribuições são bem-vindas. Abra uma issue no repositório
descrevendo o problema.