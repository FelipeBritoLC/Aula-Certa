/*
 * Gráfico do relatório financeiro (US-30354): faturado, recebido e em
 * aberto por mês. Os dados vêm do template em <script id="relatorio-
 * financeiro-dados" type="application/json"> (json_script do Django).
 */
(function () {
  "use strict";

  const CORES = { faturado: "#23302b", recebido: "#3c7a64", em_aberto: "#c97a2b" };
  const moeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

  function montarConfiguracao(dados) {
    return {
      type: "bar",
      data: {
        labels: dados.rotulos,
        datasets: [
          { label: "Faturado", data: dados.faturado, backgroundColor: CORES.faturado, borderRadius: 6 },
          { label: "Recebido", data: dados.recebido, backgroundColor: CORES.recebido, borderRadius: 6 },
          { label: "Em aberto", data: dados.em_aberto, backgroundColor: CORES.em_aberto, borderRadius: 6 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "bottom", labels: { usePointStyle: true, boxWidth: 8 } },
          tooltip: {
            callbacks: { label: (contexto) => `${contexto.dataset.label}: ${moeda.format(contexto.parsed.y)}` },
          },
        },
        scales: {
          x: { grid: { display: false } },
          y: { beginAtZero: true, ticks: { callback: (valor) => moeda.format(valor) } },
        },
      },
    };
  }

  function iniciar(raiz, ChartClasse) {
    const fonte = raiz.getElementById("relatorio-financeiro-dados");
    const canvas = raiz.getElementById("relatorio-financeiro-grafico");
    if (!fonte || !canvas || typeof ChartClasse === "undefined") return null;
    const dados = JSON.parse(fonte.textContent);
    return new ChartClasse(canvas, montarConfiguracao(dados));
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { montarConfiguracao, iniciar };
  } else {
    iniciar(document, window.Chart);
  }
})();
