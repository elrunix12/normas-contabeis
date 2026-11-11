/* Modo projetor. Simples: só ativa/desativa e tira o foco do botão,
   pra que as setas do teclado rolem a página normalmente. */
(function () {
  const CHAVE = "projetor-nbc";
  const html = document.documentElement;

  const params = new URLSearchParams(window.location.search);
  const naUrl = params.get("modo") === "projetor";

  let ativo = false;
  if (naUrl) {
    ativo = true;
    try { localStorage.setItem(CHAVE, "1"); } catch (e) {}
  } else {
    try { ativo = localStorage.getItem(CHAVE) === "1"; } catch (e) {}
  }

  if (ativo) {
    document.body.classList.add("modo-projetor");
  }

  function entrarTelaCheia() {
    if (!document.fullscreenElement && html.requestFullscreen) {
      html.requestFullscreen().catch(() => {});
    }
  }

  function sairTelaCheia() {
    if (document.fullscreenElement && document.exitFullscreen) {
      document.exitFullscreen().catch(() => {});
    }
  }

  function atualizarBotaoHeader() {
    const btn = document.querySelector('[data-action="toggle-projetor"]');
    if (!btn) return;
    const ligado = document.body.classList.contains("modo-projetor");
    btn.setAttribute("aria-pressed", ligado ? "true" : "false");
    const rotulo = ligado ? "Sair do modo projetor" : "Modo projetor";
    btn.setAttribute("aria-label", rotulo);
    btn.setAttribute("title", rotulo + " (Shift+P)");
  }

  function ativar() {
    document.body.classList.add("modo-projetor");
    try { localStorage.setItem(CHAVE, "1"); } catch (e) {}
    entrarTelaCheia();
    atualizarBotaoHeader();
    // Tira o foco de qualquer coisa para as setas rolarem a página
    if (document.activeElement && document.activeElement.blur) {
      document.activeElement.blur();
    }
  }

  function desativar() {
    document.body.classList.remove("modo-projetor");
    try { localStorage.setItem(CHAVE, "0"); } catch (e) {}
    sairTelaCheia();
    atualizarBotaoHeader();
  }

  function alternar() {
    if (document.body.classList.contains("modo-projetor")) {
      desativar();
    } else {
      ativar();
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    const btnSair = document.createElement("button");
    btnSair.type = "button";
    btnSair.className = "botao-sair-projetor";
    btnSair.setAttribute("aria-label", "Sair do modo projetor");
    btnSair.textContent = "Sair (ESC)";
    document.body.appendChild(btnSair);
    btnSair.addEventListener("click", desativar);

    const btnHeader = document.querySelector('[data-action="toggle-projetor"]');
    if (btnHeader) btnHeader.addEventListener("click", alternar);
    atualizarBotaoHeader();

    if (window.location.search.includes("modo=")) {
      const url = new URL(window.location.href);
      url.searchParams.delete("modo");
      window.history.replaceState({}, "", url);
    }

    // Shift+P alterna
    document.addEventListener("keydown", (e) => {
      if (e.shiftKey && (e.key === "P" || e.key === "p")) {
        const alvo = e.target;
        const tag = alvo && alvo.tagName;
        if (tag === "INPUT" || tag === "TEXTAREA" || alvo.isContentEditable) return;
        e.preventDefault();
        alternar();
      }
    });
  });

  document.addEventListener("fullscreenchange", () => {
    if (!document.fullscreenElement && document.body.classList.contains("modo-projetor")) {
      desativar();
    }
  });
})();