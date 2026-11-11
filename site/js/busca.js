/* Busca nas normas com suporte a booleanos, frases exatas e scoring. */
(function () {
  const PARAMS = new URLSearchParams(window.location.search);
  const Q = (PARAMS.get("q") || "").trim();
  const LIMITE_GRUPOS = 20;
  const LIMITE_ITENS_POR_GRUPO = 10;

  const input = document.getElementById("q");
  const info = document.getElementById("info");
  const container = document.getElementById("resultados");
  const btnMais = document.getElementById("mais");
  const vazio = document.getElementById("estado-vazio");
  const btnLimpar = document.querySelector(".btn-limpar");

  if (!input || !info || !container) return;

  let catalogo = null;
  let indice = null;
  let normaDestacada = null;
  let normasRelacionadas = [];
  let resultadosPorNorma = {};
  let gruposOrdenados = [];
  let gruposVisiveis = 0;
  let queryGroups = []; // Estrutura de busca parseada
  let modoExato = false; // true quando a busca usa aspas, AND, OR ou exclusão (-termo)

  function normalizar(s) {
    return s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }

  function simplificar(t) {
    if (t.length <= 3) return t;
    if (t.endsWith("oes")) return t.slice(0, -3) + "ao";
    if (t.endsWith("aes")) return t.slice(0, -3) + "ao";
    if (t.endsWith("ais")) return t.slice(0, -3) + "al";
    if (t.endsWith("eis")) return t.slice(0, -3) + "el";
    if (t.endsWith("ois")) return t.slice(0, -3) + "ol";
    if (t.endsWith("is"))  return t.slice(0, -2) + "il";
    if (t.endsWith("ns"))  return t.slice(0, -2) + "m";
    if (t.endsWith("es"))  return t.slice(0, -2);
    if (t.endsWith("s"))   return t.slice(0, -1);
    return t;
  }

  function detectarNorma(q) {
    let qn = normalizar(q);
    qn = qn.replace(/"([^"]+)"/g, " "); // Ignora o que está entre aspas
    if (/\bestr\w*|\bconc\w*/.test(qn)) return "nbc-tg-estrutura-conceitual";
    const m = qn.match(/\b(?:nbc\s*tg\s*|tg\s*|nbc\s*)(\d{1,3})\b/);
    if (m) return `nbc-tg-${parseInt(m[1])}`;
    return null;
  }

  function querTodasNormas(q) {
    let qn = normalizar(q);
    qn = qn.replace(/"([^"]+)"/g, " ");
    return /^(nbc|nbc\s+tg|tg|normas?)$/.test(qn.trim());
  }

  function nomeNorma(slug) {
    if (slug === "nbc-tg-estrutura-conceitual") return "NBC TG Estrutura Conceitual";
    const i = catalogo[slug] || {};
    const num = slug.replace("nbc-tg-", "").toUpperCase();
    const rev = i.revisao ? ` (${i.revisao})` : "";
    return `NBC TG ${num}${rev}`;
  }

    function numeroNorma(slug) {
    if (slug === "nbc-tg-estrutura-conceitual") return null;
    return parseInt(slug.replace("nbc-tg-", "")) || 9999;
  }

  // NOVO: Função que define a ordem (Estrutura primeiro, depois 1, 2, 3...)
  function chaveOrdenacaoNorma(slug) {
    if (slug === "nbc-tg-estrutura-conceitual") return 0;
    const n = numeroNorma(slug);
    return n === null ? 9999 : n;
  }

  function escaparRegex(s) {
    return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  // --- PARSER DE QUERY (Novo) ---
  function extrairQueryLimpa(q) {
    let qn = normalizar(q);
    const frases = [];
    qn = qn.replace(/"([^"]+)"/g, (m, p1) => {
      frases.push(p1);
      return `__FRASE_${frases.length - 1}__`;
    });
    qn = qn.replace(/\b(?:nbc\s*tg\s*|tg\s*|nbc\s*)(\d{1,3})\b/g, " ");
    qn = qn.replace(/\bestrutura\s+conceitual\b/g, " ");
    qn = qn.replace(/\b(?:nbc|tg|normas?)\b/g, " ");
    qn = qn.replace(/__FRASE_(\d+)__/g, (m, idx) => `"${frases[parseInt(idx)]}"`);
    return qn;
  }

  function parseQuery(q) {
    const qn = extrairQueryLimpa(q);
    const regex = /(-?)"([^"]+)"|([^\s]+)/g;
    let match;
    const tokens = [];
    while ((match = regex.exec(qn)) !== null) {
      if (match[2] !== undefined) {
        const val = match[2].trim();
        if (val.length > 0) tokens.push({ type: 'TERM', value: val, isPhrase: true, isNegative: match[1] === '-' });
      } else {
        let val = match[3];
        let isNeg = val.startsWith('-');
        if (isNeg) val = val.substring(1);
        if (val.length === 0) continue;
        const upper = val.toUpperCase();
        if (upper === 'OR' || upper === 'AND') {
          tokens.push({ type: upper });
        } else {
          tokens.push({ type: 'TERM', value: val, isPhrase: false, isNegative: isNeg });
        }
      }
    }
    return tokens;
  }

  function buildGroups(tokens) {
    const groups = [];
    let currentGroup = [];
    for (const token of tokens) {
      if (token.type === 'OR') {
        if (currentGroup.length > 0) { groups.push(currentGroup); currentGroup = []; }
      } else if (token.type === 'TERM') {
        currentGroup.push(token);
      }
    }
    if (currentGroup.length > 0) groups.push(currentGroup);
    return groups;
  }

  // --- BUSCA EXATA (aspas / AND / OR / -exclusão) ---
  // Fronteira de palavra: só conta como "palavra inteira" se o caractere
  // vizinho NÃO for letra/número (o texto já está sem acentos e em minúsculas).
  const RE_PALAVRA = /\w/;

  function ocorrenciasExatas(texto, valor) {
    const res = [];
    if (!valor) return res;
    let i = texto.indexOf(valor);
    while (i !== -1) {
      const fim = i + valor.length;
      const antes = i === 0 ? "" : texto[i - 1];
      const depois = fim >= texto.length ? "" : texto[fim];
      if (!RE_PALAVRA.test(antes) && !RE_PALAVRA.test(depois)) res.push([i, fim]);
      i = texto.indexOf(valor, i + 1);
    }
    return res;
  }

  function temPalavraExata(texto, valor) {
    if (!valor) return false;
    let i = texto.indexOf(valor);
    while (i !== -1) {
      const fim = i + valor.length;
      const antes = i === 0 ? "" : texto[i - 1];
      const depois = fim >= texto.length ? "" : texto[fim];
      if (!RE_PALAVRA.test(antes) && !RE_PALAVRA.test(depois)) return true;
      i = texto.indexOf(valor, i + 1);
    }
    return false;
  }

  function pontuarItem(item, grupos) {
    let maxScore = 0;
    for (const g of grupos) {
      let scoreGrupo = 0;
      let valido = true;
      for (const term of g) {
        let scoreTerm = 0;
        if (modoExato) {
          // Com operadores: só a palavra (ou frase) exata, sem plural,
          // sem prefixo e sem trecho no meio de outra palavra.
          if (temPalavraExata(item.busca, term.value)) scoreTerm = term.isPhrase ? 10 : 4;
        } else {
          // Busca simples: tolera plural, prefixo e trecho.
          if (item.palavras.some(p => p === term.value || simplificar(p) === term.value)) scoreTerm = 4;
          else if (term.value.length >= 3 && item.palavras.some(p => p.startsWith(term.value))) scoreTerm = 2;
          else if (item.busca.includes(term.value)) scoreTerm = 1;
        }
        if (term.isNegative) {
          if (scoreTerm > 0) { valido = false; break; }
        } else {
          if (scoreTerm === 0) { valido = false; break; }
          scoreGrupo += scoreTerm;
        }
      }
      if (valido && scoreGrupo > maxScore) maxScore = scoreGrupo;
    }
    return maxScore;
  }

  // --- DESTAQUE (amarelo) ---
  const MAPA_HTML = { "&": "&amp;", "<": "&lt;", ">": "&gt;" };
  function escaparHtml(s) {
    return s.replace(/[&<>]/g, (c) => MAPA_HTML[c]);
  }

  // Normaliza o texto original (sem acento, minúsculo) guardando, para cada
  // caractere normalizado, a posição correspondente no texto original.
  function normalizarComMapa(texto) {
    let norm = "";
    const mapa = [];
    for (let i = 0; i < texto.length; i++) {
      const n = texto[i].normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
      for (let k = 0; k < n.length; k++) { norm += n[k]; mapa.push(i); }
    }
    return { norm, mapa };
  }

  function intervalosDestaque(texto) {
    const { norm, mapa } = normalizarComMapa(texto);
    const brutos = []; // intervalos no texto normalizado

    for (const g of queryGroups) {
      for (const term of g) {
        if (term.isNegative) continue;
        const v = term.value;
        if (!v) continue;

        if (modoExato) {
          // Mesma regra da pontuação: só palavra/frase inteira.
          brutos.push(...ocorrenciasExatas(norm, v));
        } else {
          if (v.length < 2) continue;
          // Trecho (cobre igual e prefixo)
          let i = norm.indexOf(v);
          while (i !== -1) {
            brutos.push([i, i + v.length]);
            i = norm.indexOf(v, i + v.length);
          }
          // Variações (plural): destaca a palavra inteira
          const re = /\w+/g;
          let m;
          while ((m = re.exec(norm)) !== null) {
            if (m[0] !== v && simplificar(m[0]) === v) brutos.push([m.index, m.index + m[0].length]);
          }
        }
      }
    }
    if (!brutos.length) return [];

    // Converte para posições do texto original e junta intervalos sobrepostos.
    const orig = brutos
      .map(([a, b]) => [mapa[a], mapa[b - 1] + 1])
      .sort((x, y) => x[0] - y[0] || y[1] - x[1]);
    const juntos = [orig[0].slice()];
    for (let k = 1; k < orig.length; k++) {
      const ult = juntos[juntos.length - 1];
      if (orig[k][0] <= ult[1]) ult[1] = Math.max(ult[1], orig[k][1]);
      else juntos.push(orig[k].slice());
    }
    return juntos;
  }

  function highlight(texto) {
    const intervalos = intervalosDestaque(texto);
    if (!intervalos.length) return escaparHtml(texto);
    let html = "";
    let pos = 0;
    for (const [a, b] of intervalos) {
      html += escaparHtml(texto.slice(pos, a));
      html += `<mark>${escaparHtml(texto.slice(a, b))}</mark>`;
      pos = b;
    }
    return html + escaparHtml(texto.slice(pos));
  }

  // --- RENDERIZAÇÃO ---
  function numeroItem(anchor) {
    const m = anchor.match(/^#item-([\w-]+)$/);
    return m ? m[1].replace(/-/g, ".") : "";
  }

  async function carregarDados() {
    const [cat, ind] = await Promise.all([
      fetch("catalogo.json").then((r) => r.json()),
      fetch("site/indice-busca.json").then((r) => r.json()),
    ]);
    catalogo = {};
    for (const k in cat) {
      const slug = k.replace(/^nbc-tg-0*(\d+)$/, "nbc-tg-$1");
      catalogo[slug] = cat[k];
    }
    indice = ind.map((e) => {
      const busca = normalizar(e.texto);
      return { ...e, busca, palavras: busca.split(/\W+/).filter(Boolean) };
    });
  }

  function construirGrupo(slug, entradas, pontuacoes) {
    const sec = document.createElement("section");
    sec.className = "grupo";
    const header = document.createElement("header");
    header.className = "grupo-header";
    const a = document.createElement("a");
    a.href = `site/normas/${slug}/index.html`;
    a.textContent = nomeNorma(slug);
    header.appendChild(a);
    const meta = document.createElement("span");
    meta.className = "grupo-meta";
    meta.textContent = ` — ${entradas.length} ${entradas.length === 1 ? "resultado" : "resultados"}`;
    header.appendChild(meta);
    sec.appendChild(header);

    const infoNorma = catalogo[slug] || {};
    if (infoNorma.titulo) {
      const t = document.createElement("p");
      t.className = "grupo-titulo";
      t.textContent = infoNorma.titulo;
      sec.appendChild(t);
    }

    const ordenadas = entradas.map((e, i) => ({ e, p: pontuacoes[i] })).sort((a, b) => b.p - a.p).slice(0, LIMITE_ITENS_POR_GRUPO).map((x) => x.e);
    const ul = document.createElement("ul");
    ul.className = "grupo-itens";
    for (const e of ordenadas) {
      const li = document.createElement("li");
      const link = document.createElement("a");
      link.href = `site/normas/${slug}/index.html${e.anchor}`;
      const num = numeroItem(e.anchor);
      if (num) {
        const metaItem = document.createElement("span");
        metaItem.className = "item-meta";
        metaItem.textContent = `Item ${num}`;
        link.appendChild(metaItem);
      }
      const trecho = document.createElement("span");
      trecho.className = "item-trecho";
      trecho.innerHTML = highlight(e.texto);
      link.appendChild(trecho);
      li.appendChild(link);
      ul.appendChild(li);
    }
    sec.appendChild(ul);

    if (entradas.length > LIMITE_ITENS_POR_GRUPO) {
      const p = document.createElement("p");
      p.className = "grupo-mais";
      const rest = entradas.length - LIMITE_ITENS_POR_GRUPO;
      p.textContent = `e mais ${rest} ${rest === 1 ? "resultado" : "resultados"} nesta norma — clique no título acima para ver a norma completa.`;
      sec.appendChild(p);
    }
    return sec;
  }

  function construirBlocoNormas() {
    const sec = document.createElement("section");
    sec.className = "grupo";
    const header = document.createElement("header");
    header.className = "grupo-header";
    header.textContent = "Todas as normas";
    sec.appendChild(header);
    const ul = document.createElement("ul");
    ul.className = "grupo-itens grupo-itens-normas";
    const slugs = Object.keys(catalogo).sort((a, b) => chaveOrdenacaoNorma(a) - chaveOrdenacaoNorma(b));
    for (const slug of slugs) {
      const li = document.createElement("li");
      const a = document.createElement("a");
      a.href = `site/normas/${slug}/index.html`;
      const meta = document.createElement("span");
      meta.className = "item-meta";
      meta.textContent = nomeNorma(slug);
      a.appendChild(meta);
      const t = document.createElement("span");
      t.className = "item-trecho";
      t.textContent = catalogo[slug].titulo || "";
      a.appendChild(t);
      li.appendChild(a);
      ul.appendChild(li);
    }
    sec.appendChild(ul);
    return sec;
  }

  function construirNormasRelacionadas() {
    if (!normaDestacada || !normasRelacionadas.length) return null;
    const sec = document.createElement("section");
    sec.className = "grupo relacionadas";
    const h = document.createElement("header");
    h.className = "grupo-header";
    h.textContent = "Normas relacionadas";
    sec.appendChild(h);
    const p = document.createElement("p");
    p.className = "grupo-titulo";
    p.textContent = `Se você procura um número próximo de ${nomeNorma(normaDestacada).match(/\d+/)?.[0] || ""}:`;
    sec.appendChild(p);
    const ul = document.createElement("ul");
    ul.className = "grupo-itens grupo-itens-normas";
    for (const rel of normasRelacionadas) {
      const li = document.createElement("li");
      const a = document.createElement("a");
      a.href = `busca.html?q=${encodeURIComponent(rel)}`;
      const meta = document.createElement("span");
      meta.className = "item-meta";
      meta.textContent = nomeNorma(rel);
      a.appendChild(meta);
      const t = document.createElement("span");
      t.className = "item-trecho";
      t.textContent = catalogo[rel]?.titulo || "";
      a.appendChild(t);
      li.appendChild(a);
      ul.appendChild(li);
    }
    sec.appendChild(ul);
    return sec;
  }

  function renderizarPagina() {
    const prox = gruposVisiveis + LIMITE_GRUPOS;
    for (let i = gruposVisiveis; i < Math.min(prox, gruposOrdenados.length); i++) {
      const slug = gruposOrdenados[i];
      const grupo = resultadosPorNorma[slug];
      container.appendChild(construirGrupo(slug, grupo.entradas, grupo.scores));
    }
    gruposVisiveis = Math.min(prox, gruposOrdenados.length);
    btnMais.hidden = gruposVisiveis >= gruposOrdenados.length;
  }

  function calcularRelacionadas(slug) {
    const n = numeroNorma(slug);
    if (n === null) return [];
    const nStr = String(n);
    if (nStr.length > 2) return [];
    const rel = [];
    for (const k of Object.keys(catalogo)) {
      const kk = numeroNorma(k);
      if (kk === null || kk === n) continue;
      if (String(kk).startsWith(nStr)) rel.push(k);
    }
    rel.sort((a, b) => numeroNorma(a) - numeroNorma(b));
    return rel.slice(0, 10);
  }

  async function init() {
    input.value = Q;
    atualizarLimpar();
    input.focus();

    if (!Q) {
      info.textContent = "Digite um termo para buscar.";
      return;
    }

    try { await carregarDados(); }
    catch (e) { info.textContent = "Erro ao carregar dados de busca."; console.error(e); return; }

    if (querTodasNormas(Q)) {
      container.appendChild(construirBlocoNormas());
      info.textContent = `${Object.keys(catalogo).length} normas disponíveis. Refine a busca no campo acima.`;
      return;
    }

    normaDestacada = detectarNorma(Q);
    const tokensQuery = parseQuery(Q);
    queryGroups = buildGroups(tokensQuery);
    // Operadores => correspondência exata (palavra inteira), sem variações
    modoExato = tokensQuery.some(
      (t) => t.type === "AND" || t.type === "OR" || t.isPhrase || t.isNegative
    );

    if (queryGroups.length === 0) {
      if (normaDestacada) {
        normasRelacionadas = calcularRelacionadas(normaDestacada);
        const entradas = indice.filter((e) => e.norma === normaDestacada);
        if (entradas.length) {
          resultadosPorNorma[normaDestacada] = { entradas, scores: entradas.map(() => 0) };
          gruposOrdenados = [normaDestacada];
          info.textContent = `${entradas.length} ${entradas.length === 1 ? "resultado" : "resultados"} em ${nomeNorma(normaDestacada)}`;
          renderizarPagina();
        }
        const relBlock = construirNormasRelacionadas();
        if (relBlock) container.appendChild(relBlock);
      } else {
        info.textContent = "Digite um termo para buscar.";
      }
      return;
    }

    let hits = [];
    for (const e of indice) {
      const p = pontuarItem(e, queryGroups);
      if (p > 0) hits.push({ e, p });
    }

    if (hits.length === 0) {
      const fallbackGroups = [];
      for (const g of queryGroups) {
        for (const term of g) {
          if (!term.isNegative) fallbackGroups.push([term]);
        }
      }
      if (fallbackGroups.length > 1) {
        for (const e of indice) {
          const p = pontuarItem(e, fallbackGroups);
          if (p > 0) hits.push({ e, p });
        }
        if (hits.length > 0) {
           info.textContent = "Nenhum resultado exato. Mostrando resultados aproximados.";
        }
      }
    }

    if (hits.length === 0) {
      vazio.hidden = false;
      return;
    }

    resultadosPorNorma = {};
    for (const h of hits) {
      const slug = h.e.norma;
      if (!resultadosPorNorma[slug]) resultadosPorNorma[slug] = { entradas: [], scores: [] };
      resultadosPorNorma[slug].entradas.push(h.e);
      resultadosPorNorma[slug].scores.push(h.p);
    }

    gruposOrdenados = Object.keys(resultadosPorNorma).sort((a, b) => {
      if (a === normaDestacada) return -1;
      if (b === normaDestacada) return 1;
      return chaveOrdenacaoNorma(a) - chaveOrdenacaoNorma(b);
    });

    const total = hits.length;
    const nM = gruposOrdenados.length;
    info.textContent = `Aproximadamente ${total} ${total === 1 ? "resultado" : "resultados"} em ${nM} ${nM === 1 ? "norma" : "normas"}`;

    renderizarPagina();
  }

  function atualizarLimpar() {
    if (btnLimpar) btnLimpar.hidden = !input.value;
  }

  input.addEventListener("input", atualizarLimpar);
  if (btnLimpar) {
    btnLimpar.addEventListener("click", () => {
      input.value = ""; input.focus(); atualizarLimpar();
    });
  }
  if (btnMais) btnMais.addEventListener("click", renderizarPagina);

  document.addEventListener("keydown", (e) => {
    const isInput = ["INPUT", "TEXTAREA"].includes(e.target.tagName) || e.target.isContentEditable;
    if (e.key === "/" && !isInput) { e.preventDefault(); input.focus(); }
    else if (e.key === "Escape" && document.activeElement === input) { input.blur(); }
  });

  init();
})();