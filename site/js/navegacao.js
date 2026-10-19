/* Cabeçalho que se oculta ao rolar para baixo e reaparece ao rolar
   para cima. Botão "voltar ao topo" que aparece após rolar. */
(function () {
  const header = document.querySelector(".site-header");
  const limiar = 80; // px de rolagem antes de esconder
  let ultimoY = window.scrollY;
  let escondido = false;
  let agendado = false;

  // Cria o botão "voltar ao topo" via JS para não precisar mexer
  // em todos os HTMLs gerados.
  const btnTopo = document.createElement("button");
  btnTopo.type = "button";
  btnTopo.className = "botao-topo";
  btnTopo.setAttribute("aria-label", "Voltar ao topo");
  btnTopo.setAttribute("title", "Voltar ao topo");
  btnTopo.innerHTML =
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" ' +
    'stroke="currentColor" stroke-width="2" stroke-linecap="round" ' +
    'stroke-linejoin="round" aria-hidden="true" focusable="false">' +
    '<line x1="12" y1="19" x2="12" y2="5"></line>' +
    '<polyline points="5 12 12 5 19 12"></polyline>' +
    "</svg>";
  document.body.appendChild(btnTopo);

  function atualizar() {
    const y = window.scrollY;

    if (header) {
      if (y <= limiar) {
        // Perto do topo: sempre visível
        if (escondido) {
          header.classList.remove("header-oculto");
          escondido = false;
        }
      } else if (y > ultimoY + 4) {
        // Rolando para baixo
        if (!escondido) {
          header.classList.add("header-oculto");
          escondido = true;
        }
      } else if (y < ultimoY - 4) {
        // Rolando para cima
        if (escondido) {
          header.classList.remove("header-oculto");
          escondido = false;
        }
      }
    }

    if (y > 400) {
      btnTopo.classList.add("visivel");
    } else {
      btnTopo.classList.remove("visivel");
    }

    ultimoY = y;
    agendado = false;
  }

  window.addEventListener(
    "scroll",
    () => {
      if (!agendado) {
        agendado = true;
        requestAnimationFrame(atualizar);
      }
    },
    { passive: true }
  );

  btnTopo.addEventListener("click", () => {
    const suave = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: 0, behavior: suave ? "smooth" : "auto" });
  });
})();