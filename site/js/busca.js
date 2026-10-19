/* Busca no índice de normas. Carrega site/indice-busca.json uma vez,
   filtra por substring conforme o usuário digita.
   Por padrão mostra os 20 primeiros; botão "Ver todos" expande. */
(function () {
  const URL_INDICE = "site/indice-busca.json";
  const LIMITE = 20;
  const DEBOUNCE_MS = 200;

  const input = document.getElementById("busca");
  const alvo = document.getElementById("resultados-busca");
  if (!input || !alvo) return;

  let indice = null;
  let carregando = false;
  let erro = false;
  let timer = null;
  let ultimosResultados = [];
  let mostrarTodos = false;

  function normalizar(texto) {
    return texto
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "");
  }

  function nomeNorma(slug) {
    if (slug === "nbc-tg-estrutura-conceitual") {
      return "NBC TG Estrutura Conceitual";
    }
    return "NBC TG " + slug.replace("nbc-tg-", "").toUpperCase();
  }

  async function carregarIndice() {
    if (indice !== null || carregando || erro) return;
    carregando = true;
    try {
      const resp = await fetch(URL_INDICE);
      if (!resp.ok) throw new Error("HTTP " + resp.status);
      const bruto = await resp.json();
      indice = bruto.map((item) => ({
        norma: item.norma,
        anchor: item.anchor,
        texto: item.texto,
        busca: normalizar(item.texto),
      }));
    } catch (e) {
      erro = true;
      console.error("Falha ao carregar índice:", e);
    } finally {
      carregando = false;
    }
  }

  function criarItem(item) {
    const li = document.createElement("li");
    li.className = "resultado-item";

    const a = document.createElement("a");
    a.href = `site/normas/${item.norma}/index.html${item.anchor}`;

    const norma = document.createElement("span");
    norma.className = "resultado-norma";
    norma.textContent = nomeNorma(item.norma);

    const trecho = document.createElement("span");
    trecho.className = "resultado-trecho";
    trecho.textContent = item.texto;

    a.append(norma, trecho);
    li.appendChild(a);
    return li;
  }

  function renderizarResultados() {
    alvo.innerHTML = "";

    const total = ultimosResultados.length;
    if (total === 0) {
      alvo.innerHTML =
        '<p class="resultado-aviso">Nenhum resultado encontrado.</p>';
      return;
    }

    const visiveis = mostrarTodos
      ? ultimosResultados
      : ultimosResultados.slice(0, LIMITE);

    const ul = document.createElement("ul");
    ul.className = "resultado-lista";
    for (const item of visiveis) {
      ul.appendChild(criarItem(item));
    }
    alvo.appendChild(ul);

    // Rodapé com contagem e (se houver mais) botão "Ver todos"
    const aviso = document.createElement("p");
    aviso.className = "resultado-aviso";

    if (mostrarTodos || total <= LIMITE) {
      aviso.textContent = `${total} ${total === 1 ? "resultado" : "resultados"}.`;
    } else {
      aviso.textContent = `Mostrando ${LIMITE} de ${total} resultados. `;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "resultado-ver-todos";
      btn.textContent = "Ver todos";
      btn.addEventListener("click", () => {
        mostrarTodos = true;
        renderizarResultados();
      });
      aviso.appendChild(btn);
    }
    alvo.appendChild(aviso);
  }

  function buscar(consulta) {
    alvo.innerHTML = "";

    const termo = normalizar(consulta.trim());
    mostrarTodos = false;
    ultimosResultados = [];

    if (termo.length < 2) return;

    if (erro) {
      alvo.innerHTML =
        '<p class="resultado-aviso">Não foi possível carregar o índice de busca.</p>';
      return;
    }
    if (indice === null) {
      alvo.innerHTML = '<p class="resultado-aviso">Carregando índice…</p>';
      return;
    }

    for (const item of indice) {
      if (item.busca.includes(termo)) {
        ultimosResultados.push(item);
      }
    }
    renderizarResultados();
  }

  function aoDigitar() {
    if (indice === null && !carregando && !erro) {
      carregarIndice().then(() => buscar(input.value));
    }
    clearTimeout(timer);
    timer = setTimeout(() => buscar(input.value), DEBOUNCE_MS);
  }

  input.addEventListener("input", aoDigitar);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") e.preventDefault();
  });
})();