# 05 — Override

O override é um arquivo YAML por norma, em
`data/overrides/<slug>.yaml`. Ele contém as correções e ajustes que
variam de norma para norma, aplicados durante o comando `build`.

O motivo de o override existir, em vez de editar o HTML direto, está
em [01-conceitos.md](01-conceitos.md). Este arquivo descreve como
escrevê-lo e usá-lo, com detalhamento das seções e das decisões
envolvidas em cada uma.

## Guia rápido — qual seção usar

| Se você quer... | Use | Como |
|---|---|---|
| Substituir trecho do HTML (limpar lixo, trocar bloco por imagem) | `rules` | regex `find` → `replace` |
| Dar `id` a um elemento para linkar do sumário | `ancoras` | busca por texto literal |
| Apontar entrada do sumário para um `id` que já existe | `sumario.ids_manuais` | mapa título → id |
| Recuperar imagem que o Pandoc não extraiu | `data/assets/<slug>/` + `rules` | pasta + regra que insere `<img>` |

**Em dúvida entre `rules` e `ancoras`?**

- **`rules`** opera sobre o HTML bruto com regex. Serve para substituir, remover, reescrever. Não é para dar `id`.
- **`ancoras`** opera sobre o texto do elemento, sem regex. Serve **só** para dar `id`. É mais segura porque não precisa escapar caracteres especiais.

## Estrutura do arquivo

O override tem três seções YAML, todas opcionais:

```yaml
rules: [...]
ancoras: [...]
sumario:
  ids_manuais: {...}
```

Além dessas, o diretório `data/assets/<slug>/` cumpre função de override para imagens — mas não é escrito no YAML. É gerenciado por pasta. Descrito em detalhe adiante.

O arquivo pode ser vazio ou nem existir. Nesse caso, a norma é processada apenas com as transformações automáticas do pipeline.

## Ordem de aplicação

As três seções são aplicadas em ordem fixa dentro do `build`:

1. **`sumario`** (`linkar_sumario`) — decide destinos dos links do sumário
2. **`ancoras`** (`_aplicar_ancoras`) — adiciona `id`s em elementos localizados por texto
3. **`rules`** (`_aplicar_rules`) — substituições por regex

Se uma seção é omitida, o pipeline pula a etapa correspondente. Nenhuma seção depende de outra.

A ordem importa em um caso específico: se uma regra de `rules` modificar um elemento que `sumario` ou `ancoras` já processou, a regra vê o resultado — mas o `id` ou o link já foi decidido. Na prática, você quase nunca precisa pensar nisso.

Detalhe importante: **`ancoras` roda antes de `auto_id_headings`**. Se você der um `id` manual via `ancoras` a um `<h1>`–`<h6>`, o `auto_id_headings` vai pular (porque o elemento já tem id). É uma forma de sobrepor o id automático.

## Fluxo de trabalho

O ciclo típico para criar ou ajustar um override:

1. Rode `python pipeline.py build <slug>`.
2. Olhe o log. Cada `⚠` é um ponto que o override pode resolver:
   - `⚠ sem link: <título>` — entrada do sumário sem número e sem mapeamento
   - `⚠ '<id>': texto '<texto>' não encontrado` — `ancoras` que não casou
   - `⚠ '<nome>': 0 substituições (não casou)` — `rules` que não casou
   - `⚠ N normas não catalogadas: ...` — referência externa fora do catálogo (não resolvível por override)
3. Para cada `⚠`, decida a correção:
   - Trecho que precisa ser substituído → `rules`
   - Elemento que precisa de `id` → `ancoras`
   - Entrada de sumário sem número → `sumario.ids_manuais`
4. Edite o override.
5. Rode `build` de novo. Repita até zerar os `⚠` (ou até os remanescentes serem aceitáveis).

Para investigar por que uma regra não casou, inspecione o HTML bruto:

```bash
grep -o 'texto a procurar.\{0,40\}' data/bruto/nbc-tg-25.html
```

A saída revela se há tags extras, entidades HTML (`&nbsp;`, `&amp;`), quebras de linha, ou qualquer diferença entre o HTML real e o que a expressão supõe.

## `rules` — substituições por regex

Usada quando é preciso substituir um trecho do HTML por outro. A operação é sempre a mesma: encontrar com `find`, substituir por `replace`.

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
- **`replace`** — texto de substituição. Se omitido, o trecho casado é removido e nada é inserido no lugar.
- **`flags`** — lista de modificadores. Opcional. Detalhado na próxima seção.

Cada regra é aplicada uma única vez. Se a expressão casar com vários trechos no documento, todos são substituídos.

Regras são aplicadas na ordem em que aparecem no arquivo. Se uma regra depende do resultado de outra, ela deve vir depois. Em geral, regras de limpeza (remover lixo) vêm antes de regras de substituição (trocar bloco por imagem).

### Flags

Flags são modificadores que alteram o comportamento padrão de uma expressão regular. O `re` do Python opera em modo padrão; cada flag ativa um comportamento diferente. No override, elas são passadas como lista de nomes.

São quatro: `ignorecase`, `multiline`, `dotall`, `verbose`. Se você omitir a lista, nenhuma é aplicada.

**Importante:** cada regra tem suas próprias flags. Uma regra com `flags: [dotall]` não passa essa flag para a próxima regra.

#### `ignorecase`

Faz a busca ignorar diferenças entre maiúsculas e minúsculas.

Sem a flag, `find: "Apêndice A"` casa apenas com `Apêndice A`, não com `APÊNDICE A` nem com `apêndice a`. Com a flag, qualquer combinação de maiúsculas e minúsculas casa.

O CFC escreve o mesmo título de formas diferentes em pontos distintos do mesmo documento. Esta flag cobre essa inconsistência sem que seja necessário escrever variações na expressão.

#### `multiline`

Muda o significado dos caracteres `^` e `$`.

Sem a flag, `^` significa "início do texto inteiro" e `$` significa "fim do texto inteiro". Com a flag, `^` passa a significar "início de linha" e `$` passa a significar "fim de linha".

Isso importa porque o HTML gerado pelo Pandoc contém quebras de linha. Sem `multiline`, uma expressão `^Cabeçalho.*$` nunca casaria, porque nenhuma linha isolada é o início do arquivo inteiro.

Use sempre que a expressão usar `^` ou `$` para delimitar linhas. Exemplo típico: remover uma linha de cabeçalho que se repete em todas as páginas do documento original.

#### `dotall`

Muda o significado do caractere `.`.

Sem a flag, `.` casa com qualquer caractere exceto quebra de linha. Com a flag, `.` passa a casar com qualquer caractere, incluindo quebras de linha.

Isso importa quando o trecho a substituir se estende por várias linhas. Exemplo: substituir um bloco de HTML quebrado por uma imagem. O bloco tem `<p>` de abertura, texto intermediário em várias linhas, e `<p>` de fechamento. Sem `dotall`, a expressão não atravessa as quebras de linha entre eles.

Use sempre que a expressão tiver `.*` ou `.+` cobrindo um trecho que pode ter quebras de linha no meio.

#### `verbose`

Permite escrever a expressão em várias linhas, com espaços em branco e comentários iniciados por `#`.

Sem a flag, espaços e `#` fazem parte da busca. Com a flag, espaços são ignorados e `#` inicia um comentário até o fim da linha.

Esta flag só compensa em expressões longas e complexas. No uso típico do override, raramente é necessária.

#### Combinando flags

Várias flags podem ser passadas ao mesmo tempo.

```yaml
find: "^Cabeçalho.*$"
flags: [multiline, ignorecase]
```

Casa com linhas que comecem com "Cabeçalho", "CABEÇALHO", "cabeçalho", ou qualquer combinação.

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

Uma armadilha comum ao escrever expressões regulares em YAML. A sequência `\` precisa ser dobrada ao usar strings comuns.

Se a expressão tem `\s`, escreva `\\s`. Se tem `\d`, escreva `\\d`.

```yaml
find: "^\\s*Cabeçalho.*$"
```

Isso acontece porque o YAML processa as sequências de escape primeiro. Sem o `\\`, o `\s` chega ao Python como a letra `s`, não como a classe de espaço em branco.

A alternativa é usar o formato de bloco, que preserva o texto literalmente sem processar escapes:

```yaml
find: |
  ^\s*Cabeçalho.*$
flags: [multiline]
```

Dentro de um bloco `|`, o YAML não processa escapes. Por isso os exemplos deste documento usam `find: |` quando a expressão contém `\`, e `find: "..."` quando não contém.

### Quando usar `rules`

- Substituir um bloco de HTML quebrado por uma imagem preparada à mão.
- Remover linhas de lixo que o Pandoc produz.
- Reescrever um trecho com formatação específica.
- Ajustar texto que o CFC escreveu de forma inconsistente.

### Quando não usar `rules`

- Para dar `id` a um elemento. Use `ancoras` — mais seguro, sem escape.
- Para linkar referências internas ou entre normas. O pipeline faz isso automaticamente.
- Para consertar texto em várias normas ao mesmo tempo. Se a mesma correção se aplica a várias normas, ela deve ir para o pipeline, não para o override.

### Diagnóstico de `rules`

O log da build informa quantas substituições cada regra fez:

```
[nbc-tg-25] ✓  'restaura árvore de decisão (Apêndice B)': 1 substituições
```

Se aparecer `0 substituições`, a expressão não casou com nada. A regra é ignorada, e a build segue normalmente. Não é erro — o `find` precisa ser ajustado.

Causas comuns de "0 substituições":

- Espaços em branco diferentes (o Pandoc pode ter inserido `\n` ou `&nbsp;`)
- Quebras de linha no meio do trecho (falta a flag `dotall`)
- Tags de formatação inseridas pelo Pandoc (`<em>`, `<strong>`) que a expressão não contempla
- Entidades HTML (`&amp;`, `&lt;`, `&nbsp;`) no lugar de caracteres literais
- Diferenças de capitalização (falta `ignorecase`)

## `ancoras` — ids por texto localizado

Usada quando é preciso dar um `id` a um elemento (parágrafo, título) para que o sumário ou outra seção possa linkar para ele. É mais segura que uma regra de regex porque a busca é feita por texto literal, sem escape.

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
- **`antes_de`** ou **`depois_de`** — texto a ser procurado **dentro** do elemento. Um dos dois é obrigatório.
  
  **Importante:** no código atual, `antes_de` e `depois_de` são **sinônimos**. O pipeline usa `antes_de` se presente, senão `depois_de`. Não há busca "antes" nem "depois" — ambos funcionam exatamente da mesma forma, buscando texto dentro do elemento. Os nomes são resquício de uma versão anterior do pipeline; use `antes_de` por convenção.
  
- **`tag`** — restringe a busca a um ou mais tipos de tag (`h2`, `p`, `h3` etc.). Se omitido, procura em `h1`, `h2`, `h3`, `h4`, `h5`, `h6` e `p`.

### Como funciona

Para cada entrada de `ancoras`, o pipeline:

1. Percorre o documento em **ordem de aparição** (`soup.find_all(tags)`) e pega o primeiro elemento cujo texto contenha `antes_de` (em minúsculas, substring).
2. **Pula** elementos que estão em qualquer uma destas condições:
   - Dentro da tabela de sumário (detectada pela classe `sumario`, que `linkar_sumario` já adicionou antes de `ancoras` rodar)
   - Dentro de um link `<a>`
   - Já têm um `id`
   - Já foram usados por uma regra anterior de `ancoras` (evita que dois `id`s diferentes apontem pro mesmo elemento)
3. Se o `id` a ser atribuído já existe em outro elemento do documento, a entrada inteira é ignorada (para não sobrescrever).
4. Se encontrou o elemento, adiciona `id="<id>"` a ele. Se não encontrou, loga um `⚠`.

Essas regras fazem a operação ser idempotente: rodar a build várias vezes produz o mesmo resultado, sem duplicar ids nem alterar elementos já processados.

**Duas regras de `ancoras` não podem dar ids ao mesmo elemento** — a primeira que casar vence. Se você tem duas regras que poderiam casar com o mesmo parágrafo, só a primeira aplica.

**`ancoras` roda antes de `auto_id_headings`**. Se um `<h1>`–`<h6>` já recebeu id via `ancoras`, o `auto_id_headings` pula (porque o elemento já tem id). Se não recebeu, `auto_id_headings` gera um id slugificado a partir do texto.

### Cuidado com correspondências parciais

A busca é por **substring, em minúsculas**. Um `antes_de: "Objetivo"` casa com qualquer elemento cujo texto contenha "objetivo", inclusive no meio de uma frase, em uma nota de rodapé, ou em um item que discuta objetivos de outra seção.

Também cuidado com palavras curtas. `antes_de: "a"` casaria com praticamente qualquer parágrafo. `antes_de: "itens"` casaria com "subitens" (porque "itens" está dentro de "subitens"). Prefira textos distintivos.

Quando o texto é curto e pode aparecer em vários lugares, prefira usar `sumario.ids_manuais` apontando para um `id` que já existe (via `auto_id_headings`), em vez de criar uma âncora nova.

### Exemplo real (o caso que costuma dar errado)

Na NBC TG 25, a entrada:

```yaml
ancoras:
  - id: "objetivo"
    antes_de: "Objetivo"
```

não encontrou correspondência. Motivo: o título "Objetivo" no corpo da norma é gerado pelo Pandoc como `<h1>Objetivo</h1>`, e o pipeline já havia atribuído `id="objetivo"` a esse título via `auto_id_headings`. A entrada de `ancoras` rodou antes, encontrou o elemento, mas o elemento já tinha `id` — então foi pulada.

A solução foi remover a entrada de `ancoras` e deixar o link do sumário apontar para o id que `auto_id_headings` gera (que coincide: "objetivo").

### Quando usar `ancoras`

- Apêndices, seções finais, vigência, anexos, e qualquer bloco sem numeração que precise ser linkado a partir do sumário.
- Cabeçalhos que não têm item associado.
- Para **sobrepor** o id que `auto_id_headings` geraria (se quiser um id diferente do slugificado).

### Quando não usar `ancoras`

- Para itens numerados. O pipeline já cria `id="item-N"` automaticamente (via `adicionar_anchors` e `achatar_listas_ordenadas`). Um `id` adicional seria redundante.
- Para cabeçalhos de capítulo que não aparecem no corpo da norma. Use `sumario.ids_manuais` apontando para o primeiro item do capítulo.
- Para dar id a elementos que `auto_id_headings` já vai cobrir com o mesmo valor. Você duplica o trabalho sem ganho.

## `sumario` — mapeamento manual de entradas

Usada quando o sumário tem uma entrada sem número de item, e não é possível (ou não é desejável) criar uma âncora nova.

### Campos

```yaml
sumario:
  ids_manuais:
    "OBJETIVO": "objetivo"
    "APÊNDICE A": "apendice-a"
    "Apêndice B": "apendice-b"
```

`ids_manuais` é um mapa. Cada chave é um texto que aparece na coluna de título do sumário. Cada valor é um `id` existente no documento.

A comparação é por **substring, em minúsculas** — o pipeline pega o texto do título da linha, passa para minúsculas, e verifica se alguma chave do mapa (também em minúsculas) é substring. Se for, usa o `id` correspondente.

### Como funciona

Para cada linha do sumário, o pipeline:

1. Pega a **primeira célula não vazia** como título da entrada.
2. Se o texto do título é uma das palavras-cabeçalho ("sumário", "índice", "conteúdo", "item"), a linha é pulada (é o cabeçalho da tabela).
3. Procura um número em **qualquer célula após o título** (não necessariamente a segunda — depende do layout da tabela). Se encontrar, usa `#item-<número>` como destino do link. Este é o caso mais comum.
4. Se não tem número, verifica cada chave de `ids_manuais` (em minúsculas) para ver se é substring do título. A primeira que casar define o destino.
5. Se nenhuma das duas resolve, deixa o título sem link e loga `⚠ sem link: <título>`.

### Cuidado com layouts incomuns

O pipeline considera como título a **primeira célula não vazia** da linha, e procura um número em **qualquer célula após o título**. Funciona bem para o layout `[título] [número]` comum. Se a tabela de sumário tiver o número na primeira coluna (layout `[número] [título]`), o pipeline usa o número como título e a linha não é linkada.

### Quando usar `sumario.ids_manuais`

Quando o sumário tem uma entrada que corresponde a uma seção sem numeração no corpo. Casos típicos:

- Apêndices e anexos.
- Cabeçalhos de capítulo que só aparecem no sumário.
- Seções finais como "Vigência".
- Blocos especiais como "Nota explicativa à norma".

### Exemplo real

Na NBC TG Estrutura Conceitual, o sumário tem entradas para "CAPÍTULO 1", "CAPÍTULO 2", etc. Mas essas palavras não aparecem no corpo da norma — o único conteúdo sob cada capítulo é uma série de itens numerados. A solução foi apontar cada capítulo para o primeiro item daquele capítulo.

```yaml
sumario:
  ids_manuais:
    "CAPÍTULO 1": "item-1-1"
    "CAPÍTULO 2": "item-2-1"
    "CAPÍTULO 3": "item-3-1"
    "VIGÊNCIA": "vigencia"
    "APÊNDICE": "apendice"
```

Quando o usuário clica em "CAPÍTULO 1" no sumário, o navegador rola até o item 1.1, que é o primeiro item daquele capítulo.

## Assets — imagens manuais

Imagens que o Pandoc não extrai do `.doc` são gerenciadas por pasta, não pelo YAML.

O motivo de algumas imagens não serem extraídas: no Word, certos elementos visuais — fluxogramas, diagramas, formas geométricas — não são arquivos de imagem, mas desenhos vetoriais. O Pandoc não sabe renderizá-los. Ele extrai apenas o texto de dentro das formas e o transforma em parágrafos soltos. As formas em si são perdidas.

O procedimento para recuperar uma imagem dessas:

1. Abra o `.doc` original no LibreOffice.
2. Localize o desenho e exporte-o como SVG (preferencialmente) ou PNG.
3. Salve o arquivo em `data/assets/<slug>/`. Escolha um nome descritivo, sem espaços nem acentos. Exemplo: `data/assets/nbc-tg-25/arvore-decisao.svg`.
4. Escreva uma regra em `rules` que substitua o bloco quebrado por um `<img>` apontando para `media/<nome-do-arquivo>`.

O caminho no `<img>` é `media/<nome>`, e não `data/assets/<slug>/<nome>`, porque o `<img>` é resolvido pelo navegador a partir do HTML gerado em `site/normas/<slug>/`. O pipeline copia automaticamente o conteúdo de `data/assets/<slug>/` para `site/normas/<slug>/media/` durante a build.

O `alt` é obrigatório. Descreva a imagem em uma frase, pensando em quem usa leitor de tela e não vai vê-la.

## Exemplo de override completo

Um override típico combina as três seções:

```yaml
# data/overrides/nbc-tg-25.yaml

rules:
  - name: "restaura árvore de decisão (Apêndice B)"
    find: |
      <p>Início</p>.*?<p>Não fazer nada</p>
    replace: |
      <figure class="fluxograma">
        <img src="media/arvore-decisao.svg"
             alt="Fluxograma de decisão do Apêndice B.">
        <figcaption>Árvore de decisão — Apêndice B</figcaption>
      </figure>
    flags: [dotall]

  - name: "remove linha de cabeçalho de página"
    find: |
      ^NBC TG 25 \(R2\).*$
    replace: ""
    flags: [multiline]

ancoras:
  - id: "apendice-a"
    antes_de: "Apêndice A"
  - id: "vigencia"
    antes_de: "Vigência"
    tag: "h2"

sumario:
  ids_manuais:
    "APÊNDICE A": "apendice-a"
    "APÊNDICE B": "apendice-b"
    "VIGÊNCIA": "vigencia"
```

## Receitas

### Substituir bloco quebrado por imagem

```yaml
rules:
  - name: "restaura árvore de decisão"
    find: |
      <p>Início</p>.*?<p>Não fazer nada</p>
    replace: |
      <figure class="fluxograma">
        <img src="media/arvore-decisao.svg"
             alt="Descrição textual do fluxograma, para leitores de tela.">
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

Não escreva uma âncora nova para "CAPÍTULO 1" se ele não aparece no corpo da norma. Aponte para o item que já existe.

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

### Interpretando o log

O log de `build` mostra, para cada norma, o resultado de cada etapa:

```
[nbc-tg-25] 31 entradas do sumário linkadas
[nbc-tg-25] ⚠  sem link: OBJETIVO
[nbc-tg-25] ✓  'apendice-a' → <p> "Apêndice A…"
[nbc-tg-25] ⚠  'objetivo': texto 'Objetivo' não encontrado
[nbc-tg-25] ✓  'restaura árvore de decisão (Apêndice B)': 1 substituições
```

Como ler cada linha:

- **`31 entradas do sumário linkadas`** — número total de entradas de sumário que ganharam link. Não precisa de ação.
- **`⚠ sem link: OBJETIVO`** — entrada do sumário sem número de item e sem correspondência em `ids_manuais`. Para resolver, adicione `"OBJETIVO": "algum-id"` em `sumario.ids_manuais`.
- **`✓ 'apendice-a' → <p> "Apêndice A…"`** — a âncora funcionou. O `id` foi atribuído ao elemento. Log informativo, não precisa de ação.
- **`⚠ 'objetivo': texto 'Objetivo' não encontrado`** — a string de `antes_de` não foi encontrada em nenhum elemento com tag compatível. Investigue o HTML bruto.
- **`✓ 'restaura árvore de decisão': 1 substituições`** — a regra de `rules` casou e substituiu 1 vez. Log informativo.
- **`⚠ 'nome': 0 substituições (não casou)`** — a regra de `rules` não casou. Investigue.

### Investigando por que uma regra não casou

Para entender por que uma regra não casou, olhe o HTML bruto:

```bash
grep -o 'texto a procurar.\{0,40\}' data/bruto/nbc-tg-25.html
```

O `grep` mostra o trecho do HTML que contém o texto procurado, com até 40 caracteres depois. A saída revela se há tags extras, entidades HTML, quebras de linha, ou qualquer diferença entre o HTML real e o que a expressão supõe.

Para textos com regex metas (`.`, `*`, `[`, `]`, `(`, `)`), use `grep -F` (fixed strings) para tratar como literal:

```bash
grep -oF 'texto a procurar' data/bruto/nbc-tg-25.html
```

### Checklist de ajuste

Se o HTML tem `<p>Provisão é um passivo</p>` mas a regra procura `<p>Provisão é um passivo</p>` sem sucesso, verifique:

- [ ] Espaços no início ou fim do parágrafo
- [ ] Quebras de linha internas ao parágrafo (adicione `dotall`)
- [ ] Tags de formatação (`<em>`, `<strong>`) que o Pandoc inseriu no meio
- [ ] Entidades HTML (`&amp;`, `&lt;`, `&nbsp;`) no lugar de caracteres literais
- [ ] Número diferente de espaços entre palavras
- [ ] O trecho procurado realmente existe no HTML bruto (copie e cole do arquivo)
- [ ] A regra está sendo aplicada na norma certa (verifique o nome do arquivo)

Para cobrir espaços e formatação variável, ajuste a expressão:

```yaml
find: |
  <p>\s*Provisão\s+é\s+um\s+passivo.*?</p>
flags: [dotall]
```

## Armadilhas comuns

### `ancoras` casa por substring

`antes_de: "a"` casa com qualquer parágrafo. `antes_de: "itens"` casa com "subitens". Prefira textos distintivos.

### `ancoras` é case-insensitive

`antes_de: "objetivo"` casa com "Objetivo", "OBJETIVO", "objetivo". Não é possível fazer busca case-sensitive.

### `ancoras`: `antes_de` e `depois_de` são sinônimos

Os nomes sugerem busca "antes" e "depois", mas o comportamento é idêntico: busca de texto *dentro* do elemento. Use `antes_de` por convenção.

### `sumario.ids_manuais` é case-insensitive e por substring

`"OBJETIVO": "objetivo"` casa com qualquer título que contenha "objetivo" (em minúsculas). Se você tem duas entradas "OBJETIVO" e "OBJETIVOS ESPECÍFICOS", a mesma chave casa com as duas — e a primeira da iteração vence.

### `sumario.ids_manuais` depende do layout da tabela

Funciona bem para o layout `[título] [número]`. Se a tabela tiver o número na primeira coluna (layout `[número] [título]`), o pipeline usa o número como título e a linha não é linkada.

### Flags em `rules` são por regra, não globais

Uma regra com `flags: [dotall]` não passa essa flag para a próxima regra. Cada regra declara suas próprias flags.

### `rules` modifica o HTML como string, não o DOM

A substituição é regex pura sobre a string HTML. Não há parsing de DOM nem validação. Se a expressão gerar HTML malformado, o resultado fica malformado. Cuidado ao substituir parcialmente tags.

### `ancoras` roda antes de `auto_id_headings`

Se um elemento já vai receber `id` via `auto_id_headings` (cabeçalhos `<h1>`–`<h6>`), dar id manual via `ancoras` sobrepõe o automático. Isso pode ser intencional (se quiser um id diferente do slugificado) ou redundante (se o id é o mesmo).

### Override vazio é válido

Não é erro o arquivo de override não existir, ou estar vazio (`{}`). O pipeline processa a norma só com as transformações automáticas.

### Duas regras de `ancoras` não podem dar ids ao mesmo elemento

A primeira que casar vence. Se você tem duas regras que poderiam casar com o mesmo parágrafo, só a primeira aplica.

## Referência rápida

### Seções

| Seção | O que faz | Aplicada em | Ordem |
|---|---|---|---|
| `rules` | Substituição por regex sobre o HTML bruto | `_aplicar_rules` | 4 |
| `ancoras` | Atribui `id` por texto literal | `_aplicar_ancoras` | 3 |
| `sumario.ids_manuais` | Mapeia título de sumário → id existente | `linkar_sumario` | 2 |
| `data/assets/<slug>/` | Imagens manuais | `_preparar_media` | 5 |

### Campos de `rules`

| Campo | Obrigatório | Efeito |
|---|---|---|
| `name` | sim | Nome no log |
| `find` | sim | Regex a buscar |
| `replace` | não | Texto de substituição (default: vazio = remove) |
| `flags` | não | Lista de flags (default: nenhuma) |

### Flags suportadas

| Flag | Efeito | Quando usar |
|---|---|---|
| `ignorecase` | Ignora caso | Texto com capitalização inconsistente |
| `multiline` | `^`/`$` por linha | Remover linhas repetidas |
| `dotall` | `.` casa com `\n` | Substituir blocos multi-linha |
| `verbose` | Comentários e espaços ignorados | Expressões longas e complexas |

### Campos de `ancoras`

| Campo | Obrigatório | Efeito |
|---|---|---|
| `id` | sim | `id` a atribuir |
| `antes_de` ou `depois_de` | um dos dois | Texto a buscar dentro do elemento (sinônimos) |
| `tag` | não | Restringe a tags específicas (default: h1-h6, p) |

### Campos de `sumario`

| Campo | Obrigatório | Efeito |
|---|---|---|
| `ids_manuais` | sim, se a seção existe | Mapa `{texto: id}` |

### Comandos úteis

```bash
# Ver o resultado do build
python pipeline.py build <slug>

# Inspecionar o HTML bruto (após convert)
less data/bruto/<slug>.html

# Buscar um trecho no HTML bruto
grep -o 'texto.\{0,40\}' data/bruto/<slug>.html

# Buscar literal (sem interpretar regex)
grep -oF 'texto literal' data/bruto/<slug>.html
```