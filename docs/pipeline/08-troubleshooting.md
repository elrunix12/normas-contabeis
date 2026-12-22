# 08 — Troubleshooting

Este arquivo descreve os problemas mais comuns ao operar o pipeline,
com sintoma, causa e solução. Está organizado por área.

## Build

### Uma regra não casou

**Sintoma.** No log de `build`:

```
[nbc-tg-25] ⚠  'remove cabeçalho fantasma': 0 substituições (não casou)
```

**Causa.** O `find` da regra não encontrou correspondência no HTML
bruto. Isso acontece quando o HTML real difere do que foi suposto.

**Solução.**

1. Abra o HTML bruto:

   ```bash
   less data/bruto/nbc-tg-25.html
   ```

2. Procure o trecho que a regra deveria casar.

3. Compare com o `find`. As diferenças mais comuns:

   - Quebras de linha dentro do trecho.
   - Tags adicionais (`<em>`, `<strong>`, `<span>`) que o Pandoc
     inseriu.
   - Entidades HTML (`&amp;`, `&lt;`, `&nbsp;`) no lugar de
     caracteres.
   - Espaços em branco no início ou fim do parágrafo.

4. Ajuste o `find` para cobrir a variação. Se o problema é quebra de
   linha, adicione `flags: [dotall]`. Se é espaço, use `\s+` no lugar
   de um espaço literal.

### Um item não tem âncora

**Sintoma.** Um item numerado não recebe `id="item-N"` no HTML final.
Links para esse item não funcionam.

**Causa.** A numeração do item é diferente do esperado, ou o item está
em uma estrutura que o pipeline não reconhece.

**Solução.**

1. Verifique como o item aparece no HTML bruto:

   ```bash
   grep -o '<p>[0-9]*\.[^<]*' data/bruto/nbc-tg-25.html | head
   ```

2. Compare com os padrões que o pipeline reconhece. Os formatos
   aceitos são:

   - `<p>N. texto</p>`
   - `<p><strong>N</strong> texto</p>`
   - `<ol type="1">` com `<li>` numerados (convertido automaticamente)
   - Prefixos alfabéticos: `B18`, `C3.2`
   - Prefixo `SP` (Structure Principles): `SP1.1`

3. Se o formato é outro, adicione uma regra em `rules` para
   reescrever o padrão. Por exemplo:

   ```yaml
   rules:
     - name: "converte numeração alternativa"
       find: |
         <p>\[(\d+)\] texto
       replace: |
         <p>\1. texto
   ```

### Um item perdeu o número

**Sintoma.** O item tem `id="item-N"`, mas o texto no HTML não começa
com o número. Exemplo:

```html
<p id="item-2">Esta norma não se aplica a instrumentos...</p>
```

**Causa.** O número do item estava dentro de um elemento anterior
(geralmente uma versão revogada do mesmo item, com `<del>`), e o
parágrafo vigente ficou sem número.

**Solução.** O pipeline já corrige isso automaticamente na etapa
`restaurar_numeros`. Verifique se o log indica a correção:

```
[nbc-tg-25] 1 números de item restaurados
```

Se o número continua faltando, verifique o HTML bruto para entender
o padrão real. Pode ser um caso que o pipeline ainda não cobre.

### Referência cruzada não linkou

**Sintoma.** Um texto que deveria virar link para outra norma
permanece como texto puro. Exemplo: `NBC TG 38` sem `<a>` em volta.

**Causa.** A norma referenciada não está no catálogo, ou o formato da
referência é diferente do que o pipeline reconhece.

**Solução.**

1. Verifique o log:

   ```
   [nbc-tg-25] ⚠  4 normas não catalogadas: nbc-tg-11, nbc-tg-17, nbc-tg-30, nbc-tg-38
   [nbc-tg-25] 3 links pra normas pendentes (fallback)
   ```

   A primeira linha mostra **quais** normas referenciadas não estão no
   catálogo (lista por nome). A segunda mostra **quantos** links foram
   gerados para `pendente.html`, mas não lista quais normas — só a
   contagem.

2. Se a norma aparece na lista de "não catalogadas", ela não está no
   catálogo. Adicione-a como `"pendente"` e o link passa a funcionar
   na próxima build (apontando para `../pendente.html#<slug>`).

3. Se a norma **está** no catálogo (pendente ou convertida), mas o
   HTML final não tem link, o formato da referência não é reconhecido
   pelo pipeline. Os formatos cobertos são:

   - `NBC TG 38`
   - `NBC TG 38, 39 e 40` (lista)
   - `NBC TG 38, item 5`
   - `item 5 da NBC TG 38`
   - `NBC TG ESTRUTURA CONCEITUAL`

4. Se o formato é outro, é possível que precise ser ajustado no
   pipeline, não no override.

### Link interno não funciona

**Sintoma.** Um link do tipo `href="#item-14"` não rola até o item 14
ao ser clicado.

**Causa.** O `id="item-14"` não existe no documento, ou existe em
outro lugar.

**Solução.** O pipeline já corrige esse caso automaticamente na etapa
`reparar_links_internos`. Se o link aponta para `#item-3-1-1` e esse
id não existe, ele tenta `#item-3-1`, depois `#item-3`, até encontrar
um id que existe.

Verifique no log:

```
[nbc-tg-25] 3 links internos corrigidos por fallback
```

Se o link continua quebrado, é porque nem o id original nem nenhum
ancestral existe. Nesse caso, verifique o HTML bruto para entender
como o item está numerado e ajuste as âncoras.

### Sumário com entradas sem link

**Sintoma.** No log:

```
[nbc-tg-25] ⚠  sem link: OBJETIVO
[nbc-tg-25] ⚠  sem link: APÊNDICE A
```

E no HTML final, o título aparece sem `<a>` em volta.

**Causa.** A entrada do sumário não tem número de item (segunda
coluna vazia), e não há correspondência em `sumario.ids_manuais`.

**Solução.**

1. Identifique o `id` existente no documento para o qual essa entrada
   deve apontar. Pode ser um `id` de item (`item-14`), um id de
   heading gerado automaticamente (`objetivo`), ou um id criado por
   `ancoras`.

2. Adicione uma entrada em `sumario.ids_manuais`:

   ```yaml
   sumario:
     ids_manuais:
       "OBJETIVO": "objetivo"
       "APÊNDICE A": "apendice-a"
   ```

3. Se o id ainda não existe, crie-o primeiro com uma entrada em
   `ancoras`:

   ```yaml
   ancoras:
     - id: "apendice-a"
       antes_de: "Apêndice A"
   ```

## Override

### Arquivo YAML não é carregado

**Sintoma.** O log do `build` não mostra as regras do override. Nada é
substituído.

**Causa.** O arquivo tem erro de sintaxe YAML, ou o nome do arquivo
não corresponde ao slug da norma.

**Solução.**

1. Confirme que o arquivo está em `data/overrides/<slug>.yaml`, com o
   slug exato (sem zero à esquerda).

2. Valide o YAML com um parser:

   ```bash
   python -c "import yaml; yaml.safe_load(open('data/overrides/nbc-tg-25.yaml'))"
   ```

   Se houver erro, a mensagem aponta a linha e a coluna.

3. Erros comuns em YAML:

   - Indentação com tabs em vez de espaços.
   - Dois-pontos sem espaço depois (`find:` e não `find :`).
   - Strings com caracteres especiais não escapados.
   - Falta de `-` antes de cada item de uma lista.

### Expressão regular inválida

**Sintoma.** A build falha com `re.error` ou similar.

**Causa.** A expressão regular tem sintaxe inválida.

**Solução.** A mensagem de erro do Python aponta a posição exata do
problema. Os casos mais comuns:

- Parêntese desbalanceado.
- Colchete não fechado.
- `\` no fim da expressão.
- Backslash simples no YAML (precisa ser `\\`).

Se a expressão é longa, é útil testá-la isoladamente antes de colocar
no override:

```bash
python -c "
import re
p = re.compile(r'SEU_PADRAO_AQUI')
print(bool(p.search('texto de teste')))
"
```

### Escape esquecido no YAML

**Sintoma.** A regra não casa com nada, mesmo com o `find` parecendo
correto.

**Causa.** O YAML processou uma sequência de escape antes de a
expressão chegar ao Python. O `\s` virou `s`, o `\d` virou `d`.

**Solução.** Use `\\s`, `\\d`, `\\w`, `\\b` no lugar de `\s`, `\d`,
`\w`, `\b`. Ou troque a notação de string comum para bloco:

```yaml
# Errado
find: "^\s*texto"

# Certo
find: "^\\s*texto"

# Também certo (bloco preserva escapes)
find: |
  ^\s*texto
```

## Conversão

### Pandoc falha ao converter

**Sintoma.** Log:

```
[nbc-tg-25] ERRO: Pandoc falhou: ...
```

**Causa.** O `.docx` intermediário tem algo que o Pandoc não
consegue processar, ou o Pandoc não está instalado corretamente.

**Solução.**

1. Confirme que o Pandoc está no `PATH`:

   ```bash
   which pandoc
   pandoc --version
   ```

2. Execute o Pandoc manualmente para ver a mensagem completa:

   ```bash
   soffice --headless --convert-to docx --outdir /tmp data/raw/NBCTG25(R2).doc
   pandoc -f docx -t html5 /tmp/NBCTG25\(R2\).docx -o /tmp/teste.html
   ```

3. A mensagem de erro costuma apontar o problema específico. Se for
   um caractere ou uma estrutura, é possível contornar com opções do
   Pandoc.

### LibreOffice falha ao converter

**Sintoma.** Log:

```
[nbc-tg-25] ERRO: LibreOffice falhou: ...
```

**Causa.** O `soffice` não está no `PATH`, ou já está em execução em
outra instância, ou o `.doc` está corrompido.

**Solução.**

1. Confirme que o `soffice` está no `PATH`:

   ```bash
   which soffice
   ```

2. Se o erro mencionar algo sobre instância em execução, encerre
   processos remanescentes:

   ```bash
   pkill -f soffice
   ```

3. Teste a conversão manualmente:

   ```bash
   soffice --headless --convert-to docx --outdir /tmp data/raw/NBCTG25(R2).doc
   ```

## Mídia

### Imagem não aparece no HTML final

**Sintoma.** A página gerada tem `<img src="media/...">`, mas a
imagem não carrega no navegador.

**Causa.** O arquivo não existe em `site/normas/<slug>/media/`.

**Solução.**

1. Verifique se o arquivo está na pasta:

   ```bash
   ls site/normas/nbc-tg-25/media/
   ```

2. Se não está, verifique as duas origens possíveis:

   - `data/bruto/nbc-tg-25.media/media/` — imagens extraídas pelo
     Pandoc.
   - `data/assets/nbc-tg-25/` — imagens manuais.

3. Se a imagem é manual, confirme que está em `data/assets/<slug>/`
   (não em `site/normas/<slug>/media/`). O pipeline copia o conteúdo
   dessas duas origens para `site/normas/<slug>/media/`; arquivos
   nessa pasta que não vierem de nenhuma das duas são tratados como
   órfãos e perguntados antes de apagar.

### Aviso sobre arquivos órfãos

**Sintoma.** Log:

```
  ⚠  arquivos em site/normas/nbc-tg-25/media não serão regenerados:
       - arvore-decisao.svg
     Apagar esses arquivos? [s/N]
```

**Causa.** Existe um arquivo em `site/normas/<slug>/media/` que não
será regenerado pela build atual. Isso significa que o arquivo não
veio nem do Pandoc nem de `data/assets/`.

**Solução.**

1. Se o arquivo é intencional, mova-o para
   `data/assets/<slug>/`. A próxima build copia de lá.

2. Se é resíduo, responda `s` para apagar.

3. Para suprimir a pergunta em builds futuras sem apagar nada, rode
   com `-y`. Os arquivos são mantidos sem aviso.

## Site

### Links entre normas apontam para pendente.html

**Sintoma.** Uma referência como `NBC TG 38` linka para
`../pendente.html#nbc-tg-38` em vez de para a norma.

**Causa.** A norma destino está com `status: "pendente"` no catálogo.

**Solução.** Converta a norma e mude o status para `"convertida"`.
Rode o `build` de todas as normas que a referenciam.

```bash
python pipeline.py build
```

O build geral recalcula os links em todas as normas.

### Página de pendentes vazia

**Sintoma.** `site/normas/pendente.html` mostra "Nenhuma norma
pendente no catálogo", mesmo havendo normas não convertidas.

**Causa.** As normas não convertidas não estão catalogadas. A página
é gerada a partir do catálogo, não do que existe em `site/`.

**Solução.** Adicione as normas faltantes ao `catalogo.json` com
`"status": "pendente"`. Detalhes em [04-catalogo.md](04-catalogo.md).

## Verificação

### Hash mudou no verify

**Sintoma.** Log do `verify`:

```
  ⚠  site/nbc-tg-25: hash mudou!
     anterior: abc123...
     atual:    def456...
```

**Causa.** O HTML gerado foi editado depois da última build, ou
alguma transformação automática mudou de comportamento.

**Solução.**

1. Compare o HTML atual com o que o pipeline geraria:

   ```bash
   python pipeline.py build nbc-tg-25
   ```

   O build sobrescreve o arquivo com a versão atual do pipeline.

2. Se o hash continua divergente, inspecione o HTML para entender o
   que mudou. Pode ser uma edição manual feita antes, ou um bug na
   versão atual do pipeline.

3. Se a edição manual foi intencional, o correto é movê-la para o
   override, e não deixá-la no HTML gerado.