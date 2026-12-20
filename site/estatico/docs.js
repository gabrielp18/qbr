// Páginas de documentação do qbr: botão de copiar, busca de funções e índice da página.
(function () {
  "use strict";
  var raiz = document.body.getAttribute("data-raiz") || "";

  // botão de copiar em cada bloco de código
  document.querySelectorAll(".codigo").forEach(function (bloco) {
    var pre = bloco.querySelector("pre");
    if (!pre || !navigator.clipboard) return;
    var b = document.createElement("button");
    b.type = "button";
    b.className = "copiar";
    b.textContent = "Copiar";
    b.addEventListener("click", function () {
      navigator.clipboard.writeText(pre.innerText.replace(/\n$/, "")).then(function () {
        b.textContent = "Copiado";
        setTimeout(function () { b.textContent = "Copiar"; }, 1600);
      });
    });
    bloco.appendChild(b);
  });

  // busca
  var campo = document.getElementById("busca");
  var lista = document.getElementById("resultados");
  var indice = window.QBR_INDICE || [];
  var achados = [];
  var atual = -1;

  function normal(t) {
    return t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  }
  indice.forEach(function (it) {
    it._n = normal(it.n);
    it._curto = normal(it.n.split(".").pop());
    it._d = normal(it.d || "");
  });

  function procurar(q) {
    q = normal(q.trim());
    if (!q) return [];
    var termos = q.split(/\s+/);
    var saida = [];
    indice.forEach(function (it) {
      var nota = 0;
      if (it._curto === q) nota = 100;
      else if (it._curto.indexOf(q) === 0) nota = 80;
      else if (it._n.indexOf(q) !== -1) nota = 60;
      else if (termos.every(function (t) { return it._n.indexOf(t) !== -1 || it._d.indexOf(t) !== -1; })) nota = 20;
      if (nota) {
        if (it.t === "método" || it.t === "propriedade") nota -= 5;
        saida.push({ it: it, nota: nota });
      }
    });
    saida.sort(function (a, b) { return b.nota - a.nota || a.it.n.length - b.it.n.length; });
    return saida.slice(0, 10).map(function (x) { return x.it; });
  }

  function marcar(i) {
    var links = lista.querySelectorAll("a");
    links.forEach(function (a, k) { a.setAttribute("aria-selected", k === i ? "true" : "false"); });
    atual = i;
    if (links[i]) links[i].scrollIntoView({ block: "nearest" });
  }

  function mostrar() {
    achados = procurar(campo.value);
    lista.innerHTML = "";
    if (!campo.value.trim()) { fechar(); return; }
    if (!achados.length) {
      var li = document.createElement("li");
      li.className = "vazio";
      li.textContent = "Nenhuma função com esse nome.";
      lista.appendChild(li);
    }
    achados.forEach(function (it, k) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.href = raiz + it.u;
      a.setAttribute("role", "option");
      a.id = "resultado-" + k;
      var nome = document.createElement("span");
      nome.className = "r-nome";
      nome.textContent = it.n;
      var tipo = document.createElement("span");
      tipo.className = "r-tipo";
      tipo.textContent = it.t;
      nome.appendChild(tipo);
      var desc = document.createElement("span");
      desc.className = "r-desc";
      desc.textContent = it.d || "";
      a.appendChild(nome);
      a.appendChild(desc);
      li.appendChild(a);
      lista.appendChild(li);
    });
    lista.hidden = false;
    campo.setAttribute("aria-expanded", "true");
    marcar(achados.length ? 0 : -1);
  }

  function fechar() {
    lista.hidden = true;
    campo.setAttribute("aria-expanded", "false");
    atual = -1;
  }

  if (campo) {
    campo.addEventListener("input", mostrar);
    campo.addEventListener("focus", function () { if (campo.value.trim()) mostrar(); });
    campo.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { e.preventDefault(); marcar(Math.min(atual + 1, achados.length - 1)); }
      else if (e.key === "ArrowUp") { e.preventDefault(); marcar(Math.max(atual - 1, 0)); }
      else if (e.key === "Enter") {
        var a = lista.querySelectorAll("a")[atual];
        if (a) { e.preventDefault(); fechar(); window.location.href = a.href; }
      } else if (e.key === "Escape") { fechar(); campo.blur(); }
    });
    document.addEventListener("click", function (e) {
      if (!e.target.closest(".busca")) fechar();
    });
    lista.addEventListener("click", function (e) {
      if (e.target.closest("a")) fechar();
    });
    document.addEventListener("keydown", function (e) {
      var tag = document.activeElement && document.activeElement.tagName;
      if (e.key === "/" && tag !== "INPUT" && tag !== "TEXTAREA") { e.preventDefault(); campo.focus(); }
    });
  }

  // índice da página: destaca a seção que está na tela
  var links = Array.prototype.slice.call(document.querySelectorAll(".nesta li a"));
  if (links.length && "IntersectionObserver" in window) {
    var porId = {};
    links.forEach(function (a) { porId[decodeURIComponent(a.getAttribute("href").slice(1))] = a; });
    var obs = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (!e.isIntersecting) return;
        links.forEach(function (a) { a.classList.remove("ativo"); });
        var a = porId[e.target.id];
        if (a) {
          a.classList.add("ativo");
          var caixa = a.closest(".nesta");
          if (caixa && caixa.scrollHeight > caixa.clientHeight) {
            var topo = a.offsetTop - caixa.clientHeight / 2;
            caixa.scrollTop = Math.max(0, topo);
          }
        }
      });
    }, { rootMargin: "-15% 0px -75% 0px" });
    Object.keys(porId).forEach(function (id) {
      var alvo = document.getElementById(id);
      if (alvo) obs.observe(alvo);
    });
  }

  // no celular, fecha o menu ao escolher um item
  var menu = document.querySelector(".menu-movel");
  if (menu) menu.addEventListener("click", function (e) { if (e.target.closest("a")) menu.open = false; });
})();
