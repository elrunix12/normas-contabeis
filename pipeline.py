#!/usr/bin/env python3
"""
pipeline.py — Construtor do site NBC

Comandos:
    fetch    [slug...]   baixa .doc do CFC, confere hash
    convert  [slug...]   .doc -> HTML bruto
    build    [slug...]   aplica overrides, gera HTML final
    build -y [slug...]   idem, sem perguntar sobre órfãos
    verify   [slug...]   confere hashes dos HTMLs gerados
    report               relatório geral

Sem slug, opera em todas as normas com status="convertida" no catalogo.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Any

import yaml
import requests
from bs4 import BeautifulSoup


# ---------------------------------------------------------------------------
# Caminhos
# ---------------------------------------------------------------------------

RAIZ = Path(__file__).parent.resolve()
DATA = RAIZ / "data"
RAW = DATA / "raw"
BRUTO = DATA / "bruto"
OVERRIDES = DATA / "overrides"
ASSETS = DATA / "assets"
LAYOUT = DATA / "layout"
LAYOUT_HEADER = LAYOUT / "header.html"
LAYOUT_FOOTER = LAYOUT / "footer.html"
MANIFEST = DATA / "manifest.json"

SITE = RAIZ / "site"
NORMAS = SITE / "normas"

CATALOGO = RAIZ / "catalogo.json"
DICIONARIO = RAIZ / "dicionario.json"

INTERATIVO = True


# ---------------------------------------------------------------------------
# Utilitários
# ---------------------------------------------------------------------------

def sha256(valor: str | bytes) -> str:
    """Calcula o hash SHA-256 de um texto ou bytes para verificar integridade."""
    if isinstance(valor, str):
        valor = valor.encode("utf-8")
    return hashlib.sha256(valor).hexdigest()


def log(slug: str, msg: str) -> None:
    """Exibe mensagens padronizadas no terminal indicando a norma atual."""
    print(f"[{slug}] {msg}")


def ler_json(caminho: Path, default: Any = None) -> Any:
    """Lê um arquivo JSON com segurança; retorna o valor padrão se não existir."""
    if not caminho.exists():
        return default if default is not None else {}
    return json.loads(caminho.read_text(encoding="utf-8"))


def escrever_json(caminho: Path, dados: Any) -> None:
    """Salva dados em formato JSON criando as pastas necessárias."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(
        json.dumps(dados, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _tem_comando(nome: str) -> bool:
    """Verifica se um programa externo (ex: soffice, pandoc) está instalado."""
    return shutil.which(nome) is not None


def _perguntar_sn(pergunta: str, padrao: bool = False) -> bool:
    """Faz uma pergunta de Sim/Não no terminal (respeita a flag -y)."""
    if not INTERATIVO:
        return padrao
    sufixo = "[S/n]" if padrao else "[s/N]"
    try:
        resp = input(f"{pergunta} {sufixo} ").strip().lower()
    except EOFError:
        return padrao
    if not resp:
        return padrao
    return resp in ("s", "sim", "y", "yes")


def _slugify(texto: str) -> str:
    """Transforma um título em um identificador amigável para URL/id."""
    texto = unicodedata.normalize("NFKD", texto)
    texto = texto.encode("ascii", "ignore").decode("ascii")
    texto = texto.lower()
    texto = re.sub(r"[^a-z0-9\s-]", "", texto)
    texto = re.sub(r"\s+", "-", texto.strip())
    return texto


def _normalizar_slug(slug: str) -> str:
    """
    Normaliza slugs de NBC TG (remove zero à esquerda).
      'nbc-tg-01' → 'nbc-tg-1'
      'nbc-tg-1'  → 'nbc-tg-1'
      'nbc-tg-25' → 'nbc-tg-25'
      'nbc-tg-estrutura-conceitual' → inalterado
    """
    m = re.match(r"^nbc-tg-0*(\d+)$", slug)
    if m:
        return f"nbc-tg-{int(m.group(1))}"
    return slug


def _carregar_catalogo() -> dict:
    """Lê catalogo.json e normaliza chaves (nbc-tg-01 → nbc-tg-1)."""
    bruto = ler_json(CATALOGO)
    return {_normalizar_slug(slug): info for slug, info in bruto.items()}


def _anchor_id(numero: str) -> str:
    """
    Converte número de item em id de anchor.
      '5'     → 'item-5'
      '1.1'   → 'item-1-1'
      'B18'   → 'item-b18'
      'SP1.2' → 'item-sp1-2'
      'C3.2'  → 'item-c3-2'
    """
    return "item-" + numero.replace(".", "-").lower()


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------

class Manifest:
    """Gerencia os hashes dos arquivos para detectar alterações inesperadas."""
    def __init__(self, caminho: Path = MANIFEST):
        self.caminho = caminho
        self.dados = ler_json(caminho, default={})

    def set(self, chave: str, valor: str) -> None:
        self.dados[chave] = valor

    def get(self, chave: str) -> str | None:
        return self.dados.get(chave)

    def salvar(self) -> None:
        escrever_json(self.caminho, self.dados)

    def conferir(self, chave: str, atual: str, contexto: str) -> bool:
        anterior = self.get(chave)
        if anterior is None:
            return True
        if anterior != atual:
            print(f"  ⚠  {contexto}: hash mudou!")
            print(f"     anterior: {anterior}")
            print(f"     atual:    {atual}")
            return False
        return True


# ---------------------------------------------------------------------------
# fetch
# ---------------------------------------------------------------------------

def cmd_fetch(slugs: list[str]) -> int:
    catalogo = _carregar_catalogo()
    manifest = Manifest()
    erros = 0

    for slug in slugs:
        info = catalogo.get(slug, {})
        url = info.get("url_fonte")
        arquivo_nome = info.get("arquivo_original")

        if not url or not arquivo_nome:
            log(slug, "sem url_fonte ou arquivo_original no catálogo, pulando")
            continue

        destino = RAW / arquivo_nome

        log(slug, f"baixando {url}")
        try:
            resp = requests.get(url, timeout=60)
            resp.raise_for_status()
        except Exception as e:
            log(slug, f"ERRO no download: {e}")
            erros += 1
            continue

        conteudo = resp.content
        hash_novo = sha256(conteudo)
        chave = f"raw/{slug}"

        if manifest.get(chave) is None:
            manifest.set(chave, hash_novo)
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(conteudo)
            log(slug, f"salvo em {destino} ({len(conteudo)} bytes)")
            continue

        if not manifest.conferir(chave, hash_novo, f"raw/{slug}"):
            print("     O arquivo remoto mudou. Revise antes de continuar.")
            erros += 1
            continue

        if not destino.exists():
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(conteudo)
            log(slug, f"cópia local restaurada ({len(conteudo)} bytes)")
        else:
            log(slug, "sem mudanças")

    manifest.salvar()
    return 0 if erros == 0 else 1


# ---------------------------------------------------------------------------
# convert
# ---------------------------------------------------------------------------

def _doc_para_docx(origem: Path, destino_dir: Path) -> Path:
    res = subprocess.run(
        ["soffice", "--headless", "--convert-to", "docx",
         "--outdir", str(destino_dir), str(origem)],
        capture_output=True, text=True,
    )
    if res.returncode != 0:
        raise RuntimeError(f"LibreOffice falhou: {res.stderr}")
    docx = destino_dir / (origem.stem + ".docx")
    if not docx.exists():
        raise RuntimeError(f"LibreOffice não gerou {docx}")
    return docx


def _docx_para_html(docx: Path, slug: str) -> None:
    res = subprocess.run(
        ["pandoc", "-f", "docx", "-t", "html5",
         "--extract-media", f"{slug}.media",
         str(docx), "-o", f"{slug}.html"],
        capture_output=True, text=True,
        cwd=BRUTO,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Pandoc falhou: {res.stderr}")


def cmd_convert(slugs: list[str]) -> int:
    if not _tem_comando("soffice"):
        print("ERRO: libreoffice (soffice) não encontrado no PATH")
        return 1
    if not _tem_comando("pandoc"):
        print("ERRO: pandoc não encontrado no PATH")
        return 1

    catalogo = _carregar_catalogo()
    manifest = Manifest()
    erros = 0
    BRUTO.mkdir(parents=True, exist_ok=True)

    for slug in slugs:
        info = catalogo.get(slug, {})
        arquivo_nome = info.get("arquivo_original")
        if not arquivo_nome:
            log(slug, "sem arquivo_original no catálogo")
            continue

        origem = RAW / arquivo_nome
        if not origem.exists():
            log(slug, f"{origem} não existe. Rode 'fetch' primeiro.")
            erros += 1
            continue

        destino_html = BRUTO / f"{slug}.html"

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            log(slug, ".doc -> .docx (LibreOffice)")
            try:
                docx = _doc_para_docx(origem, tmp_path)
            except RuntimeError as e:
                log(slug, f"ERRO: {e}")
                erros += 1
                continue

            log(slug, ".docx -> HTML (Pandoc)")
            try:
                _docx_para_html(docx, slug)
            except RuntimeError as e:
                log(slug, f"ERRO: {e}")
                erros += 1
                continue

        html = destino_html.read_text(encoding="utf-8")
        manifest.set(f"bruto/{slug}", sha256(html))
        log(slug, f"HTML bruto: {len(html)} bytes")

    manifest.salvar()
    return 0 if erros == 0 else 1


# ---------------------------------------------------------------------------
# Overrides — regras de regex
# ---------------------------------------------------------------------------

FLAGS_MAP = {
    "multiline": re.MULTILINE,
    "ignorecase": re.IGNORECASE,
    "dotall": re.DOTALL,
    "verbose": re.VERBOSE,
}


def _carregar_override(slug: str) -> dict:
    slug = _normalizar_slug(slug)
    caminho = OVERRIDES / f"{slug}.yaml"
    if not caminho.exists():
        return {}
    return yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}


def _aplicar_rules(html: str, override: dict) -> tuple[str, list[str]]:
    relatorio = []
    for regra in override.get("rules", []):
        nome = regra.get("name", "(sem nome)")
        flags = 0
        for f in regra.get("flags", []):
            flags |= FLAGS_MAP.get(f.lower(), 0)
        padrao = re.compile(regra["find"], flags)
        html, n = padrao.subn(regra.get("replace", ""), html)
        if n == 0:
            relatorio.append(f"⚠  '{nome}': 0 substituições (não casou)")
        else:
            relatorio.append(f"✓  '{nome}': {n} substituições")
    return html, relatorio


# ---------------------------------------------------------------------------
# Limpeza de marcadores Trados
# ---------------------------------------------------------------------------

def _limpar_marcadores_trados(html: str) -> tuple[str, int]:
    """
    Remove marcadores da ferramenta de tradução (Trados/SDL).

    Formato no HTML (com < > escapados pelo Pandoc):
      {N&gt;...&lt;}PPP{&gt;...&lt;N}

    Aceita tags <sub>/<sup> e quebras de parágrafo no meio do marcador —
    o Pandoc frequentemente separa os componentes em <p> distintos quando
    há <sub> envolvendo o marcador.
    """
    padrao = re.compile(
        r"\{[0-9]+&gt;.*?&lt;[0-9]*\}[0-9]*\{&gt;(.*?)&lt;[0-9]+\}",
        re.DOTALL,
    )

    def sub(m: re.Match) -> str:
        alvo = m.group(1)
        alvo = re.sub(r"</?su[bp]>", "", alvo)
        return alvo

    return padrao.subn(sub, html)


def _limpar_sub_orfao(html: str) -> tuple[str, int]:
    """
    Remove <sub>/<sup> que contêm apenas fragmentos de marcadores Trados
    (ex: <sub>&lt;0}</sub>, <sub>{0&gt;</sub>) e <p> vazios que sobram.
    """
    padrao = re.compile(
        r"<su[bp]>\s*\{?[0-9]*&gt;?\s*</su[bp]>|"
        r"<su[bp]>\s*&lt;[0-9]*\}?\s*</su[bp]>",
        re.IGNORECASE,
    )
    novo, n = padrao.subn("", html)
    novo, n2 = re.subn(r"<p>\s*</p>", "", novo)
    return novo, n + n2


def _limpar_trados_incompletos(html: str) -> tuple[str, int]:
    """
    Segunda passada de Trados: lida com marcadores truncados (sem <N}
    de fechamento), que aparecem quando o Pandoc quebra o marcador em
    vários <p> com <sub>/<em> intercalado.

    Estratégia:
      1. Se há {N&gt;...&lt;}PPP{&gt;}TARGET sem <N}, mantém só TARGET
         (captura até próximo marcador, </p> ou fim do arquivo).
      2. Remove qualquer fragmento de marcador que sobrar.
    """
    count = 0

    padrao_inc = re.compile(
        r"\{[0-9]+&gt;(?:(?!\{&gt;).)*?&lt;[0-9]*\}[0-9]*\{&gt;"
        r"(.*?)"
        r"(?=\{[0-9]+&gt;|</p>|$)",
        re.DOTALL,
    )

    def sub_inc(m: re.Match) -> str:
        nonlocal count
        count += 1
        return m.group(1)

    html = padrao_inc.sub(sub_inc, html)

    # Fallback: remove qualquer peça de marcador que sobrou
    novo, n = re.subn(
        r"\{[0-9]+&gt;|&lt;[0-9]*\}[0-9]*\{&gt;|&lt;[0-9]+\}",
        "",
        html,
    )
    count += n

    return novo, count


def _limpar_tags_vazias(html: str) -> tuple[str, int]:
    """
    Remove tags de formatação vazias que sobraram dos marcadores Trados.
    Roda em loop para pegar tags aninhadas (ex: <em><strong></strong></em>).
    Aceita espaços normais, nbsp e caracteres invisíveis Unicode
    (zero-width space, BOM, etc) dentro da tag vazia.
    """
    padrao = re.compile(
        r"<(em|strong|i|b|sub|sup|u|s|del|ins)>"
        r"(?:[\s\u00a0\u200b\u200c\u200d\ufeff]|&nbsp;|&#8203;|&#x200b;)*"
        r"</\1>",
        re.IGNORECASE,
    )
    total = 0
    anterior = None
    while anterior != html:
        anterior = html
        html, n = padrao.subn("", html)
        total += n
    return html, total


# ---------------------------------------------------------------------------
# Âncoras por texto
# ---------------------------------------------------------------------------

def _aplicar_ancoras(html: str, override: dict) -> tuple[str, list[str]]:
    """
    Injeta ids em elementos localizados por texto (sem regex).

    Regras de segurança:
      - Pula elementos que já têm id (evita sobrescrever)
      - Pula elementos dentro do sumário
      - Pula elementos dentro de <a> (evita link dentro de link)
      - Marca elementos usados nesta rodada pra não reutilizar
    """
    ancoras = override.get("ancoras", []) or []
    if not ancoras:
        return html, []

    relatorio: list[str] = []
    soup = BeautifulSoup(html, "html.parser")

    sumario = soup.find("table", class_="sumario")

    def esta_dentro_de(el, ancestral) -> bool:
        if ancestral is None:
            return False
        p = el.parent
        while p is not None:
            if p is ancestral:
                return True
            p = p.parent
        return False

    usados: set[int] = set()

    for regra in ancoras:
        id_ = regra.get("id")
        texto_alvo = regra.get("antes_de") or regra.get("depois_de")

        if not id_ or not texto_alvo:
            relatorio.append("⚠  entrada ignorada (sem id ou antes_de/depois_de)")
            continue

        if soup.find(id=id_):
            relatorio.append(f"⚠  '{id_}': id já existe, pulando")
            continue

        tags = regra.get("tag") or ["h1", "h2", "h3", "h4", "h5", "h6", "p"]
        if isinstance(tags, str):
            tags = [tags]

        texto_lower = texto_alvo.lower()
        encontrado = False

        for elem in soup.find_all(tags):
            if id(elem) in usados:
                continue
            if elem.get("id"):
                continue
            if esta_dentro_de(elem, sumario):
                continue
            if elem.find_parent("a"):
                continue
            texto_elem = elem.get_text(" ", strip=True).lower()
            if texto_lower in texto_elem:
                elem["id"] = id_
                usados.add(id(elem))
                amostra = elem.get_text(strip=True)[:60]
                relatorio.append(f"✓  '{id_}' → <{elem.name}> \"{amostra}…\"")
                encontrado = True
                break

        if not encontrado:
            relatorio.append(f"⚠  '{id_}': texto '{texto_alvo}' não encontrado")

    return str(soup), relatorio


# ---------------------------------------------------------------------------
# Padrões de número de item
# ---------------------------------------------------------------------------

# Bloco que casa um número de item, com prefixo e sufixo opcionais.
_NUM_PAT = r"(?:SP)?(?:[A-Z])?\d+(?:\.\d+)*(?:[A-Z])?"
_NUM = f"({_NUM_PAT})"

# Grupo 1: número do item
# Grupo 2: ponto '.' (se existir no original) ou vazio
# Grupo 3: espaço após o número/ponto
RE_ITEM_NUM_PLAIN = re.compile(
    rf"<p>({_NUM_PAT})(\.?)(\s+)"
)
RE_ITEM_NUM_STRONG = re.compile(
    rf"<p><strong>({_NUM_PAT})(\.?)</strong>(\.?)(\s+)"
)


def _parece_item_valido(num: str, tem_ponto: bool, resto_html: str) -> bool:
    """
    Verifica se um número no início do parágrafo é realmente um número de item
    da norma, evitando transformar anos (ex: '2025 foi...') ou quantidades
    em itens por engano.
    """
    if tem_ponto or "." in num or any(c.isalpha() for c in num):
        return True

    if len(num) >= 4:
        return False

    texto_limpo = re.sub(r"^(\s|<[^>]+>)+", "", resto_html)
    if texto_limpo and (texto_limpo[0].isupper() or texto_limpo[0] in "([\"'“"):
        return True

    return False


def achatar_listas_ordenadas(html: str) -> tuple[str, int]:
    """
    Converte <ol type="1"> top-level em <p id="item-N">N. texto</p>,
    preservando integralmente parágrafos secundários, alíneas (<ol type="a">),
    <ul> e tabelas que estejam dentro de cada <li>.

    Se o texto do <li> já começar com um número explícito da norma (ex: '14A.'),
    preserva o número original em vez de sobrescrever pelo contador automático.

    Defesa: não achatar listas que ainda contêm marcadores Trados não removidos,
    pois elas são artefatos de tradução, não listas numeradas da norma.
    """
    soup = BeautifulSoup(html, "html.parser")
    n_achatadas = 0

    for ol in list(soup.find_all("ol")):
        if ol.attrs is None or ol.parent is None:
            continue
        if ol.find_parent("li") is not None:
            continue
        if ol.find_parent(class_="footnotes") is not None:
            continue

        tipo = (ol.get("type") or "1").strip()
        if tipo != "1":
            continue

        # Defesa: não achatar listas que contêm marcadores Trados não removidos
        if ol.find(string=re.compile(r"\{[0-9]+&gt;|\{&gt;")):
            continue

        try:
            inicio = int(ol.get("start", 1))
        except (TypeError, ValueError):
            inicio = 1

        elementos_extraidos = []

        for i, li in enumerate(ol.find_all("li", recursive=False)):
            if li.attrs is None or li.parent is None:
                continue

            num_padrao = str(inicio + i)
            filhos = list(li.children)
            primeiro_p = li.find("p", recursive=False)

            if primeiro_p is not None:
                conteudo_p = primeiro_p.decode_contents()
                m_explicito = re.match(rf"^\s*({_NUM_PAT})\.\s+", conteudo_p)
                if m_explicito:
                    num_real = m_explicito.group(1)
                    conteudo_p = conteudo_p[m_explicito.end():]
                else:
                    num_real = num_padrao

                item_id = _anchor_id(num_real)
                primeiro_p["id"] = item_id
                primeiro_p.clear()
                primeiro_p.append(BeautifulSoup(
                    f'<a href="#{item_id}" class="ancora-item">{num_real}.</a> {conteudo_p}',
                    "html.parser",
                ))

                for filho in filhos:
                    elementos_extraidos.append(filho.extract())
            else:
                blocos_secundarios = []
                html_inline = []
                for filho in filhos:
                    if hasattr(filho, "name") and filho.name in ("ol", "ul", "table", "div", "blockquote", "pre"):
                        blocos_secundarios.append(filho.extract())
                    else:
                        html_inline.append(str(filho.extract()))

                conteudo = "".join(html_inline).strip()
                m_explicito = re.match(rf"^\s*({_NUM_PAT})\.\s+", conteudo)
                if m_explicito:
                    num_real = m_explicito.group(1)
                    conteudo = conteudo[m_explicito.end():]
                else:
                    num_real = num_padrao

                item_id = _anchor_id(num_real)
                novo_p = soup.new_tag("p", id=item_id)
                novo_p.append(BeautifulSoup(
                    f'<a href="#{item_id}" class="ancora-item">{num_real}.</a> {conteudo}',
                    "html.parser",
                ))
                elementos_extraidos.append(novo_p)
                elementos_extraidos.extend(blocos_secundarios)

        for elem in elementos_extraidos:
            ol.insert_before(elem)
        ol.decompose()
        n_achatadas += 1

    return str(soup), n_achatadas


def adicionar_anchors(html: str) -> tuple[str, list[str]]:
    """
    Adiciona id em <p>N. ...</p>, <p><strong>N</strong> ...</p>,
    e variações com prefixo alfabético (B18, C3), SP ou sufixo (112A).

    Preserva fielmente a pontuação original e valida números puros
    para não transformar anos ou quantidades em itens.
    """
    vistos: set[str] = set(re.findall(r'\bid="(item-[\w-]+)"', html))
    ids: list[str] = []

    def sub_strong(m: re.Match) -> str:
        num = m.group(1)
        ponto_dentro = m.group(2)
        ponto_fora = m.group(3)
        espaco = m.group(4)
        tem_ponto = bool(ponto_dentro or ponto_fora)
        resto = html[m.end():m.end() + 80]

        if not _parece_item_valido(num, tem_ponto, resto):
            return m.group(0)

        item_id = _anchor_id(num)
        if item_id in vistos:
            return m.group(0)
        vistos.add(item_id)
        ids.append(item_id)

        ancora = f'<a href="#{item_id}" class="ancora-item">'
        return f'<p id="{item_id}">{ancora}<strong>{num}{ponto_dentro}</strong>{ponto_fora}</a>{espaco}'

    html = RE_ITEM_NUM_STRONG.sub(sub_strong, html)

    def sub_plain(m: re.Match) -> str:
        num = m.group(1)
        ponto = m.group(2)
        espaco = m.group(3)
        tem_ponto = bool(ponto)
        resto = html[m.end():m.end() + 80]

        if not _parece_item_valido(num, tem_ponto, resto):
            return m.group(0)

        item_id = _anchor_id(num)
        if item_id in vistos:
            return m.group(0)
        vistos.add(item_id)
        ids.append(item_id)

        ancora = f'<a href="#{item_id}" class="ancora-item">'
        return f'<p id="{item_id}">{ancora}{num}{ponto}</a>{espaco}'

    html = RE_ITEM_NUM_PLAIN.sub(sub_plain, html)

    return html, ids


def restaurar_numeros(html: str) -> tuple[str, int]:
    """
    Garante que <p id="item-N"> comece com o número literal caso o Pandoc
    o tenha omitido.
    """
    soup = BeautifulSoup(html, "html.parser")
    count = 0
    for p in soup.find_all("p", id=re.compile(r"^item-\d+$")):
        num = p["id"][5:]
        texto = p.get_text(strip=True)
        if texto.startswith(f"{num}.") or texto.startswith(f"{num} "):
            continue
        ancora = BeautifulSoup(
            f'<a href="#{p["id"]}" class="ancora-item">{num}.</a> ',
            "html.parser",
        )
        p.insert(0, ancora)
        count += 1
    return str(soup), count


# ---------------------------------------------------------------------------
# Auto-id em headings
# ---------------------------------------------------------------------------

def auto_id_headings(html: str) -> tuple[str, int]:
    soup = BeautifulSoup(html, "html.parser")
    vistos: set[str] = set()
    count = 0
    for h in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
        if h.get("id"):
            continue
        texto = h.get_text(strip=True)
        if not texto:
            continue
        base = _slugify(texto)
        if not base:
            continue
        slug = base
        n = 2
        while slug in vistos:
            slug = f"{base}-{n}"
            n += 1
        vistos.add(slug)
        h["id"] = slug
        count += 1
    return str(soup), count


# ---------------------------------------------------------------------------
# Sumário
# ---------------------------------------------------------------------------

def linkar_sumario(html: str, override: dict) -> tuple[str, list[str]]:
    """
    Linka entradas de TODAS as tabelas de sumário.

    Detecta tabelas cujo PRIMEIRO <tr> contém uma das palavras-chave:
    'sumário', 'sumario', 'índice', 'indice', 'conteúdo', 'conteudo'.
    """
    soup = BeautifulSoup(html, "html.parser")

    PALAVRAS = ("sumário", "sumario", "índice", "indice", "conteúdo", "conteudo")
    PALAVRAS_CABECALHO = PALAVRAS + ("item",)

    tabelas = []
    for t in soup.find_all("table"):
        primeira_tr = t.find("tr")
        if primeira_tr is None:
            continue
        texto_linha = primeira_tr.get_text(" ", strip=True).lower()
        if any(p in texto_linha for p in PALAVRAS):
            tabelas.append(t)

    if not tabelas:
        return html, ["(nenhuma tabela de sumário detectada)"]

    for t in tabelas:
        classes = t.get("class") or []
        if "sumario" not in classes:
            classes.append("sumario")
        t["class"] = classes

    ids_manuais = (override.get("sumario") or {}).get("ids_manuais", {}) or {}
    ids_manuais_lower = {str(k).lower(): str(v) for k, v in ids_manuais.items()}

    relatorio: list[str] = []
    n_linkados = 0
    n_sem_link: list[str] = []

    RE_NUM_SUM = re.compile(rf"\b({_NUM_PAT})\b")

    for tabela in tabelas:
        for tr in tabela.find_all("tr"):
            cells = tr.find_all(["td", "th"])
            if not cells:
                continue

            celula_titulo = None
            indice_titulo = 0
            for i, c in enumerate(cells):
                if c.get_text(" ", strip=True):
                    celula_titulo = c
                    indice_titulo = i
                    break

            if celula_titulo is None:
                continue

            titulo_txt = celula_titulo.get_text(" ", strip=True)

            if titulo_txt.lower() in PALAVRAS_CABECALHO:
                continue
            if celula_titulo.find("a"):
                continue

            item = None
            for c in cells[indice_titulo + 1:]:
                m = RE_NUM_SUM.search(c.get_text())
                if m:
                    item = m.group(1)
                    break

            target = None
            if item:
                target = "#" + _anchor_id(item)
            else:
                titulo_lower = titulo_txt.lower()
                for chave, anchor in ids_manuais_lower.items():
                    if chave in titulo_lower:
                        target = f"#{anchor}"
                        break

            if target:
                a = soup.new_tag("a", href=target)
                for child in list(celula_titulo.children):
                    a.append(child.extract())
                celula_titulo.append(a)
                n_linkados += 1
            else:
                n_sem_link.append(titulo_txt)

    relatorio.append(f"{n_linkados} entradas do sumário linkadas")
    for t in n_sem_link:
        relatorio.append(f"⚠  sem link: {t}")

    return str(soup), relatorio


# ---------------------------------------------------------------------------
# Linkagem de referências
# ---------------------------------------------------------------------------

_ESP = r"[\s\u00a0]"

_VERBO_REF = rf"(?:(?:ver|vide|conforme|de{_ESP}+acordo{_ESP}+com){_ESP}+)?"

_ARTIGO_REF = (
    rf"(?:(?:n[oa]s?|d[oa]s?|a[oa]s?|pel[oa]s?|para{_ESP}+[oa]s?|[oa]s?){_ESP}+)?"
)

_PALAVRA_ITEM = r"ite[mn]s?"

_INTERVALO_REF = rf"(?:{_ESP}+(?:a|e|até|–|—|-){_ESP}+{_NUM_PAT})?"


def _link_item_ref(m: re.Match) -> str:
    num = m.group(1)
    href = "#" + _anchor_id(num)
    return f'<a href="{href}">{m.group(0)}</a>'


# Regex para capturar sub-itens como (a), (b), (i), (ii) que vêm logo depois do número
_SUBITEM_REF = r"(?:\s*\([a-zA-Z]+\))*"

# Padrão intra-norma: item da própria norma.
_RE_INTRA = re.compile(
    rf"\b{_VERBO_REF}{_ARTIGO_REF}{_PALAVRA_ITEM}{_ESP}+({_NUM_PAT}){_SUBITEM_REF}{_INTERVALO_REF}",
    re.IGNORECASE,
)

_RE_INTRA = re.compile(
    rf"\b{_VERBO_REF}{_ARTIGO_REF}{_PALAVRA_ITEM}{_ESP}+({_NUM_PAT}){_INTERVALO_REF}",
    re.IGNORECASE,
)

RE_NBC_ITEM_NUM_FIRST = re.compile(
    rf"\bNBC{_ESP}+TG{_ESP}+(\d{{1,3}})"
    rf"{_ESP}*[,;–—\-]?{_ESP}*"
    rf"{_PALAVRA_ITEM}{_ESP}+({_NUM_PAT}){_SUBITEM_REF}{_INTERVALO_REF}",
    re.IGNORECASE,
)

RE_ITEM_DA_NBC = re.compile(
    rf"\b{_ARTIGO_REF}{_PALAVRA_ITEM}{_ESP}+({_NUM_PAT}){_SUBITEM_REF}{_INTERVALO_REF}"
    rf"(?:{_ESP}+também)?{_ESP}+d[ao]{_ESP}+NBC{_ESP}+TG{_ESP}+(\d{{1,3}})",
    re.IGNORECASE,
)

RE_NBC = re.compile(r"\bNBC\s+TG\s+(\d{1,3}|ESTRUTURA\s+CONCEITUAL)\b")

RE_LISTA_NBC = re.compile(
    r"\b(NBCs?)\s+TG\s+(\d{1,3})"
    r"((?:\s*,\s*\d{1,3}|\s+e\s+\d{1,3})+)",
    re.IGNORECASE,
)
RE_PARTE_SUFIXO = re.compile(r"(\s*,\s*|\s+e\s+)(\d{1,3})")

RE_DIVISAO_FRASE = re.compile(
    r"(</?(?:p|li|td|th|h[1-6]|div|blockquote|tr|table|section)\b[^>]*>|(?<!\d)[.!?;](?=\s|<|$))",
    re.IGNORECASE,
)

# Só considera "outra norma" quando há sigla/expressão explícita,
# sem incluir "dessa norma" / "daquela norma" (que apontam pra norma atual).
RE_OUTRA_NORMA_NA_FRASE = re.compile(
    r"(\bNBC\s+TG\s+(?:\d{1,3}|ESTRUTURA\s+CONCEITUAL)\b"
    r"|\b(?:ITG|CTG|CPC|IAS|IFRS)\s*\d+\b)",
    re.IGNORECASE,
)

# Captura sigla e número separadamente para checar se é a mesma norma
RE_POSFIXO_EXTERNO = re.compile(
    r"^[\s\u00a0]+(?:d[oa]s?|n[oa]s?)?[\s\u00a0]*"
    r"(?:(NBC|ITG|CTG|CPC|IAS|IFRS|Lei|Instrução|Resolução)"
    r"[\s\u00a0]*(?:TG[\s\u00a0]*)?(\d+(?:\.\d+)*)?)",
    re.IGNORECASE,
)


def _resolver_slug(grupo: str) -> str | None:
    g = grupo.strip().upper().replace("  ", " ")
    if g == "ESTRUTURA CONCEITUAL":
        return "nbc-tg-estrutura-conceitual"
    try:
        return _normalizar_slug(f"nbc-tg-{int(g)}")
    except ValueError:
        return None


def _aplicar_fora_de_links(html: str, funcao) -> str:
    """Aplica `funcao` apenas nos trechos fora de <a>...</a>."""
    partes = re.split(r"(<a\b[^>]*>.*?</a>)", html, flags=re.DOTALL)
    for i, parte in enumerate(partes):
        if parte.startswith("<a "):
            continue
        partes[i] = funcao(parte)
    return "".join(partes)


def _frase_menciona_outra_norma(frase_html: str, slug_atual: str) -> bool:
    """
    Retorna True se o trecho da frase mencionar outra NBC TG diferente da norma atual.
    """
    for m_href in re.finditer(r'href="\.\./([^/"]+)', frase_html):
        alvo = m_href.group(1)
        if alvo != slug_atual:
            return True

    texto_limpo = re.sub(r"<[^>]+>", "", frase_html)

    for m_nbc in RE_NBC.finditer(texto_limpo):
        slug_citado = _resolver_slug(m_nbc.group(1))
        if slug_citado and slug_citado != slug_atual:
            return True

    for m_ext in RE_OUTRA_NORMA_NA_FRASE.finditer(texto_limpo):
        trecho = m_ext.group(0)
        m_tg = RE_NBC.search(trecho)
        if m_tg:
            slug_citado = _resolver_slug(m_tg.group(1))
            if slug_citado == slug_atual:
                continue
        return True

    return False


def _linkar_intra_seguro_por_frase(html: str, slug_atual: str) -> str:
    """
    Percorre o documento frase por frase e bloqueia link intra-norma
    apenas quando a frase cita explicitamente OUTRA norma diferente da atual.
    """
    pedacos = RE_DIVISAO_FRASE.split(html)

    for idx in range(0, len(pedacos), 2):
        frase = pedacos[idx]
        if not frase or ("item" not in frase.lower() and "itens" not in frase.lower()):
            continue

        subpartes = re.split(r"(<a\b[^>]*>.*?</a>)", frase, flags=re.DOTALL)
        historico_frase = ""

        for j, subparte in enumerate(subpartes):
            if subparte.startswith("<a "):
                historico_frase += subparte
                continue

            def sub_item(m: re.Match, _subparte=subparte, _j=j) -> str:
                antes = historico_frase + _subparte[:m.start()]
                depois = _subparte[m.end():] + "".join(subpartes[_j + 1:])

                if _frase_menciona_outra_norma(antes, slug_atual):
                    return m.group(0)

                texto_depois = re.sub(r"<[^>]+>", "", depois[:80])
                m_posf = RE_POSFIXO_EXTERNO.search(texto_depois)
                if m_posf:
                    sigla = (m_posf.group(1) or "").upper()
                    numero = m_posf.group(2)
                    if sigla == "NBC" and numero:
                        slug_citado = _resolver_slug(numero)
                        if slug_citado != slug_atual:
                            return m.group(0)
                    elif sigla in ("ITG", "CTG", "CPC", "IAS", "IFRS", "LEI", "INSTRUÇÃO", "RESOLUÇÃO"):
                        return m.group(0)

                return _link_item_ref(m)

            nova = _RE_INTRA.sub(sub_item, subparte)
            historico_frase += subparte
            subpartes[j] = nova

        pedacos[idx] = "".join(subpartes)

    return "".join(pedacos)


def linkar_referencias(
    html: str,
    catalogo: dict,
    slug_atual: str,
) -> tuple[str, list[str], list[str]]:
    """
    Linka referências a outras normas e a itens da própria norma com trava de segurança.

    Comportamento:
      - Norma convertida          → link pra ../<slug>/index.html
      - Norma catalogada pendente → link pra ../pendente.html#<slug>
      - Norma não catalogada      → texto puro + reportada em nao_catalogadas
      - Item intra-norma          → link pra #item-X (apenas se a frase não citar outra norma)
    """
    pendentes: set[str] = set()
    nao_catalogadas: set[str] = set()

    def _gerar_link(grupo: str) -> str | None:
        slug = _resolver_slug(grupo)
        if not slug or slug == slug_atual:
            return None
        info = catalogo.get(slug)
        if not info:
            nao_catalogadas.add(slug)
            return None
        if info.get("status") == "convertida":
            return f"../{slug}/index.html"
        pendentes.add(slug)
        return f"../pendente.html#{slug}"

    def passo_listas(trecho: str) -> str:
        def sub(m: re.Match) -> str:
            prefixo = m.group(1)
            primeira = m.group(2)
            sufixo = m.group(3)

            href = _gerar_link(primeira)
            partes: list[str] = []
            partes.append(
                f'<a href="{href}">{prefixo} TG {primeira}</a>'
                if href else f"{prefixo} TG {primeira}"
            )

            for m2 in RE_PARTE_SUFIXO.finditer(sufixo):
                sep = m2.group(1)
                num = m2.group(2)
                href = _gerar_link(num)
                partes.append(sep)
                partes.append(f'<a href="{href}">{num}</a>' if href else num)

            return "".join(partes)

        return RE_LISTA_NBC.sub(sub, trecho)

    html = _aplicar_fora_de_links(html, passo_listas)

    def passo_cross_item(trecho: str) -> str:
        def sub_norma_primeiro(m: re.Match) -> str:
            href = _gerar_link(m.group(1))
            item = m.group(2)
            if not href:
                return m.group(0)
            return f'<a href="{href}#{_anchor_id(item)}">{m.group(0)}</a>'

        def sub_item_primeiro(m: re.Match) -> str:
            href = _gerar_link(m.group(2))
            item = m.group(1)
            if not href:
                return m.group(0)
            return f'<a href="{href}#{_anchor_id(item)}">{m.group(0)}</a>'

        trecho = RE_NBC_ITEM_NUM_FIRST.sub(sub_norma_primeiro, trecho)
        trecho = RE_ITEM_DA_NBC.sub(sub_item_primeiro, trecho)
        return trecho

    html = _aplicar_fora_de_links(html, passo_cross_item)

    def passo_cross_geral(trecho: str) -> str:
        def sub(m: re.Match) -> str:
            href = _gerar_link(m.group(1))
            if not href:
                return m.group(0)
            return f'<a href="{href}">{m.group(0)}</a>'
        return RE_NBC.sub(sub, trecho)

    html = _aplicar_fora_de_links(html, passo_cross_geral)

    html = _linkar_intra_seguro_por_frase(html, slug_atual)

    return html, sorted(pendentes), sorted(nao_catalogadas)


# ---------------------------------------------------------------------------
# Cabeçalho + busca
# ---------------------------------------------------------------------------

def _envolver_html(html: str, titulo_pagina: str, base: str) -> str:
    return (
        '<!DOCTYPE html>\n'
        '<html lang="pt-BR">\n'
        '<head>\n'
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '  <meta name="color-scheme" content="light dark">\n'
        f'  <title>{titulo_pagina}</title>\n'
        '  <script>\n'
        '    (function () {\n'
        '      var CHAVE = "tema-nbc", html = document.documentElement;\n'
        '      try {\n'
        '        var salvo = localStorage.getItem(CHAVE);\n'
        '        if (salvo === "claro" || salvo === "escuro") {\n'
        '          html.setAttribute("data-tema", salvo);\n'
        '          html.style.colorScheme = salvo === "escuro" ? "dark" : "light";\n'
        '        }\n'
        '      } catch (e) {}\n'
        '    })();\n'
        '  </script>\n'
        f'  <link rel="stylesheet" href="{base}site/css/estilo.css">\n'
        f'  <script src="{base}site/js/tema.js" defer></script>\n'
        f'  <script src="{base}site/js/navegacao.js" defer></script>\n'
        f'  <script src="{base}site/js/projetor.js" defer></script>\n'
        '</head>\n'
        '<body>\n'
        '<main class="conteudo">\n'
        f'{html}\n'
        '</main>\n'
        '</body>\n'
        '</html>\n'
    )


def injetar_cabecalho(html: str, slug: str, info: dict) -> str:
    titulo = info.get("titulo", slug)
    revisao = info.get("revisao", "")
    url = info.get("url_fonte", "")
    data_pub = info.get("data_publicacao", "")

    numero = slug.replace("nbc-tg-", "").upper()
    titulo_completo = f"NBC TG {numero}"
    if revisao:
        titulo_completo += f" ({revisao})"
    titulo_completo += f" — {titulo}"

    fonte = f'<a href="{url}">CFC</a>' if url else "—"
    cabecalho = (
        '<header class="norma-header">\n'
        f'  <h1>{titulo_completo}</h1>\n'
        '  <dl class="metadados">\n'
        f'    <dt>Fonte:</dt><dd>{fonte}</dd>\n'
        f'    <dt>Revisão:</dt><dd>{revisao or "—"}</dd>\n'
        f'    <dt>Publicação:</dt><dd>{data_pub or "—"}</dd>\n'
        '  </dl>\n'
        '</header>\n'
    )
    return re.sub(r"(<body[^>]*>)", r"\1\n" + cabecalho, html, count=1)


def gerar_indice_busca(slugs: list[str]) -> None:
    entradas = []
    for slug in slugs:
        caminho = NORMAS / slug / "index.html"
        if not caminho.exists():
            continue
        soup = BeautifulSoup(caminho.read_text(encoding="utf-8"), "html.parser")
        for el in soup.find_all(id=re.compile(r"^item-[\w-]+$")):
            texto = el.get_text(" ", strip=True)
            if len(texto) > 500:
                texto = texto[:500] + "…"
            entradas.append({"norma": slug, "anchor": f"#{el['id']}", "texto": texto})
    escrever_json(SITE / "indice-busca.json", entradas)
    print(f"Índice de busca: {len(entradas)} entradas")


# ---------------------------------------------------------------------------
# Páginas auxiliares
# ---------------------------------------------------------------------------

def gerar_pagina_todas(catalogo: dict) -> None:
    def chave_ordenacao(slug: str):
        # Estrutura Conceitual sempre primeiro
        if slug == "nbc-tg-estrutura-conceitual":
            return (0, 0, slug)
        m = re.match(r"nbc-tg-(\d+)$", slug)
        if m:
            return (1, int(m.group(1)), slug)
        return (2, 0, slug)

    slugs = sorted(catalogo.keys(), key=chave_ordenacao)

    itens = []
    for slug in slugs:
        info = catalogo[slug]
        titulo = info.get("titulo", "")
        revisao = info.get("revisao", "")
        status = info.get("status", "pendente")

        numero = slug.replace("nbc-tg-", "").upper()
        rotulo = f"NBC TG {numero}"
        if revisao:
            rotulo += f" ({revisao})"

        if status == "convertida":
            href = f"{slug}/index.html"
            classe = "norma-item norma-convertida"
            marca = ""
        else:
            href = f"pendente.html#{slug}"
            classe = "norma-item norma-pendente"
            marca = ' <span class="marca-pendente">(pendente)</span>'

        itens.append(
            f'    <li class="{classe}">\n'
            f'      <a href="{href}">{rotulo}</a>{marca}\n'
            f'      <span class="norma-titulo">{titulo}</span>\n'
            f'    </li>'
        )

    corpo = "\n".join(itens) if itens else "    <li>Nenhuma norma no catálogo.</li>"

    conteudo = (
        '<header class="pagina-header">\n'
        '  <h1>Normas disponíveis</h1>\n'
        '  <p>Lista completa das normas catalogadas. As ainda não convertidas '
        'aparecem marcadas como pendentes.</p>\n'
        '</header>\n'
        '<ul class="lista-normas">\n'
        f'{corpo}\n'
        '</ul>'
    )

    html = _envolver_html(conteudo, "Normas disponíveis — NBC", "../../")
    html = _injetar_layout(html, "../../")

    destino = NORMAS / "todas.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(html, encoding="utf-8")
    print(f"Página de todas as normas: {len(slugs)} normas listadas")


def gerar_pagina_pendentes(catalogo: dict) -> None:
    pendentes = [
        (slug, info)
        for slug, info in catalogo.items()
        if info.get("status") == "pendente"
    ]

    def chave_ordenacao(item):
        slug = item[0]
        m = re.match(r"nbc-tg-(\d+)$", slug)
        if m:
            return (0, int(m.group(1)), slug)
        return (1, 0, slug)

    pendentes.sort(key=chave_ordenacao)

    artigos = []
    for slug, info in pendentes:
        titulo = info.get("titulo", "")
        revisao = info.get("revisao", "")
        url = info.get("url_fonte", "")

        numero = slug.replace("nbc-tg-", "").upper()
        titulo_exibicao = f"NBC TG {numero}"
        if revisao:
            titulo_exibicao += f" ({revisao})"

        url_html = (
            f'    <p><a href="{url}">Ver original no CFC</a></p>'
            if url else ''
        )

        artigos.append(
            f'  <article id="{slug}" class="pendente">\n'
            f'    <h2>{titulo_exibicao}</h2>\n'
            f'    <p>{titulo}</p>\n'
            f'    <p>Esta norma ainda não foi convertida para HTML.</p>\n'
            f'{url_html}\n'
            f'  </article>'
        )

    corpo = "\n".join(artigos) if artigos else (
        "  <p>Nenhuma norma pendente no catálogo.</p>"
    )

    conteudo = (
        '<header class="pagina-header">\n'
        '  <h1>Normas ainda não convertidas</h1>\n'
        '  <p>Esta página lista as normas referenciadas nas NBCs já convertidas '
        'que ainda não estão disponíveis em HTML neste site.</p>\n'
        '</header>\n'
        f'{corpo}'
    )

    html = _envolver_html(conteudo, "Normas pendentes — NBC", "../../")
    html = _injetar_layout(html, "../../")

    destino = NORMAS / "pendente.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(html, encoding="utf-8")
    print(f"Página de pendentes: {len(pendentes)} normas listadas")


# ---------------------------------------------------------------------------
# Media (não-destrutivo)
# ---------------------------------------------------------------------------

def _preparar_media(slug: str) -> tuple[int, int]:
    media_destino = NORMAS / slug / "media"
    origem_pandoc = BRUTO / f"{slug}.media" / "media"

    arquivos_pandoc = (
        [a for a in origem_pandoc.iterdir() if a.is_file()]
        if origem_pandoc.exists() else []
    )
    assets_origem = ASSETS / slug
    arquivos_assets = (
        [a for a in assets_origem.iterdir() if a.is_file()]
        if assets_origem.exists() else []
    )

    esperados = {a.name for a in arquivos_pandoc} | {a.name for a in arquivos_assets}

    media_destino.mkdir(parents=True, exist_ok=True)
    existentes = {a.name for a in media_destino.iterdir() if a.is_file()}
    orfaos = existentes - esperados

    if orfaos:
        print(f"  ⚠  arquivos em {media_destino} não serão regenerados:")
        for nome in sorted(orfaos):
            print(f"       - {nome}")
        if _perguntar_sn("     Apagar esses arquivos?", padrao=False):
            for nome in orfaos:
                (media_destino / nome).unlink()
            print(f"     {len(orfaos)} arquivos apagados.")
        else:
            print("     Mantidos.")

    for a in arquivos_pandoc:
        shutil.copy2(a, media_destino / a.name)
    for a in arquivos_assets:
        shutil.copy2(a, media_destino / a.name)

    return len(arquivos_pandoc), len(arquivos_assets)


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------

def reparar_links_internos(html: str) -> tuple[str, int]:
    """
    Corrige href="#item-X-Y-Z" que apontam pra anchors inexistentes.
    Estratégia: se #item-3-1-1 não existe, tenta #item-3-1, depois #item-3.
    """
    soup = BeautifulSoup(html, "html.parser")

    ids_existentes = {el["id"] for el in soup.find_all(id=True)}

    n_corrigidos = 0
    for a in soup.find_all("a", href=re.compile(r"^#item-")):
        alvo = a["href"][1:]
        if alvo in ids_existentes:
            continue

        partes = alvo.split("-")
        while len(partes) > 2:
            partes.pop()
            tentativa = "-".join(partes)
            if tentativa in ids_existentes:
                a["href"] = f"#{tentativa}"
                n_corrigidos += 1
                break

    return str(soup), n_corrigidos


def _carregar_partial(caminho: Path) -> str:
    if not caminho.exists():
        return ""
    return caminho.read_text(encoding="utf-8").strip()


def _injetar_layout(html: str, base: str) -> str:
    header = _carregar_partial(LAYOUT_HEADER).replace("{{BASE}}", base)
    footer = _carregar_partial(LAYOUT_FOOTER).replace("{{BASE}}", base)

    if header:
        html = re.sub(r"(<body[^>]*>)", r"\1\n" + header, html, count=1)
    if footer:
        html = re.sub(r"(</body>)", footer + r"\n\1", html, count=1)
    return html

def _sincronizar_paginas_estaticas() -> int:
    """
    Sincroniza os blocos <header class="site-header"> e
    <footer class="site-footer"> das páginas estáticas da raiz
    (index.html, sobre.html, faq.html, busca.html, wiki.html)
    com os parciais em data/layout/. Substitui {{BASE}} por "./".
    """
    header_partial = _carregar_partial(LAYOUT_HEADER).replace("{{BASE}}", "./")
    footer_partial = _carregar_partial(LAYOUT_FOOTER).replace("{{BASE}}", "./")
    if not header_partial and not footer_partial:
        return 0

    paginas = ["index.html", "sobre.html", "faq.html", "busca.html", "wiki.html"]
    n = 0
    for nome in paginas:
        caminho = RAIZ / nome
        if not caminho.exists():
            continue
        html = caminho.read_text(encoding="utf-8")
        original = html
        if header_partial:
            html = re.sub(
                r'<header class="site-header">.*?</header>',
                header_partial,
                html,
                count=1,
                flags=re.DOTALL,
            )
        if footer_partial:
            html = re.sub(
                r'<footer class="site-footer">.*?</footer>',
                footer_partial,
                html,
                count=1,
                flags=re.DOTALL,
            )
        if html != original:
            caminho.write_text(html, encoding="utf-8")
            n += 1
    print(f"Páginas estáticas sincronizadas: {n}")
    return n

def cmd_build(slugs: list[str]) -> int:
    catalogo = _carregar_catalogo()
    manifest = Manifest()
    erros = 0

    for slug in slugs:
        log(slug, "construindo...")

        bruto_path = BRUTO / f"{slug}.html"
        if not bruto_path.exists():
            log(slug, "HTML bruto não existe. Rode 'convert' primeiro.")
            erros += 1
            continue

        html = bruto_path.read_text(encoding="utf-8")
        override = _carregar_override(slug)

        # 1. Normaliza caminhos de imagem
        html = html.replace(f"{slug}.media/media/", "media/")
        html = html.replace(f"{slug}.media/", "media/")

        # 1a. Envolve o fragmento do Pandoc em documento HTML5
        info = catalogo.get(slug, {})
        titulo_pagina = f"NBC TG {slug.replace('nbc-tg-', '').upper()}"
        if info.get("titulo"):
            titulo_pagina += f" — {info['titulo']}"
        html = _envolver_html(html, titulo_pagina, "../../../")

        # 1b. Remove marcadores de tradução (Trados)
        html, n_trados = _limpar_marcadores_trados(html)
        if n_trados:
            log(slug, f"{n_trados} marcadores de tradução removidos")

        # 1b2. Remove <sub> órfãos que sobraram dos marcadores
        html, n_sub = _limpar_sub_orfao(html)
        if n_sub:
            log(slug, f"{n_sub} fragmentos de <sub> removidos")

        # 1b3. Segunda passada: marcadores Trados incompletos
        html, n_trados_inc = _limpar_trados_incompletos(html)
        if n_trados_inc:
            log(slug, f"{n_trados_inc} marcadores Trados incompletos removidos")

        # 1b4. Remove tags de formatação vazias
        html, n_vazias = _limpar_tags_vazias(html)
        if n_vazias:
            log(slug, f"{n_vazias} tags vazias removidas")

        # 1c. Ancora itens que já estão no bruto como <p>N.
        # Roda ANTES de achatar listas, para o item real ganhar prioridade
        # sobre qualquer item gerado pelo achatamento.
        html, anchors = adicionar_anchors(html)
        if anchors:
            log(slug, f"{len(anchors)} itens ancorados (do bruto)")

        # 1d. Achata listas ordenadas (que ainda não foram processadas)
        html, n_listas = achatar_listas_ordenadas(html)
        if n_listas:
            log(slug, f"{n_listas} listas ordenadas achatadas")

        # 2. Sumário
        html, relatorio = linkar_sumario(html, override)
        for linha in relatorio:
            log(slug, linha)

        # 3. Âncoras por texto
        html, relatorio = _aplicar_ancoras(html, override)
        for linha in relatorio:
            log(slug, linha)

        # 4. Rules (regex de override)
        html, relatorio = _aplicar_rules(html, override)
        for linha in relatorio:
            log(slug, linha)

        # 5. Media (não-destrutivo)
        n_pandoc, n_assets = _preparar_media(slug)
        if n_pandoc:
            log(slug, f"{n_pandoc} imagens do Pandoc copiadas")
        if n_assets:
            log(slug, f"{n_assets} assets manuais copiados")

        # 6. Auto-id em headings
        html, n_headings = auto_id_headings(html)
        if n_headings:
            log(slug, f"{n_headings} headings receberam id")

        # 7. Restaura números perdidos (itens que vieram de <ol> sem número visível)
        html, n_restaurados = restaurar_numeros(html)
        if n_restaurados:
            log(slug, f"{n_restaurados} números de item restaurados")

        # 8. Referências cruzadas + intra-norma
        html, pendentes, nao_catalogadas = linkar_referencias(html, catalogo, slug)
        if pendentes:
            log(slug, f"{len(pendentes)} links pra normas pendentes (fallback)")
        if nao_catalogadas:
            log(slug, f"⚠  {len(nao_catalogadas)} normas não catalogadas: "
                     f"{', '.join(nao_catalogadas)}")

        # 8b. Corrige links internos que apontam pra anchors inexistentes
        html, n_corrigidos = reparar_links_internos(html)
        if n_corrigidos:
            log(slug, f"{n_corrigidos} links internos corrigidos por fallback")

        # 9. Cabeçalho da norma
        html = injetar_cabecalho(html, slug, catalogo.get(slug, {}))

        # 9b. Header e footer do site
        html = _injetar_layout(html, "../../../")

        # 9c. Limpeza final: remove tags vazias criadas por overrides
        html, n_vazias_final = _limpar_tags_vazias(html)
        if n_vazias_final:
            log(slug, f"{n_vazias_final} tags vazias removidas (pós-override)")

        # 10. Salva
        destino = NORMAS / slug / "index.html"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(html, encoding="utf-8")

        manifest.set(f"site/{slug}", sha256(html))
        log(slug, f"index.html gerado ({len(html)} bytes)")

    manifest.salvar()
    gerar_indice_busca([s for s in catalogo if (NORMAS / s / "index.html").exists()])
    gerar_pagina_pendentes(catalogo)
    gerar_pagina_todas(catalogo)
    _sincronizar_paginas_estaticas()

    return 0 if erros == 0 else 1


# ---------------------------------------------------------------------------
# verify / report
# ---------------------------------------------------------------------------

def cmd_verify(slugs: list[str]) -> int:
    manifest = Manifest()
    erros = 0
    for slug in slugs:
        caminho = NORMAS / slug / "index.html"
        if not caminho.exists():
            log(slug, "index.html não existe")
            erros += 1
            continue
        h = sha256(caminho.read_text(encoding="utf-8"))
        if manifest.conferir(f"site/{slug}", h, f"site/{slug}"):
            log(slug, f"OK ({h[:12]}…)")
        else:
            erros += 1
    return 0 if erros == 0 else 1


def cmd_report() -> int:
    catalogo = _carregar_catalogo()
    print("=== Catálogo ===\n")
    convertidas = [s for s, i in catalogo.items() if i.get("status") == "convertida"]
    pendentes = [s for s, i in catalogo.items() if i.get("status") == "pendente"]
    print(f"  {len(convertidas)} convertidas, {len(pendentes)} pendentes\n")

    print("=== Referências cruzadas ===\n")
    refs: dict[str, int] = {}
    for slug in convertidas:
        caminho = NORMAS / slug / "index.html"
        if not caminho.exists():
            continue
        html = caminho.read_text(encoding="utf-8")
        for m in RE_NBC.finditer(html):
            g = m.group(1).strip()
            refs[g] = refs.get(g, 0) + 1

    if not refs:
        print("  (nenhuma referência cruzada encontrada)")
        return 0
    print("  Normas mais referenciadas (top 15):")
    for ref, n in sorted(refs.items(), key=lambda x: -x[1])[:15]:
        print(f"    NBC TG {ref:4} — {n} ocorrências")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _resolver(args_slugs: list[str]) -> list[str]:
    if args_slugs:
        return [_normalizar_slug(s) for s in args_slugs]
    catalogo = _carregar_catalogo()
    return [s for s, i in catalogo.items() if i.get("status") == "convertida"]


def main() -> None:
    global INTERATIVO
    parser = argparse.ArgumentParser(description="Construtor do site NBC")
    sub = parser.add_subparsers(dest="cmd", required=True)

    for nome, ajuda in [
        ("fetch", "baixa .doc do CFC e confere hash"),
        ("convert", ".doc -> HTML bruto"),
        ("build", "aplica overrides e gera HTML final"),
        ("verify", "confere hashes dos HTMLs gerados"),
    ]:
        p = sub.add_parser(nome, help=ajuda)
        p.add_argument("slugs", nargs="*")
        if nome == "build":
            p.add_argument("-y", "--yes", action="store_true",
                           help="não pergunta nada (aceita apagar órfãos)")

    sub.add_parser("report", help="relatório geral do projeto")
    args = parser.parse_args()

    if args.cmd == "report":
        sys.exit(cmd_report())

    if getattr(args, "yes", False):
        INTERATIVO = False

    slugs = _resolver(args.slugs)
    if args.cmd == "fetch":
        sys.exit(cmd_fetch(slugs))
    if args.cmd == "convert":
        sys.exit(cmd_convert(slugs))
    if args.cmd == "build":
        sys.exit(cmd_build(slugs))
    if args.cmd == "verify":
        sys.exit(cmd_verify(slugs))


if __name__ == "__main__":
    main()