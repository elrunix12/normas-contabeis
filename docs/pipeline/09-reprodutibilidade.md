# 09 — Reprodutibilidade

Este arquivo descreve os mecanismos de verificação de integridade do
pipeline e as decisões de versionamento. O objetivo é permitir que
terceiros confirmem que a conversão entre o `.doc` original e o HTML
publicado foi fiel.

## O que é o `manifest.json`

O arquivo `data/manifest.json` guarda hashes SHA-256 de arquivos de
entrada e de saída. É gerado e mantido pelo pipeline. Não deve ser
editado à mão.

Estrutura:

```json
{
  "raw/nbc-tg-25": "abc123...",
  "bruto/nbc-tg-25": "def456...",
  "site/nbc-tg-25": "ghi789..."
}
```

- `raw/<slug>` — hash do `.doc` baixado.
- `bruto/<slug>` — hash do HTML gerado pelo Pandoc.
- `site/<slug>` — hash do HTML final gerado pela build.

Cada hash cobre o conteúdo do arquivo em bytes. Se um byte muda, o
hash muda.

## Por que hashes existem

O pipeline tem três objetivos com os hashes.

**Detectar mudanças no `.doc` original.** O CFC pode republicar uma
norma. Quando isso ocorre, o arquivo em `url_fonte` é substituído. O
comando `fetch` calcula o hash do arquivo baixado e compara com o
registrado. Se forem diferentes, avisa e não sobrescreve nada.

**Detectar edições manuais acidentais.** Se um arquivo em `site/` for
editado fora do pipeline, o comando `verify` aponta a divergência. Um
arquivo editado à mão é sobrescrito na próxima build, o que
silenciosamente desfaz o trabalho de quem editou. O verify torna isso
visível.

**Permitir auditoria.** Terceiros podem verificar a fidelidade da
conversão. Com o `.doc` original, o override, o código do pipeline e
o hash final, qualquer pessoa pode reconstruir o HTML e confirmar que
ele corresponde ao publicado.

## Verificação

O comando `verify` recalcula os hashes dos HTMLs gerados e compara
com o manifesto.

```bash
python pipeline.py verify
```

Saída em caso de sucesso:

```
[nbc-tg-25] OK (abc123def456…)
[nbc-tg-38] OK (bcd234efg567…)
```

Saída em caso de divergência:

```
  ⚠  site/nbc-tg-25: hash mudou!
     anterior: abc123...
     atual:    def456...
```

Para investigar, é útil comparar o arquivo atual com o que o pipeline
geraria agora.

```bash
python pipeline.py build nbc-tg-25
```

O build sobrescreve o arquivo com a versão atual. Se a intenção era
manter a edição manual, ela deveria estar no override, não no HTML
gerado.

## Quando o hash do `.doc` muda

O CFC republica normas periodicamente. Quando isso ocorre, o `fetch`
detecta a divergência e avisa.

Procedimento completo em [07-fluxo.md](07-fluxo.md), na seção
"Atualizar uma norma republicada". Resumo:

1. Investigar a mudança comparando o `.doc` antigo com o novo.
2. Decidir se atualiza.
3. Atualizar `catalogo.json` (revisão, data, nome do arquivo).
4. Remover a entrada de hash em `manifest.json`.
5. Rodar `fetch` de novo.
6. Revisar o HTML bruto, ajustar o override se necessário.
7. Rodar `convert` e `build`.
8. Rodar `build` geral, porque os links entre normas podem ter
   mudado.

## O que versionar no git

O repositório contém arquivos que são entradas do pipeline e arquivos
que são saídas. Ambos devem ser versionados.

### Versionar

### Não versionar

- `venv/` — ambiente virtual Python. Reconstruível a partir de
  `requirements.txt`.
- `data/bruto/` — HTML intermediário do Pandoc. Reconstruível a
  partir de `data/raw/`.
- `data/raw/` — os `.doc` originais. Reconstruíveis a partir das
  URLs em `catalogo.json`, desde que o CFC mantenha os arquivos
  disponíveis.

Arquivos adicionais que costumam aparecer e não devem ser
versionados:

- `build.log` — log de build.
- `.DS_Store`, `Thumbs.db` — metadados de sistema operacional.

**Saídas:**

- `site/` — o conteúdo publicado.
- `index.html` — a página inicial (está na raiz).

**Documentação:**

- `docs/` — este manual.
- `README.md` — a apresentação do repositório.

### Não versionar

- `venv/` — ambiente virtual Python. Reconstruível a partir de
  `requirements.txt`.

Arquivos adicionais que costumam aparecer e não devem ser
versionados:

- `build.log` — log de build.
- `.DS_Store`, `Thumbs.db` — metadados de sistema operacional.

### `.gitignore` sugerido

```
venv/
build.log
__pycache__/
*.pyc
.DS_Store
Thumbs.db
```

## Por que versionar as saídas

Versionar `site/` parece redundante. Se o pipeline pode gerar o
conteúdo a partir de `data/`, por que guardar o resultado?

Três motivos.

**Desacoplamento do pipeline.** Se o pipeline quebrar, ou se uma
dependência externa deixar de estar disponível, o site continua no
ar. O conteúdo publicado não depende de o pipeline rodar.

**Auditoria.** Os hashes em `manifest.json` só fazem sentido se os
arquivos correspondentes estiverem no repositório. Um terceiro pode
verificar que o HTML de `site/` corresponde ao hash registrado.

**Histórico de mudanças.** O git registra cada alteração no HTML.
Isso permite comparar versões, investigar quando uma regressão
apareceu, e reverter para um estado anterior se necessário.

## Reprodutibilidade

Uma build é reprodutível quando os mesmos inputs produzem os mesmos
outputs byte a byte. O pipeline busca essa propriedade.

Os inputs são:

- Os `.doc` em `data/raw/`. Como este diretório não é versionado, os
  arquivos precisam ser obtidos a partir das URLs em `catalogo.json`
  no momento da build.
- Os overrides em `data/overrides/`.
- Os assets em `data/assets/`.
- O código em `pipeline.py`.
- O catálogo em `catalogo.json`.
- As versões das dependências (LibreOffice, Pandoc, bibliotecas
  Python).

Se qualquer um desses muda, o output pode mudar. Isso significa que a
reprodutibilidade é garantida dentro de um ambiente controlado.

Na prática:

- Se você rodar `build` duas vezes seguidas no mesmo ambiente, o
  HTML final é idêntico.
- Se você mudar um override e rodar `build`, o HTML muda apenas nos
  pontos afetados pela mudança.
- Se você mudar a versão do Pandoc, o HTML pode mudar mesmo sem
  nenhuma alteração em overrides.

O `verify` detecta divergências, mas não as classifica. Se o hash
mudou, é preciso investigar se foi por mudança intencional ou por
alteração de ambiente.

## Verificação externa

Um terceiro pode reproduzir a build da seguinte forma.

1. Clonar o repositório.
2. Instalar as dependências conforme
   [02-instalacao.md](02-instalacao.md).
3. Rodar `python pipeline.py fetch` para baixar os `.doc`. Este passo
   depende de o CFC manter os arquivos disponíveis nas URLs
   registradas em `catalogo.json`.
4. Rodar `python pipeline.py verify`.

Se todos os arquivos passam, o conteúdo publicado corresponde aos
hashes registrados.

Para verificar também a fidelidade da conversão:

1. Rodar `python pipeline.py convert` para todas as normas.

2. Comparar os hashes de `bruto/<slug>` com os registrados no
   manifesto.

   ```bash
   python pipeline.py verify
   ```

3. Rodar `python pipeline.py build` e comparar os hashes de
   `site/<slug>`.

Divergências nos hashes de `bruto/` indicam diferenças de versão do
LibreOffice ou do Pandoc. Divergências em `site/` indicam diferenças
no pipeline ou nos overrides.

## Observação sobre versões

O manifesto registra hashes, não versões das ferramentas. Se um
terceiro usa uma versão diferente de LibreOffice ou Pandoc, os hashes
do HTML bruto provavelmente vão divergir. Os hashes do HTML final
podem ou não divergir, dependendo do que a diferença de versão afeta.

Para auditoria estrita, o ideal é registrar as versões usadas. Isso
não é feito atualmente. Se necessário, é possível adicionar um campo
de metadados no manifesto, com as versões de `python`, `soffice` e
`pandoc` no momento da build.