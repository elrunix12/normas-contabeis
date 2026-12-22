# 06 — Comandos

Este arquivo é uma referência dos comandos de linha de comando do
pipeline. Cada seção descreve um comando, sua sintaxe, o que ele faz,
o que muda no disco e quando usá-lo.

## Sintaxe geral

```bash
python pipeline.py <comando> [slug...] [flags]
```

- `<comando>` — `fetch`, `convert`, `build`, `verify` ou `report`.
  Obrigatório.
- `[slug...]` — zero ou mais slugs de normas. Opcional. Se omitido,
  o comando opera em todas as normas com `status: "convertida"` no
  catálogo.
- `[flags]` — opções específicas de cada comando.

Exemplos:

```bash
python pipeline.py build
python pipeline.py build nbc-tg-25
python pipeline.py build nbc-tg-25 nbc-tg-38 nbc-tg-6
python pipeline.py build -y
```

Slugs com zero à esquerda são normalizados automaticamente. Rodar
`build nbc-tg-06` é equivalente a `build nbc-tg-6`.

## Resolução do catálogo

Antes de qualquer comando, o pipeline carrega `catalogo.json` e
normaliza as chaves. Sem argumento, ele opera em todas as normas com
`status: "convertida"`. Com argumentos, ele normaliza cada slug
recebido e processa apenas os indicados.

Se um slug passado como argumento não existe no catálogo, o pipeline
avisa e ignora. O comando continua com os demais.

## `fetch`

Baixa o `.doc` de cada norma a partir da URL indicada em `url_fonte`,
e registra o hash SHA-256 do arquivo em `data/manifest.json`.

### Sintaxe

```bash
python pipeline.py fetch [slug...]
```

### O que faz

Para cada norma:

1. Confere se `url_fonte` e `arquivo_original` estão presentes no
   catálogo. Se faltar algum, a norma é ignorada.
2. Baixa o arquivo da URL.
3. Calcula o hash SHA-256 do conteúdo.
4. Compara com o hash registrado em `data/manifest.json`, se existir.

### O que muda no disco

- `data/raw/<arquivo_original>` — criado ou atualizado, dependendo do
  caso.
- `data/manifest.json` — atualizado se o arquivo foi baixado pela
  primeira vez.

### Comportamento em cada caso

**Primeira execução para uma norma.** O hash não existe no
manifesto. O arquivo é salvo em `data/raw/` e o hash é registrado.
Log: `salvo em ... (N bytes)`.

**Hash já registrado e igual.** O arquivo remoto não mudou. Se a
cópia local existe, o pipeline não faz nada. Log: `sem mudanças`.
Se a cópia local não existe (apagada por engano), o arquivo é
baixado de novo. Log: `cópia local restaurada (N bytes)`.

**Hash já registrado e diferente.** O arquivo remoto mudou. O
pipeline não sobrescreve o `.doc` local. Log: `O arquivo remoto
mudou. Revise antes de continuar.`

Essa última situação só ocorre quando o CFC republica uma norma. É
uma decisão manual se deve atualizar. Detalhes em
[09-reprodutibilidade.md](09-reprodutibilidade.md).

### Quando usar

Antes de `convert`, na primeira vez que você trabalha com uma norma.
Depois, sempre que suspeitar que o CFC atualizou o arquivo.

## `convert`

Converte cada `.doc` em HTML bruto usando LibreOffice e Pandoc. Não
aplica overrides nem transformações. Produz o HTML cru para inspeção.

### Sintaxe

```bash
python pipeline.py convert [slug...]
```

### O que faz

Para cada norma:

1. Converte o `.doc` para `.docx` usando `soffice`.
2. Converte o `.docx` para HTML5 usando `pandoc`, extraindo as
   imagens para uma subpasta.

A conversão usa um diretório temporário para o `.docx`, que é
descartado ao fim da operação.

### O que muda no disco

- `data/bruto/<slug>.html` — criado ou substituído.
- `data/bruto/<slug>.media/` — criado ou substituído, com as imagens
  extraídas pelo Pandoc.
- `data/manifest.json` — atualizado com o hash do HTML bruto.

### Verificação de dependências

Antes de iniciar, o comando verifica se `soffice` e `pandoc` estão no
`PATH`. Se algum não estiver, avisa e encerra sem processar nada.

### Quando usar

Sempre que quiser inspecionar o HTML cru, antes dos overrides. É útil
para investigar por que uma regra não está casando, ou para ver como o
Pandoc representou uma estrutura específica.

Também é um pré-requisito do `build`. Se `data/bruto/<slug>.html` não
existe, `build` não consegue processar a norma.

## `build`

Aplica os overrides e as transformações automáticas. Gera o HTML
final em `site/normas/<slug>/index.html`.

### Sintaxe

```bash
python pipeline.py build [slug...]
python pipeline.py build -y [slug...]
```

### Flag `-y` ou `--yes`

Não pergunta nada ao usuário. Aceita automaticamente o padrão das
perguntas (por exemplo, manter arquivos órfãos em `media/`). Útil para
executar em lote sem interação.

Sem a flag, o comando pergunta antes de apagar arquivos órfãos. Com a
flag, esses arquivos são mantidos sem aviso.

### O que faz

Para cada norma, executa a sequência abaixo. A numeração segue os
comentários do código; passos com letras são sub-etapas.

1. **Normaliza caminhos de imagem.** Ajusta os caminhos que o Pandoc
   gerou para o formato usado no HTML final (`media/<arquivo>`).

1a. **Envolve em documento HTML5.** Injeta `<!DOCTYPE>`, `<head>` e
   `<body>`. O `<head>` inclui `<meta name="color-scheme">`, um
   `<script>` inline que aplica o tema salvo antes do CSS (evita flash
   branco no tema escuro) e referências aos três scripts externos com
   `defer` (`tema.js`, `navegacao.js`, `projetor.js`). Os caminhos
   ficam relativos à raiz do site (`../../../`).

1b. **Remove marcadores de tradução (Trados).** Quatro passadas, em
   sequência:
   - Marcadores completos (`{N>...<}PPP{>...<N}`).
   - `<sub>`/`<sup>` com resíduos de marcadores (`<sub>{0></sub>` etc.).
   - Marcadores truncados (sem o `<N}` de fechamento).
   - Tags de formatação vazias (`<em></em>`, `<strong></strong>`).

   Cada passada loga o número de itens removidos. Detalhes em
   [03-estrutura.md](03-estrutura.md).

1c. **Ancora itens já presentes no bruto.** Antes de achatar listas,
   dá prioridade aos itens `<p>N. ...</p>` que já existem no HTML do
   Pandoc. Roda nesta posição para que o item real ganhe o `id` antes
   que o achatamento produza um item equivalente. Log: `N itens
   ancorados (do bruto)`.

1d. **Achata listas ordenadas.** Converte `<ol type="1">` em parágrafos
   com número literal (`<p id="item-N">N. texto</p>`). Log: `N listas
   ordenadas achatadas`.

2. **Linka o sumário.** Detecta a tabela de sumário e transforma as
   entradas em links. Log: `N entradas do sumário linkadas`.

3. **Aplica âncoras.** Processa a seção `ancoras` do override. Log
   por entrada: `✓ 'id' → <tag> "texto…"` em caso de sucesso, ou
   `⚠ 'id': texto 'texto' não encontrado`.

4. **Aplica regras.** Processa a seção `rules` do override. Log por
   regra: `✓ 'nome': N substituições` ou `⚠ 'nome': 0 substituições
   (não casou)`.

5. **Prepara a pasta de mídia.** Copia imagens do Pandoc e de
   `data/assets/<slug>/` para `site/normas/<slug>/media/`. Detecta
   arquivos órfãos e pergunta antes de apagar.

6. **Atribui ids em títulos.** Adiciona `id` slugificado a
   `<h1>`–`<h6>` sem id. Log: `N headings receberam id`.

7. **Restaura números perdidos.** Corrige itens que ficaram sem o
   número literal no texto. Log: `N números de item restaurados`.

8. **Linka referências.** Processa referências internas
   (`ver item 14`) e externas (`NBC TG 38`). Log: `N links pra normas
   pendentes (fallback)` e, quando houver, `⚠ N normas não catalogadas: ...`.

8b. **Corrige links internos quebrados.** Substitui hrefs para âncoras
    inexistentes pelo ancestral mais próximo. Log: `N links internos
    corrigidos por fallback`.

9. **Injeta cabeçalho da norma.** Adiciona título, fonte, revisão e
    data de publicação.

9b. **Injeta header/footer do site.** Aplica os parciais
    `data/layout/header.html` e `data/layout/footer.html` com o
    `{{BASE}}` já resolvido para `../../../`.

9c. **Limpeza final de tags vazias.** Remove tags de formatação vazias
    criadas pelos overrides (ex: `<strong></strong>` que sobrou depois
    de uma substituição de regex). Log: `N tags vazias removidas
    (pós-override)`.

10. **Salva.** Grava o HTML final em `site/normas/<slug>/index.html`
    e registra o hash em `data/manifest.json`.

11. **Sincroniza páginas estáticas.** Ao fim do `build`, os blocos
    `<header class="site-header">` e `<footer class="site-footer">` de
    `index.html`, `sobre.html`, `faq.html`, `busca.html` e `wiki.html`
    (na raiz) são substituídos pelo conteúdo de
    `data/layout/header.html` e `data/layout/footer.html`, com
    `{{BASE}}` resolvido para `./`. O restante das páginas (conteúdo
    do `<main>`) não é tocado. Só regrava se houver mudança. Log:
    `Páginas estáticas sincronizadas: N`.

### O que muda no disco

- `site/normas/<slug>/index.html` — criado ou substituído.
- `site/normas/<slug>/media/` — criado ou atualizado.
- `site/indice-busca.json` — regenerado ao fim da execução,
  agregando todas as normas cujo `index.html` existe em `site/normas/`
  (inclui builds anteriores).
- `site/normas/pendente.html` — regenerado ao fim da execução.
- `site/normas/todas.html` — regenerado ao fim da execução.
- `data/manifest.json` — atualizado com os hashes dos HTMLs gerados.
- `index.html`, `sobre.html`, `faq.html`, `busca.html`, `wiki.html` —
  **apenas os blocos `<header class="site-header">` e
  `<footer class="site-footer">`** são substituídos pelo conteúdo dos
  parciais em `data/layout/`. O restante de cada arquivo continua
  editado à mão e não é tocado pelo `build`.

### Quando usar

Depois de `convert`, sempre que houver mudanças em overrides, em
assets, ou no catálogo. É o comando central do pipeline.

Um build completo (todas as normas convertidas) leva poucos segundos
por norma. Não há motivo para hesitar em rodar sempre que algo mudar.

## `verify`

Confere se os arquivos gerados em `site/` batem com os hashes
registrados em `data/manifest.json`. Serve para detectar edições
manuais acidentais.

### Sintaxe

```bash
python pipeline.py verify [slug...]
```

### O que faz

Para cada norma:

1. Lê `site/normas/<slug>/index.html`.
2. Calcula o hash SHA-256.
3. Compara com o hash registrado em `data/manifest.json`.

Se os hashes coincidem, o comando imprime `OK (<hash curto>)`. Se
divergem, imprime as duas versões e retorna código de saída diferente
de zero.

### Quando usar

Periodicamente, para garantir que nenhum arquivo gerado foi editado
fora do pipeline. Também útil depois de uma build para confirmar que
tudo foi gravado corretamente.

## `report`

Imprime um relatório do estado do projeto.

### Sintaxe

```bash
python pipeline.py report
```

Não aceita slugs. Opera sempre sobre o catálogo inteiro.

### O que faz

Imprime três blocos:

**Catálogo.** Quantas normas estão em cada status.

```
=== Catálogo ===

  45 convertidas, 3 pendentes
```

**Referências cruzadas.** Ranking das normas mais referenciadas
pelas já convertidas.

```
=== Referências cruzadas ===

  Normas mais referenciadas (top 15):
    NBC TG 48   — 540 ocorrências
    NBC TG 36   — 231 ocorrências
    NBC TG 15   — 218 ocorrências
    ...
```

Essa lista ajuda a decidir quais normas converter em seguida. Uma
norma muito referenciada tem mais impacto no site quando convertida,
porque transforma um link de fallback em link direto.

### Quando usar

Periodicamente, para ter uma visão geral. Também antes de decidir
qual norma converter a seguir.

## Flags globais

A única flag global é `-y` (`--yes`), e ela é específica do comando
`build`. Os demais comandos não aceitam flags além dos slugs.

## Códigos de saída

O pipeline retorna `0` em caso de sucesso e `1` em caso de erro. Erros
típicos:

- Dependência externa ausente (`soffice` ou `pandoc` em `convert`).
- Arquivo de entrada não encontrado:
  - `convert` exige `data/raw/<arquivo>` (rode `fetch` primeiro).
  - `build` exige `data/bruto/<slug>.html` (rode `convert` primeiro).
  - `verify` exige `site/normas/<slug>/index.html` (rode `build` primeiro).
- Hash divergente em `fetch` ou `verify`.

O comando `report` sempre retorna `0`.

## Executando múltiplas normas

Para rodar um comando em várias normas específicas:

```bash
python pipeline.py build nbc-tg-25 nbc-tg-38 nbc-tg-6
```

Para rodar em todas as normas convertidas:

```bash
python pipeline.py build
```

Para capturar o log em arquivo, útil para inspeção posterior:

```bash
python pipeline.py build 2>&1 | tee build.log
```

O `2>&1` redireciona a saída de erro para a saída padrão, e o `tee`
grava em `build.log` ao mesmo tempo que exibe na tela.