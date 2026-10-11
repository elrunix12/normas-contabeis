# 07 — Fluxo

Este arquivo descreve o uso do pipeline no dia a dia, através de
situações concretas. Cada seção descreve um ciclo de trabalho
completo.

## Adicionar uma norma nova

Este é o procedimento padrão, do zero até a norma publicada.

### 1. Catalogar

Abra `catalogo.json` e adicione uma entrada para a norma. Se pretende
convertê-la agora, inclua todos os campos e use
`"status": "convertida"`:

```json
"nbc-tg-27": {
  "titulo": "Ativo Imobilizado",
  "arquivo_original": "NBCTG27(R4).doc",
  "url_fonte": "https://www1.cfc.org.br/sisweb/SRE/docs/NBCTG27(R4).doc",
  "revisao": "R4",
  "data_publicacao": "2017-12-22",
  "status": "convertida"
}
```

Se é apenas uma referência conhecida, sem conversão planejada, basta o
título e o status:

```json
"nbc-tg-38": {
  "titulo": "Instrumentos Financeiros: Reconhecimento e Mensuração",
  "status": "pendente"
}
```

Detalhes em [04-catalogo.md](04-catalogo.md).

### 2. Baixar o `.doc`

```bash
python pipeline.py fetch nbc-tg-27
```

O arquivo é salvo em `data/raw/NBCTG27(R4).doc`. O log confirma o
tamanho em bytes.

### 3. Converter para HTML bruto

```bash
python pipeline.py convert nbc-tg-27
```

São gerados `data/bruto/nbc-tg-27.html` e
`data/bruto/nbc-tg-27.media/` com as imagens que o Pandoc extraiu.

### 4. Inspecionar o HTML bruto

Antes de escrever o override, olhe o que a conversão produziu.

```bash
less data/bruto/nbc-tg-27.html
```

Procure por:

- Linhas de lixo no topo das páginas (cabeçalhos que viraram texto).
- Tabelas que foram achatadas em um bloco único.
- Fluxogramas ou diagramas que viraram sequências de `<p>` soltos.
- Marcadores de tradução `{0&gt;...&lt;0}`.
- Itens numerados que viraram listas `<ol>`.

### 5. Escrever o override

Abra ou crie `data/overrides/nbc-tg-27.yaml`. Adicione apenas as
regras necessárias, com base no que você viu no passo anterior.

Um override mínimo, para uma norma sem problemas específicos, pode
não existir. O pipeline processa sem ele.

Um override com regras comuns:

```yaml
rules:
  - name: "remove cabeçalho fantasma"
    find: "^[¡¢£¤¥¦§¨©ª«¬®¯°±²³´µ¶·¸¹º»¼½¾¿À-ÿ\\s]{40,}$"
    replace: ""
    flags: [multiline]

ancoras:
  - id: "apendice-a"
    antes_de: "Apêndice A"

sumario:
  ids_manuais:
    "APÊNDICE A": "apendice-a"
```

Detalhes em [05-override.md](05-override.md).

### 6. Extrair imagens manuais, se houver

Se a norma tem fluxogramas que o Pandoc não extraiu, abra o `.doc` no
LibreOffice, exporte cada desenho como SVG, e salve em
`data/assets/nbc-tg-27/`. Depois escreva uma regra `rules` para
substituir o bloco quebrado pelo `<img>` correspondente.

### 7. Gerar o site

```bash
python pipeline.py build nbc-tg-27
```

O HTML final é gravado em `site/normas/nbc-tg-27/index.html`.

### 8. Revisar

Sirva o site localmente e abra a norma no navegador.

```bash
python -m http.server 8000
```

Acesse `http://localhost:8000/site/normas/nbc-tg-27/`.

Confira:

- O sumário linka corretamente.
- Os itens têm âncora e número visível.
- As imagens aparecem.
- As referências a outras normas apontam para o lugar certo.
- O cabeçalho exibe título, revisão e data.

Volte ao passo 5 se algo estiver errado, ajuste o override, e rode o
`build` de novo.

### 9. Rodar o build geral

Depois que a norma nova está correta, rode o build geral. Isso
atualiza as demais normas que referenciam a nova. Antes, os links
para ela apontavam para `pendente.html`. Agora apontam para a própria
norma.

```bash
python pipeline.py build
```

## Corrigir um problema no HTML final

Situação: uma norma já foi convertida, mas algum detalhe do HTML
final precisa de ajuste. Um parágrafo com formatação errada, uma
referência que não linkou, uma imagem que não apareceu.

### 1. Localizar o trecho

Encontre no HTML bruto a origem do problema.

```bash
grep -B2 -A2 'trecho com problema' data/bruto/nbc-tg-27.html
```

O comando mostra o trecho procurado com duas linhas de contexto antes
e depois. Isso revela como o Pandoc gerou o HTML em volta.

### 2. Escolher o mecanismo

Depende do problema.

**Dar um `id` a um elemento:** use `ancoras`.

```yaml
ancoras:
  - id: "vigencia"
    antes_de: "Vigência"
```

**Linkar uma entrada do sumário a um id existente:** use
`sumario.ids_manuais`.

```yaml
sumario:
  ids_manuais:
    "VIGÊNCIA": "vigencia"
```

**Substituir um trecho por outro:** use `rules`.

```yaml
rules:
  - name: "corrige formatação do termo"
    find: |
      <p><em>provisão</em></p>
    replace: |
      <p><strong>Provisão</strong></p>
```

### 3. Rodar o build

```bash
python pipeline.py build nbc-tg-27
```

### 4. Verificar o log

O log informa quantas substituições cada regra fez.

```
[nbc-tg-27] ✓  'corrige formatação do termo': 1 substituições
```

Se aparecer `0 substituições`, o `find` não casou. Volte ao passo 1 e
verifique o HTML bruto com mais cuidado. Detalhes em
[05-override.md](05-override.md).

## Converter várias normas de uma vez

Quando você tem várias normas catalogadas como `"convertida"` e quer
processá-las todas:

```bash
python pipeline.py fetch
python pipeline.py convert
python pipeline.py build
```

Cada comando sem argumento opera em todas as normas com esse status.

### Capturar o log

Em execuções com várias normas, o log fica longo. Vale gravá-lo em
arquivo para inspeção posterior.

```bash
python pipeline.py build 2>&1 | tee build.log
```

O `2>&1` redireciona erros para a saída padrão, e o `tee` grava
simultaneamente no arquivo e na tela.

### Filtrar o log

Depois da execução, alguns filtros são úteis.

Normas com problemas:

```bash
grep '⚠' build.log
```

Contagem total de entradas de sumário:

```bash
grep 'entradas do sumário' build.log | awk '{soma+=$2; n++} END {print n, "normas,", soma, "entradas"}'
```

Contagem de links internos corrigidos por fallback:

```bash
grep 'links internos corrigidos' build.log | awk '{soma+=$2; n++} END {print n, "normas,", soma, "links"}'
```

Verificar se houve exceção:

```bash
grep -c Traceback build.log
```

Deve retornar `0`.

### Supressão de perguntas

Se a build geral detectar arquivos órfãos em uma ou mais normas, ela
pergunta antes de apagar. Em execuções grandes, isso interrompe o
fluxo. Use a flag `-y` para suprimir todas as perguntas.

```bash
python pipeline.py build -y
```

Com a flag, arquivos órfãos são mantidos sem aviso. Se você preferir
que sejam apagados, apague-os manualmente depois.

## Atualizar uma norma republicada

Situação: o CFC republicou uma norma que você já converteu. O
arquivo em `url_fonte` mudou.

### 1. Detectar

Ao rodar `fetch` para a norma, o pipeline compara o hash:

```bash
python pipeline.py fetch nbc-tg-25
```

Saída:

```
[nbc-tg-25] baixando https://...
  ⚠  raw/nbc-tg-25: hash mudou!
     anterior: abc123...
     atual:    def456...
     O arquivo remoto mudou. Revise antes de continuar.
```

O pipeline não sobrescreve o `.doc` local. Ele apenas avisa.

### 2. Revisar a mudança

Antes de atualizar, é preciso entender o que mudou. Baixe o novo
`.doc` manualmente para uma pasta temporária e compare com o atual.

```bash
curl -o /tmp/novo.doc "https://www1.cfc.org.br/sisweb/SRE/docs/NBCTG25(R3).doc"
```

Converta o novo e o antigo para HTML e compare.

```bash
mkdir -p /tmp/antigo /tmp/novo
cp data/raw/NBCTG25(R2).doc /tmp/antigo/
cp /tmp/novo.doc /tmp/novo/

cd /tmp/antigo && soffice --headless --convert-to docx *.doc
cd /tmp/novo   && soffice --headless --convert-to docx *.doc

pandoc -f docx -t html5 /tmp/antigo/*.docx -o /tmp/antigo.html
pandoc -f docx -t html5 /tmp/novo/*.docx   -o /tmp/novo.html

diff /tmp/antigo.html /tmp/novo.html
```

A saída do `diff` mostra o que mudou na estrutura. Se for uma
alteração editorial pequena (correção de uma palavra, atualização de
data), a atualização é simples. Se for uma reorganização grande, o
override pode precisar de ajustes.

### 3. Aceitar a atualização

Se decidir atualizar, o procedimento depende do tipo de mudança.

**Se o nome do arquivo mudou** (por exemplo, de `NBCTG25(R2).doc`
para `NBCTG25(R3).doc`):

1. Edite `catalogo.json` e atualize `arquivo_original`, `url_fonte`,
   `revisao` e `data_publicacao`.
2. Apague o arquivo antigo em `data/raw/`.
3. Apague a entrada de hash correspondente em `data/manifest.json`,
   ou apague o arquivo inteiro para ser regenerado.

**Se o nome do arquivo não mudou:**

1. Apague a entrada `raw/<slug>` em `data/manifest.json`.
2. Rode `fetch` de novo. O arquivo é baixado e salvo, sobrescrevendo
   o antigo.

### 4. Reprocessar

```bash
python pipeline.py convert nbc-tg-25
python pipeline.py build nbc-tg-25
```

Inspecione o HTML bruto se necessário, ajuste o override, e repita.

### 5. Build geral

Se a norma é referenciada por outras, é possível que os links
precisem ser recalculados. Um `build` geral resolve.

```bash
python pipeline.py build
```

## Regenerar o site do zero

Se algo deu errado em `site/` e você quer reconstruir tudo a partir
das entradas:

```bash
rm -rf site/normas
python pipeline.py build
```

Isso apaga todo o conteúdo gerado das normas (não o `index.html` da
raiz, que fica fora de `site/normas/`). O `build` reconstrói cada
norma a partir de `data/bruto/` e dos overrides.

Se quiser apagar também o HTML bruto e reconstruir tudo desde o
`.doc`:

```bash
rm -rf site/normas
rm -rf data/bruto
python pipeline.py convert
python pipeline.py build
```

Nada em `data/raw/`, `data/overrides/`, `data/assets/`,
`catalogo.json` ou `dicionario.json` é afetado. Essas são as
entradas reais.

## Verificar integridade

Periodicamente, ou antes de publicar, confirme que os arquivos em
`site/` correspondem ao que o pipeline gerou.

```bash
python pipeline.py verify
```

Se algum arquivo foi editado fora do pipeline, o comando avisa. Se
tudo está íntegro, o log mostra `OK` para cada norma.

Detalhes em [09-reprodutibilidade.md](09-reprodutibilidade.md).