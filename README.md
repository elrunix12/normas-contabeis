# Normas Brasileiras de Contabilidade — Site

Este repositório contém o código-fonte de um site estático que
apresenta as Normas Brasileiras de Contabilidade (NBCs) publicadas
pelo Conselho Federal de Contabilidade (CFC) em formato HTML
navegável.

O site é construído a partir dos arquivos `.doc` originais,
publicados no site do CFC, e convertidos para HTML por um pipeline
próprio. O conteúdo publicado preserva a redação oficial das normas.
O que o pipeline adiciona são recursos de navegação que os arquivos
originais não oferecem: sumário clicável, âncoras por item, links
entre normas que se referenciam, e um índice de busca.

## Motivação

Os arquivos publicados pelo CFC são distribuídos em `.doc` e `.pdf`,
formatos voltados para impressão. Neles, não há links entre normas,
não há âncoras por item, e a busca se limita a uma pesquisa textual
por página. Um leitor que precise consultar a NBC TG 25 e, a partir
dela, seguir para a NBC TG 38 citada no texto, precisa abrir outro
arquivo e localizar manualmente a seção referenciada.

Este projeto converte as normas para HTML semântico, preservando o
conteúdo original e adicionando uma camada de navegação.

## O que o site oferece

- Cada norma em uma página própria, com URL estável.
- Sumário clicável, com links diretos para os itens.
- Âncora em cada item numerado. É possível linkar para um item
  específico de uma norma.
- Links automáticos para outras normas citadas no texto.
- Links internos entre itens, para referências do tipo "ver item 14".
- Índice de busca que cobre o texto de todas as normas convertidas.
- Página de normas ainda não convertidas, com link para o original
  no CFC.
- Cabeçalho em cada norma com título, revisão, data de publicação e
  fonte.

## Acessibilidade

O site é projetado para funcionar sem depender de JavaScript. Os
números de item, o sumário e os links internos são gerados no HTML
final. Um leitor de tela lê o conteúdo de forma linear, sem
necessidade de ativar scripts. A impressão em papel ou em braile
funciona a partir do HTML padrão do navegador.

Mais detalhes sobre as decisões de acessibilidade estão em
[docs/pipeline/01-conceitos.md](docs/pipeline/01-conceitos.md).

## Estrutura do repositório

```
.
├── index.html              página inicial do site (manual)
├── catalogo.json           catálogo de normas
├── dicionario.json         glossário global
├── pipeline.py             script de conversão e build
├── requirements.txt        dependências Python
│
├── data/                   entradas do pipeline
│   ├── raw/                .doc originais baixados do CFC
│   ├── overrides/          regras de correção por norma
│   ├── assets/             imagens manuais, por norma
│   ├── bruto/              HTML cru do Pandoc (descartável)
│   └── manifest.json       hashes de verificação
│
├── site/                   saída do pipeline
│   ├── normas/             uma pasta por norma
│   ├── css/                folhas de estilo
│   ├── js/                 scripts do site
│   ├── indice-busca.json   índice consumido pela busca
│   └── dicionario.json     cópia do glossário para o site
│
└── docs/                   documentação
    └── pipeline/           manual do pipeline
```

## Como rodar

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

### Ciclo básico

```bash
# Baixa os .doc do CFC
python pipeline.py fetch

# Converte para HTML bruto
python pipeline.py convert

# Gera o site final em site/
python pipeline.py build
```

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

## Fonte dos dados

Os arquivos `.doc` usados como entrada são baixados diretamente do
site do CFC, a partir das URLs registradas em `catalogo.json`. O
conteúdo das normas pertence ao Conselho Federal de Contabilidade.
Este projeto apenas converte o formato para HTML, preservando o texto
original.

Os arquivos `.doc` originais são versionados em `data/raw/` para
garantir que a conversão permaneça reproduzível mesmo se a fonte
original mudar ou sair do ar.

## Estado atual

O projeto está em desenvolvimento. A conversão de novas normas é
feita de forma incremental. Normas ainda não convertidas aparecem na
página `site/pendente.html` com link para o arquivo original no CFC.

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