# Pipeline — Índice

O pipeline converte os arquivos `.doc` das Normas Brasileiras de
Contabilidade, publicados pelo CFC, em um site estático navegável.

Cada norma é processada individualmente: passa por conversão para HTML,
recebe correções específicas definidas em um arquivo de override e
sofre transformações automáticas (âncoras por item, sumário clicável,
links entre normas). O resultado é gravado como arquivos estáticos em
`site/`, sem dependência de servidor de aplicação.

## Fluxo resumido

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
[site/normas/<slug>/index.html]   ← uma por norma
[site/normas/pendente.html]       ← view do catálogo
[site/normas/todas.html]          ← view do catálogo
[site/indice-busca.json]          ← agregado de todas as normas
```

Além desses arquivos gerados pelo pipeline, o site tem páginas
estáticas na raiz (`index.html`, `sobre.html`,
`faq.html`, `busca.html`) e assets manuais em `site/css/`,
`site/js/`, `site/img/` e `site/dicionario.json`.

## Para quem é este manual

Para quem precisa entender, operar ou auditar o pipeline:

- O autor do projeto, retomando o trabalho após um período sem contato.
- Terceiros que queiram reproduzir a conversão a partir dos arquivos
  originais do CFC.
- Qualquer pessoa avaliando a fidelidade entre a fonte (`.doc`) e a
  saída (HTML do site).

## Como ler

O manual está dividido em quatro blocos.

### Entender

Decisões de projeto e estrutura do repositório.

- [01-conceitos.md](01-conceitos.md) — por que o pipeline funciona
  desta forma
- [02-instalacao.md](02-instalacao.md) — dependências e instalação
- [03-estrutura.md](03-estrutura.md) — mapa das pastas e arquivos

### Usar

Operação do dia a dia.

- [04-catalogo.md](04-catalogo.md) — como catalogar normas
- [05-override.md](05-override.md) — como corrigir problemas por norma
- [06-comandos.md](06-comandos.md) — referência dos comandos de linha de
  comando
- [07-fluxo.md](07-fluxo.md) — ciclo completo de trabalho

### Resolver problemas

- [08-troubleshooting.md](08-troubleshooting.md) — sintomas, causas e
  soluções

### Auditar

- [09-reprodutibilidade.md](09-reprodutibilidade.md) — hashes, git e
  verificação da build