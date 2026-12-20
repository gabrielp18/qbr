// Página inicial do qbr: copiar o comando, o gráfico do exemplo e a animação da sessão.
(function () {
  "use strict";

  var bt = document.getElementById("copiar");
  if (bt && navigator.clipboard) {
    bt.addEventListener("click", function () {
      navigator.clipboard.writeText("pip install qbr").then(function () {
        bt.textContent = "Copiado";
        setTimeout(function () { bt.textContent = "Copiar"; }, 1600);
      });
    });
  }

  // gráfico: diferença acumulada entre CDI + 1,29% e 110% do CDI, por R$ 1 milhão
  var svg = document.getElementById("graf-dif");
  var d = window.QBR && window.QBR.diferenca;
  var sessao = document.getElementById("sessao");
  if (svg && d) {
    var W = 640, H = 200, m = { l: 46, r: 12, t: 10, b: 24 };
    var dia = function (s) { return new Date(s + "T12:00:00").getTime(); };
    var t0 = dia(d[0][0]), t1 = dia(d[d.length - 1][0]), ymax = 4000;
    var x = function (t) { return m.l + (t - t0) / (t1 - t0) * (W - m.l - m.r); };
    var y = function (v) { return m.t + (1 - v / ymax) * (H - m.t - m.b); };
    var ns = "http://www.w3.org/2000/svg";
    var el = function (n, a) { var e = document.createElementNS(ns, n); for (var k in a) e.setAttribute(k, a[k]); return e; };
    var defs = el("defs", {});
    var g = el("linearGradient", { id: "grad", x1: 0, x2: 1, y1: 0, y2: 0 });
    g.appendChild(el("stop", { offset: "0", "stop-color": "#24C3F0" }));
    g.appendChild(el("stop", { offset: "1", "stop-color": "#2EE6C3" }));
    var ga = el("linearGradient", { id: "grad-area", x1: 0, x2: 0, y1: 0, y2: 1 });
    ga.appendChild(el("stop", { offset: "0", "stop-color": "#24C3F0", "stop-opacity": ".22" }));
    ga.appendChild(el("stop", { offset: "1", "stop-color": "#24C3F0", "stop-opacity": "0" }));
    defs.appendChild(g); defs.appendChild(ga); svg.appendChild(defs);
    var eixo = el("g", { "class": "eixo" });
    [0, 1000, 2000, 3000, 4000].forEach(function (v) {
      eixo.appendChild(el("line", { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), stroke: "#16304D", "stroke-width": 1 }));
      var tx = el("text", { x: m.l - 8, y: y(v) + 4, "text-anchor": "end" });
      tx.textContent = v === 0 ? "0" : (v / 1000) + " mil";
      eixo.appendChild(tx);
    });
    ["2024", "2025", "2026"].forEach(function (a) {
      var tx = el("text", { x: x(dia(a + "-01-01")), y: H - 6, "text-anchor": "middle" });
      tx.textContent = a;
      eixo.appendChild(tx);
    });
    svg.appendChild(eixo);
    var pts = d.map(function (p) { return x(dia(p[0])).toFixed(1) + "," + y(p[1]).toFixed(1); });
    svg.appendChild(el("path", { d: "M" + pts.join("L") + "L" + x(t1) + "," + y(0) + "L" + x(t0) + "," + y(0) + "Z", fill: "url(#grad-area)" }));
    var linha = el("path", { id: "linha-dif", d: "M" + pts.join("L"), fill: "none", stroke: "url(#grad)", "stroke-width": 2.2, "stroke-linejoin": "round" });
    svg.appendChild(linha);
    var ult = d[d.length - 1];
    svg.appendChild(el("circle", { cx: x(t1), cy: y(ult[1]), r: 3.5, fill: "#2EE6C3" }));
    var rot = el("text", { x: x(t1) - 8, y: y(ult[1]) - 10, "text-anchor": "end", fill: "#E4EEF8", "font-family": "JetBrains Mono, monospace", "font-size": 12 });
    rot.textContent = "R$ " + Math.round(ult[1]).toLocaleString("pt-BR");
    svg.appendChild(rot);
    sessao.style.setProperty("--comp", linha.getTotalLength());
  }

  // uma animação só: as linhas de código entram, depois a saída, depois o gráfico
  if (!sessao) return;
  var passos = Array.prototype.slice.call(sessao.querySelectorAll(".linha-cod"));
  passos.push(sessao.querySelector(".resultado"), sessao.querySelector(".grafico"));
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    passos.forEach(function (p) { p.classList.add("mostra"); });
    return;
  }
  var n = passos.length - 2;
  passos.forEach(function (p, i) {
    setTimeout(function () { p.classList.add("mostra"); }, 300 + (i < n ? i * 180 : n * 180 + (i - n + 1) * 380));
  });
})();
