# 04 — Catálogo

O catálogo é o arquivo `catalogo.json`, na raiz do repositório. Ele
lista todas as normas que o pipeline conhece e guarda os metadados de
cada uma. É a primeira coisa a ser editada quando se adiciona uma
norma nova ao projeto.

## Por que existe

O pipeline precisa responder a várias perguntas durante a execução:

- Quais normas processar quando um comando é executado sem argumento.
- Qual é o arquivo `.doc` de uma norma e onde baixá-lo.
- Se uma norma referenciada no texto de outra já foi convertida, para
  decidir como linká-la.
- Qual é o título oficial, a revisão e a data de publicação, para
  preencher o cabeçalho da página.

Todas essas respostas ficam no catálogo. Sem ele, o pipeline não sabe
quais normas existem.

## Estrutura

O catálogo é um objeto JSON. Cada chave é o slug da norma. Cada valor
contém os metadados.

```json
{
  "nbc-tg-25": {
    "titulo": "Provisões, Passivos Contingentes e Ativos Contingentes",
    "arquivo_original": "NBCTG25(R2).doc",
    "url_fonte": "https://www1.cfc.org.br/sisweb/SRE/docs/NBCTG25(R2).doc",
    "revisao": "R2",
    "data_publicacao": "2017-11-24",
    "status": "convertida"
  },
  "nbc-tg-38": {
    "titulo": "Instrumentos Financeiros: Reconhecimento e Mensuração",
    "status": "pendente"
  }
}
```

## Campos

**`titulo`** — título oficial da norma, como publicado pelo CFC. Usado
no cabeçalho da página gerada. Obrigatório.

**`arquivo_original`** — nome do arquivo `.doc` como ele aparece em
`data/raw/`. Deve corresponder exatamente ao nome publicado pelo CFC,
incluindo a revisão entre parênteses. Por exemplo:
`NBCTG25(R2).doc`. Obrigatório para normas com `status: "convertida"`.

**`url_fonte`** — URL do `.doc` no site do CFC. Usado pelo comando
`fetch` para baixar o arquivo, e exibido como link no cabeçalho da
página. Obrigatório para normas com `status: "convertida"`.

**`revisao`** — versão da norma: `R1`, `R2`, `R3` etc. Extraída do
nome do arquivo original. Aparece no cabeçalho.

**`data_publicacao`** — data de publicação no formato ISO
(`AAAA-MM-DD`). Aparece no cabeçalho.

**`status`** — `"convertida"` ou `"pendente"`. Determina como o
pipeline trata a norma.

## Os dois status

**`"convertida"`** — a norma já passou pelo pipeline ao menos uma vez.
Tem `.doc` em `data/raw/`, HTML gerado em `site/normas/<slug>/`. Os
comandos `fetch`, `convert` e `build` sem argumento processam apenas
normas com este status.

**`"pendente"`** — a norma está catalogada, mas ainda não foi
processada. Pode ser uma norma que você pretende converter no futuro,
ou apenas uma referência conhecida presente em outras normas. A única
coisa que o pipeline faz com normas pendentes é gerar entradas em
`site/normas/pendente.html` e criar links apontando para essa página
quando encontra referências a ela.

Uma norma sem `.doc` baixado, sem `arquivo_original` e sem
`url_fonte` pode estar catalogada apenas com `titulo` e `status`. É o
caso mais comum ao adicionar normas de referência.

## Slugs

O slug é a chave usada no JSON e o nome da pasta em
`site/normas/<slug>/`. Segue um formato fixo:

- `nbc-tg-N` para normas numeradas. Exemplos: `nbc-tg-1`,
  `nbc-tg-25`, `nbc-tg-900`.
- `nbc-tg-estrutura-conceitual` para a NBC TG Estrutura Conceitual.

**Não use zero à esquerda.** É `nbc-tg-6`, não `nbc-tg-06`. O
pipeline normaliza chaves com zero à esquerda para a forma sem zero
ao carregar o catálogo, mas a pasta gerada em `site/normas/` seguirá
o formato sem zero. Manter a consistência no catálogo evita
confusão.

## Como adicionar uma norma

Para catalogar uma norma nova, edite `catalogo.json` e adicione uma
entrada. Se você pretende convertê-la agora, inclua todos os campos e
use `"status": "convertida"`. Se é apenas uma referência conhecida,
basta o título e `"status": "pendente"`.

Exemplo de norma a converter:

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

Exemplo de norma apenas referenciada, sem conversão planejada ainda:

```json
"nbc-tg-38": {
  "titulo": "Instrumentos Financeiros: Reconhecimento e Mensuração",
  "status": "pendente"
}
```

Depois de editar o arquivo, os comandos do pipeline já enxergam a
mudança. Não há necessidade de regenerar nada antes de rodar o
comando seguinte.

## Como o pipeline usa o catálogo

**`fetch`, `convert` e `build`** — processam normas com
`status: "convertida"`. Se um slug específico for passado como
argumento, processam apenas ele, independente do status.

**`report`** — conta quantas normas estão em cada status e lista as
normas mais referenciadas pelas já convertidas.

**Linkagem entre normas** — quando o pipeline encontra o texto
`NBC TG 38` no conteúdo de outra norma, consulta o catálogo e decide:

- Norma existe e está convertida: gera link para
  `../nbc-tg-38/index.html`.
- Norma existe e está pendente: gera link para
  `../pendente.html#nbc-tg-38`.
- Norma não está no catálogo: mantém o texto puro e registra um aviso
  no log.

**Página de pendentes** — gerada automaticamente em
`site/normas/pendente.html`, lista todas as normas com
`status: "pendente"`. Cada uma recebe um `id` correspondente ao slug,
para permitir links diretos da forma `../pendente.html#nbc-tg-38`.

## Normas não catalogadas

Quando uma norma é referenciada no conteúdo mas não está no catálogo,
o pipeline não gera link. Ela aparece no log da build como parte da
lista de normas não catalogadas, no formato:

```
⚠  3 normas não catalogadas: nbc-tg-11, nbc-tg-17, nbc-tg-38
```

Essa lista é um indicador de quais normas convém catalogar, mesmo que
apenas com `status: "pendente"`. Ao catalogá-las, os links passam a
funcionar automaticamente na próxima build.