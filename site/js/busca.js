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

  function pontuarItem(item, grupos) {
    let maxScore = 0;
    for (const g of grupos) {
      let scoreGrupo = 0;
      let valido = true;
      for (const term of g) {
        let scoreTerm = 0;
        if (term.isPhrase) {
          if (item.busca.includes(term.value)) scoreTerm = 10;
        } else {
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

    function highlight(texto) {
    // 1. Extrai as palavras da busca para destacar
    const palavras = [];
    for (const g of queryGroups) {
      for (const term of g) {
        if (!term.isNegative) palavras.push(term.value);
      }
    }
    const unicos = [...new Set(palavras)].filter(t => t.length >= 2).sort((a, b) => b.length - a.length);
    
    // 2. Se não houver termos, apenas retorna o texto seguro
    if (unicos.length === 0) {
      return texto.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
    }

    // 3. Cria o regex e divide o texto
    const regexSafe = unicos.map(escaparRegex).join("|");
    const re = new RegExp(`(${regexSafe})`, "gi");
    const partes = texto.split(re);

    // 4. Reconstrói o texto aplicando a tag <mark> de forma segura
    return partes.map((parte, index) => {
      const escapado = parte.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
      // Índices ímpares são os pedaços que casaram com a busca
      if (index % 2 === 1) {
        return `<mark>${escapado}</mark>`;
      }
      return escapado;
    }).join("");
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
    queryGroups = buildGroups(parseQuery(Q));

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