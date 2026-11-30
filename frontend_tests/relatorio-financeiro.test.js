/**
 * Testes unitários de static/js/relatorio-financeiro.js
 * (US 30354 — gráfico de faturado, recebido e em aberto por mês).
 */
const { montarConfiguracao, iniciar } = require("../static/js/relatorio-financeiro.js");

const DADOS = {
  rotulos: ["09/2026", "10/2026", "11/2026"],
  faturado: [1200, 1500, 1100],
  recebido: [1200, 1300, 500],
  em_aberto: [0, 200, 600],
};

function montarPagina(dados = DADOS) {
  document.body.innerHTML = `
    <canvas id="relatorio-financeiro-grafico"></canvas>
    <script id="relatorio-financeiro-dados" type="application/json">${JSON.stringify(dados)}</script>`;
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("montarConfiguracao", () => {
  test("três séries de barras, uma por medida, nos meses do período", () => {
    const config = montarConfiguracao(DADOS);
    expect(config.type).toBe("bar");
    expect(config.data.labels).toEqual(DADOS.rotulos);
    expect(config.data.datasets.map((d) => d.label)).toEqual(["Faturado", "Recebido", "Em aberto"]);
    expect(config.data.datasets[2].data).toEqual([0, 200, 600]);
  });

  test("formata eixo e dica em reais", () => {
    const config = montarConfiguracao(DADOS);
    expect(config.options.scales.y.ticks.callback(1500)).toMatch(/^R\$\s1\.500,00$/);
    const dica = config.options.plugins.tooltip.callbacks.label({ dataset: { label: "Recebido" }, parsed: { y: 500 } });
    expect(dica).toMatch(/^Recebido: R\$\s500,00$/);
  });

  test("eixo começa no zero", () => {
    expect(montarConfiguracao(DADOS).options.scales.y.beginAtZero).toBe(true);
  });
});

describe("iniciar", () => {
  test("cria o gráfico no canvas com os dados do json_script", () => {
    montarPagina();
    const Chart = jest.fn(function (canvas, config) {
      this.canvas = canvas;
      this.config = config;
    });
    const grafico = iniciar(document, Chart);
    expect(Chart).toHaveBeenCalledTimes(1);
    expect(grafico.canvas.id).toBe("relatorio-financeiro-grafico");
    expect(grafico.config.data.datasets[0].data).toEqual([1200, 1500, 1100]);
  });

  test("não faz nada sem os dados (relatório vazio)", () => {
    document.body.innerHTML = '<canvas id="relatorio-financeiro-grafico"></canvas>';
    const Chart = jest.fn();
    expect(iniciar(document, Chart)).toBeNull();
    expect(Chart).not.toHaveBeenCalled();
  });

  test("não quebra se a biblioteca de gráficos não carregou", () => {
    montarPagina();
    expect(iniciar(document, undefined)).toBeNull();
  });
});
