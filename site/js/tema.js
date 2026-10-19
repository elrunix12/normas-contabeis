/* Alternância de tema. Aplica antes do render pra evitar flash. */
(function () {
  const CHAVE = "tema-nbc";
  const html = document.documentElement;

  try {
    const salvo = localStorage.getItem(CHAVE);
    if (salvo === "claro" || salvo === "escuro") {
      html.setAttribute("data-tema", salvo);
    }
  } catch (e) { /* localStorage bloqueado, ignora */ }

  document.addEventListener("DOMContentLoaded", () => {
    const btn = document.querySelector('[data-action="toggle-tema"]');
    if (!btn) return;

    const sistemaEscuro = () =>
      window.matchMedia("(prefers-color-scheme: dark)").matches;

    const temaEfetivo = () => {
      const atual = html.getAttribute("data-tema");
      if (atual) return atual;
      return sistemaEscuro() ? "escuro" : "claro";
    };

    const atualizarRotulo = () => {
      const tema = temaEfetivo();
      btn.setAttribute(
        "aria-label",
        tema === "escuro" ? "Ativar tema claro" : "Ativar tema escuro"
      );
      btn.setAttribute(
        "title",
        tema === "escuro" ? "Ativar tema claro" : "Ativar tema escuro"
      );
    };

    btn.addEventListener("click", () => {
      const novo = temaEfetivo() === "escuro" ? "claro" : "escuro";
      html.setAttribute("data-tema", novo);
      try { localStorage.setItem(CHAVE, novo); } catch (e) {}
      atualizarRotulo();
    });

    atualizarRotulo();

    window.matchMedia("(prefers-color-scheme: dark)")
      .addEventListener("change", () => {
        if (!html.getAttribute("data-tema")) atualizarRotulo();
      });
  });
})();