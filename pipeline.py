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
    if isinstance(valor, str):
        valor = valor.encode("utf-8")
    return hashlib.sha256(valor).hexdigest()


def log(slug: str, msg: str) -> None:
    print(f"[{slug}] {msg}")


def ler_json(caminho: Path, default: Any = None) -> Any:
    if not caminho.exists():
        return default if default is not None else {}
    return json.loads(caminho.read_text(encoding="utf-8"))


def escrever_json(caminho: Path, dados: Any) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(
        json.dumps(dados, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _tem_comando(nome: str) -> bool:
    return shutil.which(nome) is not None


def _perguntar_sn(pergunta: str, padrao: bool = False) -> bool:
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
    texto = unicodedata.normalize("NFKD", texto)
    texto = texto.encode("ascii", "ignore").decode("ascii")
    texto = texto.lower()
    texto = re.sub(r"[^a-z0-9\s-]", "", texto)
    texto = re.sub(r"\s+", "-", texto.strip())
    return texto


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------

class Manifest:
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
    catalogo = ler_json(CATALOGO)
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

    catalogo = ler_json(CATALOGO)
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

    Mantém só o conteúdo do segundo segmento (tradução em português),
    descartando o primeiro (inglês original). Remove tags <sub>/<sup>
    órfãs que o Pandoc insere em volta dos marcadores.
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


# ---------------------------------------------------------------------------
# Âncoras por texto
# ---------------------------------------------------------------------------

def _aplicar_ancoras(html: str, override: dict) -> tuple[str, list[str]]:
    """
    Injeta ids em elementos localizados por texto (sem regex).

    Uso no override:
        ancoras:
          - id: "apendice-a"
            antes_de: "Apêndice A"
          - id: "apendice-b"
            antes_de: "Árvore de decisão"
            tag: "h2"              # opcional: restringe a um tipo de tag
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
            if esta_dentro_de(elem, sumario):
                continue
            if elem.find_parent("a"):
                continue
            texto_elem = elem.get_text(" ", strip=True).lower()
            if texto_lower in texto_elem:
                elem["id"] = id_
                amostra = elem.get_text(strip=True)[:60]
                relatorio.append(f"✓  '{id_}' → <{elem.name}> \"{amostra}…\"")
                encontrado = True
                break

        if not encontrado:
            relatorio.append(f"⚠  '{id_}': texto '{texto_alvo}' não encontrado")

    return str(soup), relatorio


# ---------------------------------------------------------------------------
# Anchors de itens + restauração de número
# ---------------------------------------------------------------------------

RE_ITEM_NUM = re.compile(r"<p>(\d{1,3})\.\s", re.MULTILINE)


def adicionar_anchors(html: str) -> tuple[str, list[str]]:
    """Adiciona id="item-N" em <p>N. ...</p>, preservando o número."""
    vistos: set[str] = set()
    ids: list[str] = []

    def sub(m: re.Match) -> str:
        num = m.group(1)
        item_id = f"item-{num}"
        if item_id in vistos:
            return m.group(0)
        vistos.add(item_id)
        ids.append(item_id)
        return f'<p id="{item_id}">{num}. '

    return RE_ITEM_NUM.sub(sub, html), ids


RE_ITEM_SEM_NUM = re.compile(r'(<p id="item-(\d+)">)(?!(?:\2)\.)')


def restaurar_numeros(html: str) -> tuple[str, int]:
    """Garante que todo <p id="item-N"> comece com "N. "."""
    def sub(m: re.Match) -> str:
        return f'{m.group(1)}{m.group(2)}. '
    return RE_ITEM_SEM_NUM.subn(sub, html)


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
    Detecta a tabela de sumário e transforma o texto da primeira célula
    de cada linha em link. Prioridade:
      1. número de item extraído de qualquer célula -> #item-N
      2. ids_manuais do override (match por substring, case-insensitive)
    """
    soup = BeautifulSoup(html, "html.parser")

    tabela = None
    for t in soup.find_all("table"):
        txt = t.get_text(" ", strip=True).lower()
        if "sumário" in txt or "sumario" in txt:
            tabela = t
            break

    if tabela is None:
        return html, ["(nenhuma tabela de sumário detectada)"]

    classes = tabela.get("class") or []
    if "sumario" not in classes:
        classes.append("sumario")
    tabela["class"] = classes

    ids_manuais = (override.get("sumario") or {}).get("ids_manuais", {}) or {}
    ids_manuais_lower = {str(k).lower(): str(v) for k, v in ids_manuais.items()}

    relatorio: list[str] = []
    n_linkados = 0
    n_sem_link: list[str] = []

    for tr in tabela.find_all("tr"):
        cells = tr.find_all(["td", "th"])
        if not cells:
            continue

        titulo_txt = cells[0].get_text(" ", strip=True)
        if not titulo_txt:
            continue
        if titulo_txt.lower() in ("sumário", "sumario", "item"):
            continue

        numero = None
        for c in cells[1:]:
            m = re.search(r"\b(\d+)\b", c.get_text())
            if m:
                numero = int(m.group(1))
                break

        target = None
        if numero is not None:
            target = f"#item-{numero}"
        else:
            titulo_lower = titulo_txt.lower()
            for chave, anchor in ids_manuais_lower.items():
                if chave in titulo_lower:
                    target = f"#{anchor}"
                    break

        if target:
            celula = cells[0]
            a = soup.new_tag("a", href=target)
            for child in list(celula.children):
                a.append(child.extract())
            celula.append(a)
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

PADROES_INTRA = [
    (re.compile(r"\bver\s+(?:os\s+)?itens\s+(\d+)(?:\s+(?:a|e|–|—|-|até)\s+\d+)?", re.IGNORECASE),
     lambda m: f'<a href="#item-{m.group(1)}">{m.group(0)}</a>'),
    (re.compile(r"\bconforme\s+(?:os\s+)?itens\s+(\d+)(?:\s+(?:a|e|–|—|-|até)\s+\d+)?", re.IGNORECASE),
     lambda m: f'<a href="#item-{m.group(1)}">{m.group(0)}</a>'),
    (re.compile(r"\bn[oa]s\s+itens\s+(\d+)(?:\s+(?:a|e|–|—|-|até)\s+\d+)?", re.IGNORECASE),
     lambda m: f'<a href="#item-{m.group(1)}">{m.group(0)}</a>'),
    (re.compile(r"\bver\s+(?:o\s+)?item\s+(\d+)", re.IGNORECASE),
     lambda m: f'<a href="#item-{m.group(1)}">{m.group(0)}</a>'),
    (re.compile(r"\bconforme\s+(?:o\s+)?item\s+(\d+)", re.IGNORECASE),
     lambda m: f'<a href="#item-{m.group(1)}">{m.group(0)}</a>'),
    (re.compile(r"\bn[oa]s?\s+itens?\s+(\d+)", re.IGNORECASE),
     lambda m: f'<a href="#item-{m.group(1)}">{m.group(0)}</a>'),
    (re.compile(r"\bde\s+acordo\s+com\s+o(?:s)?\s+itens?\s+(\d+)", re.IGNORECASE),
     lambda m: f'<a href="#item-{m.group(1)}">{m.group(0)}</a>'),
]


RE_NBC = re.compile(r"\bNBC\s+TG\s+(\d{1,3}|ESTRUTURA\s+CONCEITUAL)\b")
RE_NBC_ITEM_NUM_FIRST = re.compile(
    r"\bNBC\s+TG\s+(\d{1,3})\s*[,–—\-]?\s*item\s+(\d+)",
    re.IGNORECASE,
)
RE_ITEM_DA_NBC = re.compile(
    r"\bitem\s+(\d+)\s+d[ao]\s+NBC\s+TG\s+(\d{1,3})",
    re.IGNORECASE,
)

# Expansão de listas: "NBC TG 38, 39 e 40" → três links
RE_LISTA_NBC = re.compile(
    r"\b(NBCs?)\s+TG\s+(\d{1,3})"
    r"((?:\s*,\s*\d{1,3}|\s+e\s+\d{1,3})+)",
    re.IGNORECASE,
)
RE_PARTE_SUFIXO = re.compile(r"(\s*,\s*|\s+e\s+)(\d{1,3})")


def _resolver_slug(grupo: str) -> str | None:
    g = grupo.strip().upper().replace("  ", " ")
    if g == "ESTRUTURA CONCEITUAL":
        return "nbc-tg-estrutura-conceitual"
    try:
        return f"nbc-tg-{int(g)}"
    except ValueError:
        return None


def _aplicar_fora_de_links(html: str, funcao) -> str:
    partes = re.split(r"(<a\b[^>]*>.*?</a>)", html, flags=re.DOTALL)
    for i, parte in enumerate(partes):
        if parte.startswith("<a "):
            continue
        partes[i] = funcao(parte)
    return "".join(partes)


def linkar_referencias(
    html: str,
    catalogo: dict,
    slug_atual: str,
) -> tuple[str, list[str], list[str]]:
    """
    Linka referências a outras normas.

    Comportamento:
      - Norma convertida          → link pra ../<slug>/index.html
      - Norma catalogada pendente → link pra ../pendente.html#<slug>
      - Norma não catalogada      → texto puro + reportada em nao_catalogadas

    Retorna (html, pendentes_linkadas, nao_catalogadas).
    """
    pendentes: set[str] = set()
    nao_catalogadas: set[str] = set()

    def _gerar_link(grupo: str) -> str | None:
        """Retorna o href pro slug, ou None se não deve linkar."""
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

    # ---- 0. Expansão de listas: "NBC TG 38, 39 e 40" ----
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

    # ---- 1. Cross-norma com item específico ----
    def passo_cross_item(trecho: str) -> str:
        def sub_norma_primeiro(m: re.Match) -> str:
            href = _gerar_link(m.group(1))
            item = m.group(2)
            if not href:
                return m.group(0)
            return f'<a href="{href}#item-{item}">{m.group(0)}</a>'

        def sub_item_primeiro(m: re.Match) -> str:
            href = _gerar_link(m.group(2))
            item = m.group(1)
            if not href:
                return m.group(0)
            return f'<a href="{href}#item-{item}">{m.group(0)}</a>'

        trecho = RE_NBC_ITEM_NUM_FIRST.sub(sub_norma_primeiro, trecho)
        trecho = RE_ITEM_DA_NBC.sub(sub_item_primeiro, trecho)
        return trecho

    html = _aplicar_fora_de_links(html, passo_cross_item)

    # ---- 2. Cross-norma geral ----
    def passo_cross_geral(trecho: str) -> str:
        def sub(m: re.Match) -> str:
            href = _gerar_link(m.group(1))
            if not href:
                return m.group(0)
            return f'<a href="{href}">{m.group(0)}</a>'
        return RE_NBC.sub(sub, trecho)

    html = _aplicar_fora_de_links(html, passo_cross_geral)

    # ---- 3. Intra-norma ----
    def passo_intra(trecho: str) -> str:
        for padrao, construtor in PADROES_INTRA:
            trecho = padrao.sub(construtor, trecho)
        return trecho

    html = _aplicar_fora_de_links(html, passo_intra)

    return html, sorted(pendentes), sorted(nao_catalogadas)


# ---------------------------------------------------------------------------
# Cabeçalho + busca
# ---------------------------------------------------------------------------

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
        for el in soup.find_all(id=re.compile(r"^item-\d+$")):
            texto = el.get_text(" ", strip=True)
            if len(texto) > 500:
                texto = texto[:500] + "…"
            entradas.append({"norma": slug, "anchor": f"#{el['id']}", "texto": texto})
    escrever_json(SITE / "indice-busca.json", entradas)
    print(f"Índice de busca: {len(entradas)} entradas")


# ---------------------------------------------------------------------------
# Página de normas pendentes
# ---------------------------------------------------------------------------

def gerar_pagina_pendentes(catalogo: dict) -> None:
    """
    Gera site/normas/pendente.html com a lista de todas as normas pendentes.
    Cada norma tem id="<slug>" pra servir de âncora nos links de referência.
    """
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

    html = (
        '<!DOCTYPE html>\n'
        '<html lang="pt-BR">\n'
        '<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<title>Normas pendentes — NBC</title>\n'
        '</head>\n'
        '<body>\n'
        '<header class="pendentes-header">\n'
        '  <p><a href="../index.html">← Voltar para a home</a></p>\n'
        '  <h1>Normas ainda não convertidas</h1>\n'
        '  <p>Esta página lista as normas referenciadas nas NBCs já convertidas '
        'que ainda não estão disponíveis em HTML neste site.</p>\n'
        '</header>\n'
        '<main>\n'
        f'{corpo}\n'
        '</main>\n'
        '</body>\n'
        '</html>\n'
    )

    destino = NORMAS / "pendente.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(html, encoding="utf-8")
    print(f"Página de pendentes: {len(pendentes)} normas listadas")


# ---------------------------------------------------------------------------
# Media (não-destrutivo)
# ---------------------------------------------------------------------------

def _preparar_media(slug: str) -> tuple[int, int]:
    """
    Copia imagens (Pandoc + assets manuais) para media/, sem apagar nada.
    Se detectar arquivos órfãos (na pasta, mas não regenerados), pergunta antes.
    """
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

def cmd_build(slugs: list[str]) -> int:
    catalogo = ler_json(CATALOGO)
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

        # 1b. Remove marcadores de tradução (Trados)
        html, n_trados = _limpar_marcadores_trados(html)
        if n_trados:
            log(slug, f"{n_trados} marcadores de tradução removidos")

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

        # 7. Anchors de itens
        html, anchors = adicionar_anchors(html)
        log(slug, f"{len(anchors)} itens ancorados")

        # 8. Restaura números perdidos
        html, n_restaurados = restaurar_numeros(html)
        if n_restaurados:
            log(slug, f"{n_restaurados} números de item restaurados")

        # 9. Referências cruzadas + intra-norma
        html, pendentes, nao_catalogadas = linkar_referencias(html, catalogo, slug)
        if pendentes:
            log(slug, f"{len(pendentes)} links pra normas pendentes (fallback)")
        if nao_catalogadas:
            log(slug, f"⚠  {len(nao_catalogadas)} normas não catalogadas: "
                     f"{', '.join(nao_catalogadas)}")

        # 10. Cabeçalho
        html = injetar_cabecalho(html, slug, catalogo.get(slug, {}))

        # 11. Salva
        destino = NORMAS / slug / "index.html"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(html, encoding="utf-8")

        manifest.set(f"site/{slug}", sha256(html))
        log(slug, f"index.html gerado ({len(html)} bytes)")

    manifest.salvar()
    gerar_indice_busca([s for s in catalogo if (NORMAS / s / "index.html").exists()])
    gerar_pagina_pendentes(catalogo)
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
    catalogo = ler_json(CATALOGO)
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
        return args_slugs
    catalogo = ler_json(CATALOGO)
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