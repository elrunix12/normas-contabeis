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

  // --- Mantém o mesmo trecho na tela quando o layout muda ---
  // Guarda o primeiro item visível (id="item-...") e a distância dele ao topo
  // da janela; depois de ligar/desligar o modo, rola até ele de novo.
  let tokenAncora = 0;

  function capturarAncora() {
    const itens = document.querySelectorAll('[id^="item-"]');
    for (const el of itens) {
      const r = el.getBoundingClientRect();
      if (r.bottom > 0) return { el: el, offset: r.top };
    }
    // Plano B: sem itens na página, guarda a proporção da rolagem
    const max = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    return { el: null, ratio: window.scrollY / max };
  }

  function aplicarAncora(a) {
    if (a.el && document.contains(a.el)) {
      const diff = a.el.getBoundingClientRect().top - a.offset;
      if (Math.abs(diff) > 1) window.scrollBy({ top: diff, behavior: "instant" });
    } else if (!a.el) {
      const max = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      window.scrollTo({ top: a.ratio * max, behavior: "instant" });
    }
  }

  // Reaplica algumas vezes, porque a tela cheia redimensiona a janela com atraso
  function manterAncora(a) {
    const meu = ++tokenAncora;
    const tentar = () => { if (meu === tokenAncora) aplicarAncora(a); };
    requestAnimationFrame(tentar);
    [100, 300, 600].forEach((ms) => setTimeout(tentar, ms));
  }

  // Se a pessoa rolar com mouse ou toque, para de corrigir
  const cancelarAncora = () => { tokenAncora++; };
  window.addEventListener("wheel", cancelarAncora, { passive: true });
  window.addEventListener("touchmove", cancelarAncora, { passive: true });

  function ativar() {
    const ancora = capturarAncora();
    document.body.classList.add("modo-projetor");
    try { localStorage.setItem(CHAVE, "1"); } catch (e) {}
    entrarTelaCheia();
    atualizarBotaoHeader();
    // Tira o foco de qualquer coisa para as setas rolarem a página
    if (document.activeElement && document.activeElement.blur) {
      document.activeElement.blur();
    }
    manterAncora(ancora);
  }

  function desativar() {
    const ancora = capturarAncora();
    document.body.classList.remove("modo-projetor");
    try { localStorage.setItem(CHAVE, "0"); } catch (e) {}
    sairTelaCheia();
    atualizarBotaoHeader();
    manterAncora(ancora);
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
