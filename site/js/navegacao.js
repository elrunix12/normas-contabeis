(function () {
  const header = document.querySelector(".site-header");
  const btnMenu = document.querySelector(".btn-menu");
  const siteNav = document.querySelector(".site-nav");
  const limiar = 80;
  let ultimoY = window.scrollY;
  let escondido = false;

  // --- Botão voltar ao topo ---
  const btnTopo = document.createElement("button");
  btnTopo.type = "button";
  btnTopo.className = "botao-topo";
  btnTopo.setAttribute("aria-label", "Voltar ao topo");
  btnTopo.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><line x1="12" y1="19" x2="12" y2="5"></line><polyline points="5 12 12 5 19 12"></polyline></svg>';
  document.body.appendChild(btnTopo);

  // --- Menu ---
  function fecharMenu() {
    if (!siteNav || !btnMenu) return;
    siteNav.classList.remove("aberto");
    btnMenu.setAttribute("aria-expanded", "false");
    btnMenu.setAttribute("aria-label", "Abrir menu");
    // Força o header a ficar visível ao fechar
    header.classList.remove("header-oculto");
    escondido = false;
    ultimoY = window.scrollY;
  }

  function alternarMenu() {
    if (!siteNav || !btnMenu) return;
    const aberto = siteNav.classList.toggle("aberto");
    btnMenu.setAttribute("aria-expanded", aberto ? "true" : "false");
    btnMenu.setAttribute("aria-label", aberto ? "Fechar menu" : "Abrir menu");
    
    // Sempre que clicar, garante que o header não está escondido
    header.classList.remove("header-oculto");
    escondido = false;
  }

  if (btnMenu && siteNav) {
    btnMenu.addEventListener("click", alternarMenu);
    siteNav.addEventListener("click", (e) => {
      if (e.target.tagName === "A") fecharMenu();
    });
    document.addEventListener("click", (e) => {
      if (siteNav.classList.contains("aberto") && !e.target.closest(".site-header")) {
        fecharMenu();
      }
    });
  }

  // --- Rolagem ---
  window.addEventListener("scroll", () => {
    // Se o menu está aberto, IGNORA a rolagem totalmente
    if (siteNav && siteNav.classList.contains("aberto")) return;

    const y = window.scrollY;
    
    if (header) {
      if (y <= limiar) {
        header.classList.remove("header-oculto");
        escondido = false;
      } else if (y > ultimoY + 4 && !escondido) {
        header.classList.add("header-oculto");
        escondido = true;
      } else if (y < ultimoY - 4 && escondido) {
        header.classList.remove("header-oculto");
        escondido = false;
      }
    }

    if (y > 400) {
      btnTopo.classList.add("visivel");
    } else {
      btnTopo.classList.remove("visivel");
    }

    ultimoY = y;
  }, { passive: true });

  btnTopo.addEventListener("click", () => {
    window.scrollTo({ top: 0, behavior: "smooth" });
  });
})();