# 01 — Conceitos

Este arquivo descreve as decisões de projeto que definem como o
pipeline funciona. Não é um tutorial nem uma referência de comandos.
É a base para entender por que o pipeline tem a forma que tem.

## Uma norma, um HTML

Cada norma gera um único arquivo `index.html` em
`site/normas/<slug>/`. Uma norma inteira, mesmo com setenta páginas,
vira um só documento HTML.

A alternativa seria dividir a norma em seções ou em itens, com uma
página por seção. Foi descartada por três razões.

Primeiro, acessibilidade. Um leitor de tela lê um HTML único de forma
linear, sem depender de JavaScript para carregar partes do conteúdo.
Com `Ctrl+F`, o usuário pesquisa em toda a norma. A impressão em papel
ou em braile funciona sem configuração adicional.

Segundo, navegação interna. Um sumário com links `#item-N` funciona
sem JavaScript, sem roteamento, sem estado. Clicar em "item 14" rola
a página até o item 14.

Terceiro, simplicidade do pipeline. Um input gera um output. Não há
lógica para decidir onde uma seção começa ou termina.

O volume de dados é compatível com essa escolha. A norma mais longa do
projeto, a NBC TG 48, gera aproximadamente 536 KB de HTML. Com
compressão gzip, ativada por padrão no GitHub Pages, o arquivo
transferido ao navegador fica em torno de 100 KB.

## Override separado do código

Quando o Pandoc converte um `.doc` para HTML, alguns problemas são
recorrentes: tabelas que viram blocos de texto, fluxogramas que viram
parágrafos soltos, cabeçalhos de página que viram linhas de lixo.
Esses problemas não podem ser previstos nem corrigidos por uma regra
única, porque variam de norma para norma.

A solução adotada é isolar as correções em arquivos YAML em
`data/overrides/<slug>.yaml`. O pipeline lê o arquivo durante a build
e aplica as regras.

A alternativa seria editar o HTML depois de gerado. Foi descartada
por um motivo prático: se o CFC republicar a norma e o pipeline rodar
de novo, toda edição manual se perde. Com o override, as correções
são reaplicadas automaticamente. O trabalho de curadoria é feito uma
vez por norma.

O override também cumpre função de auditoria. Cada regra tem um campo
`name` e, quando faz sentido, um campo `reason`. Quem inspecionar o
projeto consegue ver o que foi modificado em relação à saída padrão do
Pandoc.

## `data/` é entrada, `site/` é saída

O repositório separa dois domínios.

Em `data/` ficam os arquivos de entrada:

- `data/raw/` — os `.doc` originais, baixados do CFC. Não são
  versionados no git. O `manifest.json` registra o hash de cada um,
  como referência histórica.
- `data/overrides/` — as regras de correção por norma.
- `data/assets/` — as imagens que o pipeline não extrai sozinho
  (fluxogramas, por exemplo), guardadas por pasta de norma.
- `data/bruto/` — o HTML gerado pelo Pandoc, antes dos overrides.
  É descartável: pode ser apagado e regenerado a qualquer momento.
- `data/manifest.json` — os hashes usados para verificar
  reprodutibilidade.

Em `site/` fica a saída do pipeline:

- `site/normas/` — uma pasta por norma, com `index.html` e `media/`.
- `site/indice-busca.json` — índice consumido pela busca do site.
- `site/dicionario.json` — glossário global, consumido pelo site.

Além desses, existem dois arquivos fora de `data/`:

- `index.html` — a página inicial do site, na raiz do repositório.
  É escrita manualmente, não é gerada pelo pipeline.
- `pipeline.py` — o script que gera o conteúdo de `site/`.

A regra prática é: **os arquivos editados manualmente são
`index.html`, `catalogo.json`, `site/dicionario.json`,
`data/overrides/` e `data/assets/`. Todo o resto é gerado pelo
pipeline.** Se algum outro arquivo dentro de `site/` for editado à
mão, a próxima build sobrescreve a alteração.

O `site/dicionario.json` é a única exceção à regra de não editar
arquivos dentro de `site/`. Ele mora lá porque é onde o site o
consome, e é mantido manualmente.

Essa separação permite reconstruir o conteúdo de `site/` do zero a
partir de `data/`, sem depender de nenhum arquivo gerado. Também
permite que `site/` seja removido por acidente sem perda de trabalho.
O `dicionario.json` é a exceção: se for apagado, precisa ser
reconstruído à mão.

## Determinismo e hashes

O pipeline registra o hash SHA-256 de cada arquivo de entrada e de
cada arquivo de saída em `data/manifest.json`. Quando um mesmo `.doc`,
um mesmo override e uma mesma versão do código são usados, o HTML
resultante é idêntico em bytes.

Esse comportamento tem três funções.

Primeiro, detectar mudanças no `.doc` original. O comando `fetch`
baixa o arquivo do CFC e compara o hash com o registrado. Se o CFC
republicar a norma, o pipeline avisa e não sobrescreve nada até que a
mudança seja revisada.

Segundo, detectar edições manuais acidentais em `site/`. O comando
`verify` recalcula os hashes dos HTMLs gerados e compara com o
manifesto. Se algum HTML foi editado fora do pipeline, ele aponta qual.

Terceiro, permitir auditoria. Um repositório com os `.doc` originais,
os overrides e os hashes permite que terceiros verifiquem a
correspondência entre a fonte e a saída.

## Multi-norma desde o início

O pipeline processa múltiplas normas em uma única execução. Comandos
sem argumento operam em todas as normas com `status: "convertida"` no
catálogo. Comandos com argumentos processam apenas os slugs indicados.

Essa escolha foi feita desde a primeira versão, mesmo quando havia
apenas uma norma convertida. A lógica de override, hash e referências
cruzadas é a mesma para uma norma ou para cinquenta. Não faria sentido
escrever código para uma norma e refatorá-lo depois.

## Acessibilidade como diretriz

Acessibilidade não é um item adicionado no final do projeto. É uma
diretriz que orienta decisões de arquitetura.

Alguns exemplos:

- Os números de item são texto no HTML. Não dependem de CSS para
  aparecer, nem de JavaScript para existir. Um leitor de tela lê
  "14. Uma provisão deve ser reconhecida quando..." como texto comum.
- Os links internos usam o fragmento HTML (`#item-14`). Não há
  JavaScript interceptando cliques nem roteamento por hash.
- A conversão é feita em tempo de build, não em tempo de execução. O
  navegador recebe HTML pronto.
- Cada norma é uma página. O usuário não precisa navegar por menus
  dinâmicos para chegar ao conteúdo.

A regra que orienta as decisões é: **se é conteúdo normativo, o
pipeline resolve. Se é aparência, o CSS resolve.**