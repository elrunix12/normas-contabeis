# 05 — Override

O override é um arquivo YAML por norma, em
`data/overrides/<slug>.yaml`. Ele contém as correções e ajustes que
variam de norma para norma, aplicados durante o comando `build`.

O motivo de o override existir, em vez de editar o HTML direto, está
em [01-conceitos.md](01-conceitos.md). Este arquivo descreve como
escrevê-lo e usá-lo, com detalhamento das quatro seções possíveis e
das decisões envolvidas em cada uma.

## Estrutura geral

O arquivo tem quatro seções, todas opcionais. Você usa apenas as que
precisar.

```yaml
rules:
  - name: "..."
    find: "..."
    replace: "..."
    flags: [multiline]

ancoras:
  - id: "..."
    antes_de: "..."

sumario:
  ids_manuais:
    "TÍTULO": "id-alvo"
```

A quarta seção, `assets`, não é escrita no YAML. Ela é gerenciada por
pasta, como descrito adiante.

O arquivo é aplicado em ordem fixa, dentro do `build`:

1. `linkar_sumario` (usa `sumario.ids_manuais`)
2. `_aplicar_ancoras` (usa `ancoras`)
3. `_aplicar_rules` (usa `rules`)

Nenhuma seção depende das outras. Se você remover uma, o pipeline
apenas pula a etapa correspondente. A ordem importa apenas se uma
regra de `rules` mexer em elementos que as etapas anteriores já
processaram. Na prática, isso é raro.

O arquivo pode ser vazio ou não existir. Nesse caso, a norma é
processada apenas com as transformações automáticas.

## `rules` — substituições por expressão regular

Usada quando é preciso substituir um trecho do HTML por outro. A
operação é sempre a mesma: encontrar com `find`, substituir por
`replace`.

### Campos

```yaml
rules:
  - name: "restaura árvore de decisão (Apêndice B)"
    find: |
      <p>Início</p>.*?<p>Não fazer nada</p>
    replace: |
      <figure class="fluxograma">
        <img src="media/arvore-decisao.svg" alt="Fluxograma de decisão
             do Apêndice B.">
        <figcaption>Árvore de decisão — Apêndice B</figcaption>
      </figure>
    flags: [dotall]
```

- **`name`** — rótulo da regra. Aparece no log de build. Obrigatório.
- **`find`** — expressão regular a ser procurada. Obrigatório.
- **`replace`** — texto de substituição. Se omitido, o trecho casado
  é removido e nada é inserido no lugar.
- **`flags`** — lista de modificadores. Opcional. Detalhado na próxima
  seção.

Cada regra é aplicada uma única vez. Se a expressão casar com vários
trechos no documento, todos são substituídos.

### Flags

Flags são modificadores que alteram o comportamento padrão de uma
expressão regular. O `re` do Python opera em modo padrão; cada flag
ativa um comportamento diferente. No override, elas são passadas como
lista de nomes.

São quatro: `ignorecase`, `multiline`, `dotall`, `verbose`. Se você
omitir a lista, nenhuma é aplicada.

#### `ignorecase`

Faz a busca ignorar diferenças entre maiúsculas e minúsculas.

Sem a flag, `find: "Apêndice A"` casa apenas com `Apêndice A`, não
com `APÊNDICE A` nem com `apêndice a`. Com a flag, qualquer
combinação de maiúsculas e minúsculas casa.

O CFC escreve o mesmo título de formas diferentes em pontos
distintos do mesmo documento. Esta flag cobre essa inconsistência sem
que seja necessário escrever variações na expressão.

#### `multiline`

Muda o significado dos caracteres `^` e `$`.

Sem a flag, `^` significa "início do texto inteiro" e `$` significa
"fim do texto inteiro". Com a flag, `^` passa a significar "início de
linha" e `$` passa a significar "fim de linha".

Isso importa porque o HTML gerado pelo Pandoc contém quebras de
linha. Sem `multiline`, uma expressão `^Cabeçalho.*$` nunca casaria,
porque nenhuma linha isolada é o início do arquivo inteiro.

Use sempre que a expressão usar `^` ou `$` para delimitar linhas.
Exemplo típico: remover uma linha de cabeçalho que se repete em todas
as páginas do documento original.

#### `dotall`

Muda o significado do caractere `.`.

Sem a flag, `.` casa com qualquer caractere exceto quebra de linha.
Com a flag, `.` passa a casar com qualquer caractere, incluindo
quebras de linha.

Isso importa quando o trecho a substituir se estende por várias
linhas. Exemplo: substituir um bloco de HTML quebrado por uma imagem.
O bloco tem `<p>` de abertura, texto intermediário em várias linhas, e
`<p>` de fechamento. Sem `dotall`, a expressão não atravessa as
quebras de linha entre eles.

Use sempre que a expressão tiver `.*` ou `.+` cobrindo um trecho que
pode ter quebras de linha no meio.

#### `verbose`

Permite escrever a expressão em várias linhas, com espaços em branco
e comentários iniciados por `#`.

Sem a flag, espaços e `#` fazem parte da busca. Com a flag, espaços
são ignorados e `#` inicia um comentário até o fim da linha.

Esta flag só compensa em expressões longas e complexas. No uso típico
do override, raramente é necessária.

#### Combinando flags

Várias flags podem ser passadas ao mesmo tempo.

```yaml
find: "^Cabeçalho.*$"
flags: [multiline, ignorecase]
```

Casa com linhas que comecem com "Cabeçalho", "CABEÇALHO",
"cabeçalho", ou qualquer combinação.

```yaml
find: "<p>Início</p>.*?<p>Fim</p>"
flags: [dotall, ignorecase]
```

Casa com o bloco inteiro, independentemente de capitalização.

#### Tabela de referência

| Flag | O que muda | Quando usar |
|---|---|---|
| `ignorecase` | Ignora maiúsculas e minúsculas | Texto com capitalização inconsistente |
| `multiline` | `^` e `$` casam por linha | Remover linhas repetidas |
| `dotall` | `.` casa com quebra de linha | Substituir blocos multi-linha |
| `verbose` | Permite comentários e espaços | Expressões longas e complexas |

### Escape no YAML

Uma armadilha comum ao escrever expressões regulares em YAML. A
sequência `\` precisa ser dobrada ao usar strings comuns.

Se a expressão tem `\s`, escreva `\\s`. Se tem `\d`, escreva `\\d`.

```yaml
find: "^\\s*Cabeçalho.*$"
```

Isso acontece porque o YAML processa as sequências de escape primeiro.
Sem o `\\`, o `\s` chega ao Python como a letra `s`, não como a classe
de espaço em branco.

A alternativa é usar o formato de bloco, que preserva o texto
literalmente sem processar escapes:

```yaml
find: |
  ^\s*Cabeçalho.*$
flags: [multiline]
```

Dentro de um bloco `|`, o YAML não processa escapes. Por isso os
exemplos deste documento usam `find: |` quando a expressão contém
`\`, e `find: "..."` quando não contém.

### Quando usar `rules`

- Substituir um bloco de HTML quebrado por uma imagem preparada à mão.
- Remover linhas de lixo que o Pandoc produz.
- Reescrever um trecho com formatação específica.
- Ajustar texto que o CFC escreveu de forma inconsistente.

### Quando não usar `rules`

- Para dar `id` a um elemento. Use `ancoras`.
- Para linkar referências internas ou entre normas. O pipeline faz
  isso automaticamente.
- Para consertar texto em várias normas ao mesmo tempo. Se a mesma
  correção se aplica a várias normas, ela deve ir para o pipeline, não
  para o override.

### Verificação

O log da build informa quantas substituições cada regra fez.

```
[nbc-tg-25] ✓  'restaura árvore de decisão (Apêndice B)': 1 substituições
```

Se aparecer `0 substituições`, a expressão não casou com nada. A
regra é ignorada, e a build segue normalmente. Isso não é erro. O
`find` precisa ser ajustado, geralmente porque o HTML real difere do
que foi suposto.

Para investigar, abra `data/bruto/<slug>.html` e busque o trecho
correspondente. A diferença costuma estar em espaços, quebras de
linha, ou tags adicionais que o Pandoc insere sem aviso.

### Ordem das regras

Regras são aplicadas na ordem em que aparecem no arquivo. Se uma
regra depende do resultado de outra, ela deve vir depois. Em geral,
regras de limpeza (remover lixo) vêm antes de regras de substituição
(trocar bloco por imagem).

## `ancoras` — ids por texto localizado

Usada quando é preciso dar um `id` a um elemento (parágrafo, título)
para que o sumário ou outra seção possa linkar para ele. É mais
simples que uma regra de expressão regular, porque a busca é feita por
texto literal.

### Campos

```yaml
ancoras:
  - id: "apendice-a"
    antes_de: "Apêndice A"
  - id: "apendice-b"
    antes_de: "Árvore de decisão"
  - id: "vigencia"
    antes_de: "Vigência"
    tag: "h2"
```

- **`id`** — identificador a ser atribuído ao elemento. Obrigatório.
- **`antes_de`** ou **`depois_de`** — texto a ser procurado. Um dos
  dois é obrigatório. `antes_de` busca o texto antes do elemento,
  `depois_de` depois. Na prática, ambos funcionam da mesma forma,
  apenas indicando onde procurar. Para a maioria dos casos,
  `antes_de` é suficiente.
- **`tag`** — restringe a busca a um ou mais tipos de tag (`h2`, `p`,
  `h3` etc.). Se omitido, procura em `h1` a `h6` e `p`.

### Como funciona

Para cada entrada de `ancoras`, o pipeline executa a seguinte
sequência:

1. Percorre o documento em busca da primeira tag cujo texto contenha
   a string indicada.
2. A busca é feita em minúsculas, ignorando diferenças de caixa.
3. Elementos dentro da tabela de sumário são ignorados.
4. Elementos dentro de um link `<a>` são ignorados.
5. Elementos que já têm um `id` são ignorados.
6. Se o `id` a ser atribuído já existe no documento, a entrada é
   ignorada.

Essas cinco regras fazem a operação ser idempotente. Rodar a build
várias vezes produz o mesmo resultado, sem duplicar ids nem alterar
elementos já processados.

### Cuidado com correspondências parciais

A busca é por substring, em minúsculas. Um `antes_de: "Objetivo"`
casa com qualquer elemento cujo texto contenha "objetivo", inclusive
no meio de uma frase, em uma nota de rodapé, ou em um item que discuta
objetivos de outra seção.

Quando o texto é curto e pode aparecer em vários lugares, prefira usar
`sumario.ids_manuais` apontando para um `id` que já existe, em vez de
criar uma âncora nova.

Exemplo real. Na NBC TG 25, a entrada `id: "objetivo"` com
`antes_de: "Objetivo"` não encontrou correspondência, porque o título
"Objetivo" no corpo da norma é gerado pelo Pandoc em uma tag que a
busca não cobre. O pipeline já havia atribuído `id="objetivo"` a esse
título por meio do `auto_id_headings`. A solução foi remover a entrada
de `ancoras` e deixar o link do sumário apontar para o id já
existente.

### Quando usar `ancoras`

- Apêndices, seções finais, vigência, anexos, e qualquer bloco sem
  numeração que precise ser linkado a partir do sumário.
- Cabeçalhos que não têm item associado.

### Quando não usar `ancoras`

- Para itens numerados. O pipeline já cria `id="item-N"`
  automaticamente. Um `id` adicional seria redundante.
- Para cabeçalhos de capítulo ou de seção que não aparecem no corpo da
  norma. Nesse caso, use `sumario.ids_manuais` apontando para o
  primeiro item do capítulo.

## `sumario` — mapeamento manual de entradas

Usada quando o sumário tem uma entrada sem número de item, e não é
possível (ou não é desejável) criar uma âncora nova.

### Campos

```yaml
sumario:
  ids_manuais:
    "OBJETIVO": "objetivo"
    "APÊNDICE A": "apendice-a"
    "Apêndice B": "apendice-b"
```

`ids_manuais` é um mapa. Cada chave é um texto que aparece na coluna
de título do sumário. Cada valor é um `id` existente no documento. A
comparação é por substring, em minúsculas.

### Como funciona

Ao processar cada linha do sumário, o pipeline executa a seguinte
sequência para decidir o destino do link:

1. Se a linha tem um número na segunda célula, usa `#item-<número>`.
   Este é o caso mais comum e cobre a maioria das entradas.
2. Se não tem número, procura em `ids_manuais` uma chave que seja
   substring do título da linha.
3. Se nenhuma das duas resolve, deixa o título sem link e registra um
   aviso no log com o texto da entrada.

### Quando usar `sumario.ids_manuais`

Quando o sumário tem uma entrada que corresponde a uma seção sem
numeração no corpo. Casos típicos:

- Apêndices e anexos.
- Cabeçalhos de capítulo que só aparecem no sumário.
- Seções finais como "Vigência".
- Blocos especiais como "Nota explicativa à norma".

### Exemplo real

Na NBC TG Estrutura Conceitual, o sumário tem entradas para
"CAPÍTULO 1", "CAPÍTULO 2", etc. Mas essas palavras não aparecem no
corpo da norma. O único conteúdo sob cada capítulo é uma série de
itens numerados. A solução foi apontar cada capítulo para o primeiro
item daquele capítulo.

```yaml
sumario:
  ids_manuais:
    "CAPÍTULO 1": "item-1-1"
    "CAPÍTULO 2": "item-2-1"
    "CAPÍTULO 3": "item-3-1"
    "VIGÊNCIA": "vigencia"
    "APÊNDICE": "apendice"
```

Quando o usuário clica em "CAPÍTULO 1" no sumário, o navegador rola
até o item 1.1, que é o primeiro item daquele capítulo.

## Assets — imagens manuais

Imagens que o Pandoc não extrai do `.doc` são gerenciadas por pasta,
não pelo YAML.

O motivo de algumas imagens não serem extraídas: no Word, certos
elementos visuais — fluxogramas, diagramas, formas geométricas — não
são arquivos de imagem, mas desenhos vetoriais. O Pandoc não sabe
renderizá-los. Ele extrai apenas o texto de dentro das formas e o
transforma em parágrafos soltos. As formas em si são perdidas.

O procedimento para recuperar uma imagem dessas:

1. Abra o `.doc` original no LibreOffice.
2. Localize o desenho e exporte-o como SVG (preferencialmente) ou PNG.
3. Salve o arquivo em `data/assets/<slug>/`. Escolha um nome
   descritivo, sem espaços nem acentos. Exemplo:
   `data/assets/nbc-tg-25/arvore-decisao.svg`.
4. Escreva uma regra em `rules` que substitua o bloco quebrado por um
   `<img>` apontando para `media/<nome-do-arquivo>`.

O caminho no `<img>` é `media/<nome>`, e não
`data/assets/<slug>/<nome>`, porque o `<img>` é resolvido pelo
navegador a partir do HTML gerado em `site/normas/<slug>/`. O pipeline
copia automaticamente o conteúdo de `data/assets/<slug>/` para
`site/normas/<slug>/media/` durante a build.

O `alt` é obrigatório. Descreva a imagem em uma frase, pensando em
quem usa leitor de tela e não vai vê-la.

## Receitas

### Substituir bloco quebrado por imagem

```yaml
rules:
  - name: "restaura árvore de decisão"
    find: |
      <p>Início</p>.*?<p>Não fazer nada</p>
    replace: |
      <figure class="fluxograma">
        <img src="media/arvore-decisao.svg" alt="Descrição textual do
             fluxograma, para leitores de tela.">
        <figcaption>Árvore de decisão — Apêndice B</figcaption>
      </figure>
    flags: [dotall]
```

### Dar id a um apêndice

```yaml
ancoras:
  - id: "apendice-a"
    antes_de: "Apêndice A"
```

### Linkar um cabeçalho de capítulo ao primeiro item

```yaml
sumario:
  ids_manuais:
    "CAPÍTULO 1": "item-1-1"
```

Não escreva uma âncora nova para "CAPÍTULO 1" se ele não aparece no
corpo da norma. Aponte para o item que já existe.

### Remover uma linha repetida

```yaml
rules:
  - name: "remove linha de cabeçalho de página"
    find: |
      ^Cabeçalho repetido em toda página.*$
    replace: ""
    flags: [multiline]
```

### Remover uma tag inteira

```yaml
rules:
  - name: "remove bloco de aviso"
    find: |
      <div class="aviso">.*?</div>
    replace: ""
    flags: [dotall]
```

### Substituir por trecho com formatação

```yaml
rules:
  - name: "destaca termo em negrito"
    find: |
      <p>Provisão é um passivo de prazo ou de valor incertos.</p>
    replace: |
      <p><strong>Provisão</strong> é um passivo de prazo ou de valor
      incertos.</p>
```

## Diagnóstico

### Log

O log de `build` mostra, para cada norma, o resultado de cada etapa:

```
[nbc-tg-25] 31 entradas do sumário linkadas
[nbc-tg-25] ⚠  sem link: OBJETIVO
[nbc-tg-25] ✓  'apendice-a' → <p> "Apêndice A…"
[nbc-tg-25] ⚠  'objetivo': texto 'Objetivo' não encontrado
[nbc-tg-25] ✓  'restaura árvore de decisão (Apêndice B)': 1 substituições
```

- Linha de sumário sem link: entrada sem número de item e sem
  correspondência em `ids_manuais`.
- `ancoras` sem correspondência: a string de `antes_de` não foi
  encontrada no documento.
- `rules` com 0 substituições: o `find` não casou com nada.

### Investigar problemas

Para entender por que uma regra não casou, é preciso olhar o HTML
bruto.

```bash
grep -o 'texto a procurar.\{0,40\}' data/bruto/nbc-tg-25.html
```

O comando mostra o trecho do HTML que contém o texto procurado, com
até 40 caracteres depois. A saída revela como o Pandoc gerou o texto:
se há tags adicionais, se há `&nbsp;` no meio, se o texto está
distribuído em várias linhas.

### Ajustar a expressão

Se o HTML tem `<p>Provisão é um passivo</p>` mas a regra procura
`<p>Provisão é um passivo</p>` sem sucesso, verifique:

- Espaços no início ou fim do parágrafo.
- Quebras de linha internas ao parágrafo.
- Tags de formatação (`<em>`, `<strong>`) que o Pandoc inseriu.
- Entidades HTML (`&amp;`, `&lt;`, `&nbsp;`) no lugar de caracteres.

Para cobrir esses casos, ajuste a expressão:

```yaml
find: |
  <p>\s*Provisão é um passivo.*?</p>
flags: [dotall]
```

## Ordem das seções no YAML

A ordem em que `rules`, `ancoras` e `sumario` aparecem no arquivo não
importa para o pipeline. Por convenção, `rules` vem primeiro, seguido
de `ancoras` e `sumario`.