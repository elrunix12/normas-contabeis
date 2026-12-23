# Normas Brasileiras de Contabilidade

Um site para consultar as Normas Brasileiras de Contabilidade (NBCs) em HTML, com navegação entre itens e normas, busca integrada e recursos de leitura.

**[Acessar o site](https://elrunix12.github.io/summarium/)**

O repositório reúne o site e o pipeline que transforma os documentos originais publicados pelo Conselho Federal de Contabilidade (CFC) em páginas HTML navegáveis.

## Motivação

As normas publicadas pelo CFC são distribuídas em formatos voltados principalmente à leitura e à impressão, como `.doc` e `.pdf`. Nesses arquivos, a navegação entre normas e itens é limitada: para consultar uma referência, o leitor frequentemente precisa abrir outro documento e localizar manualmente o trecho indicado.

O projeto busca facilitar essa consulta. Os documentos originais são convertidos para HTML, preservando a redação normativa e acrescentando recursos de navegação que tornam o conteúdo mais fácil de localizar e relacionar.

## O site

Cada norma convertida é apresentada em uma página própria. Entre os recursos disponíveis estão:

- Sumário clicável, com acesso direto aos itens e seções.
- Âncoras para itens numerados, permitindo compartilhar links para trechos específicos.
- Links automáticos entre referências a itens e a outras normas.
- Busca pelo conteúdo das normas convertidas.
- Páginas para consultar as normas já convertidas, as pendentes e o catálogo completo.
- Identificação da norma com título, revisão, data de publicação e fonte.
- Modo projetor e alternância entre tema claro e escuro.
- Wiki com a documentação do pipeline.

## Acessibilidade

O conteúdo normativo é gerado em HTML e pode ser lido sem depender de JavaScript. Os números dos itens, o sumário e os links internos já estão presentes no documento final. Recursos de conveniência, como tema, modo projetor, menu para telas pequenas e busca, utilizam JavaScript, mas sua ausência não impede a leitura das normas.

## Como o projeto funciona

O site é o produto; o pipeline é a ferramenta que gera o conteúdo normativo. Em linhas gerais, o processo é:

```text
Documento original do CFC (.doc)
          ↓
LibreOffice (.doc → .docx)
          ↓
Pandoc (.docx → HTML bruto)
          ↓
Pipeline Python (correções e transformações)
          ↓
Página HTML da norma
```

O pipeline aplica transformações comuns — como estruturar itens numerados, criar âncoras e links entre referências — e permite correções específicas por norma por meio de arquivos de override. Também gera as páginas de normas pendentes e do catálogo, além do índice utilizado pela busca.

O pipeline não gera o site inteiro. As páginas institucionais e os recursos visuais e de interação do site são mantidos separadamente. A organização dos arquivos e os limites entre conteúdo gerado e conteúdo mantido manualmente estão descritos em [Estrutura do repositório](docs/pipeline/03-estrutura.md).

O processo foi projetado para ser reproduzível: os arquivos relevantes são identificados por hashes SHA-256, e o comando de verificação permite conferir se os HTMLs publicados correspondem aos resultados registrados. As decisões e os limites dessa verificação estão em [Reprodutibilidade](docs/pipeline/09-reprodutibilidade.md).

## Documentação

A documentação técnica completa está em [`docs/pipeline/`](docs/pipeline/indice.md) e também pode ser consultada pela [wiki do site](https://elrunix12.github.io/summarium/wiki.html#indice).

- [Conceitos e decisões de projeto](docs/pipeline/01-conceitos.md)
- [Instalação e ambiente](docs/pipeline/02-instalacao.md)
- [Estrutura do repositório](docs/pipeline/03-estrutura.md)
- [Catálogo de normas](docs/pipeline/04-catalogo.md)
- [Overrides e correções por norma](docs/pipeline/05-override.md)
- [Comandos do pipeline](docs/pipeline/06-comandos.md)
- [Fluxos de trabalho](docs/pipeline/07-fluxo.md)
- [Solução de problemas](docs/pipeline/08-troubleshooting.md)
- [Reprodutibilidade e verificação](docs/pipeline/09-reprodutibilidade.md)

Para começar a operar o pipeline, consulte [Instalação](docs/pipeline/02-instalacao.md) e [Comandos](docs/pipeline/06-comandos.md). O procedimento completo para adicionar uma norma está em [Fluxos de trabalho](docs/pipeline/07-fluxo.md).

## Fonte dos dados e estado do projeto

Os documentos utilizados como entrada são obtidos diretamente do site do CFC, a partir das URLs registradas em `catalogo.json`. Os arquivos originais não são armazenados no Git; podem ser baixados novamente enquanto permanecerem disponíveis nas fontes oficiais. O manifesto registra seus hashes para permitir a identificação de alterações.

O projeto está em desenvolvimento e a conversão das normas é incremental. As normas ainda não convertidas aparecem na página de pendentes, com referência ao documento original no CFC. O catálogo completo também permite consultar as normas já convertidas e as que ainda aguardam conversão.

<a id="notas-legais"></a>

## Notas legais

### Independência

Este projeto é independente. Não possui vínculo, patrocínio, aprovação, parceria ou qualquer forma de afiliação com o Conselho Federal de Contabilidade (CFC), com o Comitê de Pronunciamentos Contábeis (CPC), ou com qualquer outra entidade contábil, órgão público, instituição de ensino ou empresa.

O projeto não é mantido, financiado nem endossado por nenhuma dessas entidades.

### Natureza do conteúdo

Os textos das Normas Brasileiras de Contabilidade são atos oficiais emitidos pelo CFC, conforme o Artigo 8º, inciso IV, da Lei nº 9.610/98 (Lei de Direitos Autorais).

Este projeto converte esses textos para HTML e adiciona recursos de navegação. O conteúdo normativo em si permanece fiel ao original publicado pelo CFC.

### Projeto voluntário

Este projeto é mantido de forma voluntária, sem fins comerciais. Não há cobrança pelo acesso, não há publicidade, não há venda de dados e não há patrocínio comercial.

### Precisão e limitações

A conversão entre `.doc` e HTML é feita por software, com curadoria manual em pontos específicos. Erros de conversão, omissões ou divergências podem ocorrer, sobretudo em normas ainda em fase de ajuste.

Este site não substitui a leitura das normas em suas fontes oficiais. Para qualquer uso oficial, jurídico, contábil ou regulatório, consulte o texto publicado pelo CFC.

Em caso de divergência entre o conteúdo deste site e o arquivo original publicado pelo CFC, o arquivo original prevalece.

### Correções

Se você encontrar um erro, uma divergência ou uma omissão, contribuições são bem-vindas. Abra uma issue no repositório descrevendo o problema.
