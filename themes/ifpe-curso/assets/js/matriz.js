/*
 * Matriz curricular interativa.
 * Consome o JSON embutido em #matriz-dados (gerado pelo Hugo a partir de data/matriz.yaml).
 * Funciona para qualquer curso: o número de períodos, áreas, componentes, optativas e
 * pré-requisitos vem dos dados, não do código.
 */
(function () {
  "use strict";

  var root = document.querySelector("[data-matriz-app]");
  var dataEl = document.getElementById("matriz-dados");
  if (!root || !dataEl) return;

  var data;
  try {
    data = JSON.parse(dataEl.textContent);
  } catch (error) {
    console.error("Não foi possível ler os dados da matriz.", error);
    return;
  }

  var meta = data.meta || {};
  var areas = data.areas || [];
  var courses = data.courses || [];
  var electives = data.electives || [];
  if (!courses.length) return;

  var areaById = new Map(areas.map(function (area) { return [area.id, area]; }));
  var electiveByCode = new Map(electives.map(function (item) { return [item.code, item]; }));
  var slotCourses = courses.filter(function (course) { return course.slot; });
  var semesters = [];
  for (var s = 1; s <= (meta.semestres || 0); s++) semesters.push(s);

  var state = {
    mode: "swimlane",
    selected: null,
    areaFilter: new Set(),
    query: "",
    assigned: new Map(),
    allEdges: false
  };

  var currentByCode = new Map();
  var currentDependents = new Map();

  var els = {
    app: root,
    grid: document.getElementById("matriz-grade"),
    canvas: document.getElementById("matriz-canvas"),
    svg: document.getElementById("matriz-svg"),
    filters: document.getElementById("matriz-filtros"),
    count: document.getElementById("matriz-contagem"),
    inspector: document.getElementById("matriz-inspetor"),
    areas: document.getElementById("matriz-areas"),
    electives: document.getElementById("matriz-optativas"),
    slots: document.getElementById("matriz-slots"),
    search: document.getElementById("matriz-busca"),
    clear: root.querySelector("[data-clear]"),
    clearLinks: document.querySelector("[data-clear-links]"),
    modes: root.querySelectorAll("[data-mode]"),
    allEdges: document.getElementById("matriz-todas-conexoes"),
    live: document.getElementById("matriz-status"),
    shell: root.querySelector(".matrix-shell")
  };

  var nf = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });
  function fmt(value) {
    return nf.format(Number(value) || 0);
  }

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (char) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char];
    });
  }

  function normalize(value) {
    return String(value || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .trim();
  }

  function announce(message) {
    if (!els.live) return;
    els.live.textContent = "";
    window.setTimeout(function () { els.live.textContent = message; }, 40);
  }

  function displayArea(course) {
    return areaById.get(course.area) || {
      id: course.area,
      nome: course.area,
      curto: course.area,
      cor: "#525252",
      fundo: "#f4f4f4"
    };
  }

  /* ---------------------------------------------------------------------------
   * Componentes efetivos: aplica as optativas escolhidas aos slots da matriz.
   * ------------------------------------------------------------------------- */
  function effectiveCourses() {
    return courses.map(function (course) {
      if (!course.slot) return course;
      var assigned = electiveByCode.get(state.assigned.get(course.code));
      if (!assigned) return Object.assign({}, course, { slotName: course.name, effective: null });
      return Object.assign({}, course, {
        slotName: course.name,
        effective: assigned,
        name: assigned.name,
        area: assigned.area,
        prereqs: assigned.prereqs || [],
        credits: assigned.credits,
        ha: assigned.ha,
        hr: assigned.hr,
        ementa: assigned.ementa,
        equivalencia: assigned.equivalencia
      });
    });
  }

  function matches(course) {
    if (state.areaFilter.size) {
      var byArea = state.areaFilter.has(course.area);
      var bySlot = state.areaFilter.has("__slots") && course.slot;
      if (!byArea && !bySlot) return false;
    }
    var query = normalize(state.query);
    if (!query) return true;
    var area = displayArea(course);
    var haystack = [
      course.code, course.name, course.slotName || "",
      area.nome, area.curto,
      course.effective ? course.effective.code : ""
    ].map(normalize).join(" ");
    return haystack.indexOf(query) !== -1;
  }

  function semesterStats(semester) {
    var ha = 0, hr = 0, credits = 0, count = 0;
    courses.forEach(function (course) {
      if (course.semester !== semester) return;
      ha += Number(course.ha) || 0;
      hr += Number(course.hr) || 0;
      credits += Number(course.credits) || 0;
      count += 1;
    });
    return { ha: ha, hr: hr, credits: credits, count: count };
  }

  /* ---------------------------------------------------------------------------
   * Cadeia de pré-requisitos: diretos e indiretos, nos dois sentidos.
   * ------------------------------------------------------------------------- */
  function buildDependents(byCode) {
    var map = new Map();
    byCode.forEach(function (course) { map.set(course.code, []); });
    byCode.forEach(function (course) {
      (course.prereqs || []).forEach(function (prereq) {
        if (map.has(prereq)) map.get(prereq).push(course.code);
      });
    });
    return map;
  }

  function computeChain(code, byCode, dependents) {
    var target = byCode.get(code);
    if (!target) return null;

    var directPrereqs = new Set(target.prereqs || []);
    var indirectPrereqs = new Map();
    var seenBack = new Set([code].concat(Array.from(directPrereqs)));
    var queue = Array.from(directPrereqs).map(function (prereq) {
      return { code: prereq, depth: 1 };
    });
    while (queue.length) {
      var item = queue.shift();
      var node = byCode.get(item.code);
      if (!node) continue;
      (node.prereqs || []).forEach(function (prereq) {
        if (seenBack.has(prereq)) return;
        seenBack.add(prereq);
        indirectPrereqs.set(prereq, item.depth + 1);
        queue.push({ code: prereq, depth: item.depth + 1 });
      });
    }

    var directDependents = new Set(dependents.get(code) || []);
    var indirectDependents = new Map();
    var seenForward = new Set([code].concat(Array.from(directDependents)));
    var forward = Array.from(directDependents).map(function (dependent) {
      return { code: dependent, depth: 1 };
    });
    while (forward.length) {
      var current = forward.shift();
      (dependents.get(current.code) || []).forEach(function (dependent) {
        if (seenForward.has(dependent)) return;
        seenForward.add(dependent);
        indirectDependents.set(dependent, current.depth + 1);
        forward.push({ code: dependent, depth: current.depth + 1 });
      });
    }

    return {
      directPrereqs: directPrereqs,
      indirectPrereqs: indirectPrereqs,
      directDependents: directDependents,
      indirectDependents: indirectDependents
    };
  }

  function chainEdges(chain, byCode) {
    var backward = new Set([state.selected].concat(
      Array.from(chain.directPrereqs),
      Array.from(chain.indirectPrereqs.keys())
    ));
    var forward = new Set([state.selected].concat(
      Array.from(chain.directDependents),
      Array.from(chain.indirectDependents.keys())
    ));
    var edges = [];

    backward.forEach(function (code) {
      var node = byCode.get(code);
      if (!node) return;
      (node.prereqs || []).forEach(function (prereq) {
        if (!backward.has(prereq)) return;
        edges.push({
          from: prereq,
          to: code,
          kind: "prereq",
          direct: code === state.selected
        });
      });
    });

    forward.forEach(function (code) {
      (currentDependents.get(code) || []).forEach(function (dependent) {
        if (!forward.has(dependent)) return;
        edges.push({
          from: code,
          to: dependent,
          kind: "unlock",
          direct: code === state.selected
        });
      });
    });

    return edges;
  }

  /* ---------------------------------------------------------------------------
   * Filtros e controles.
   * ------------------------------------------------------------------------- */
  function renderFilters() {
    if (!els.filters) return;
    var counts = new Map();
    var slotCount = 0;
    courses.forEach(function (course) {
      var area = displayArea(course);
      counts.set(area.id, (counts.get(area.id) || 0) + 1);
      if (course.slot) slotCount += 1;
    });

    var html = '<button type="button" class="chip' + (state.areaFilter.size ? "" : " is-active") +
      '" data-area="" aria-pressed="' + (state.areaFilter.size ? "false" : "true") + '">Todas as áreas <span class="chip__count">' + courses.length + "</span></button>";

    areas.forEach(function (area) {
      var active = state.areaFilter.has(area.id);
      var count = counts.get(area.id) || 0;
      if (!count) return;
      html += '<button type="button" class="chip' + (active ? " is-active" : "") +
        '" data-area="' + esc(area.id) + '" aria-pressed="' + String(active) +
        '" style="--area-color:' + esc(area.cor) + ';--area-soft:' + esc(area.fundo) + '">' +
        '<span class="chip__dot" aria-hidden="true"></span>' + esc(area.curto || area.nome) +
        ' <span class="chip__count">' + count + "</span></button>";
    });

    var hasOptativaArea = areas.some(function (area) { return area.id === "optativa"; });
    if (slotCount && !hasOptativaArea) {
      var slotActive = state.areaFilter.has("__slots");
      html += '<button type="button" class="chip' + (slotActive ? " is-active" : "") +
        '" data-area="__slots" aria-pressed="' + String(slotActive) + '">Optativas <span class="chip__count">' +
        slotCount + "</span></button>";
    }

    els.filters.innerHTML = html;
  }

  function updateCount(visible) {
    if (!els.count) return;
    var text = visible + " de " + courses.length + " componentes";
    if (state.areaFilter.size) text += " · filtro por área ativo";
    if (state.query) text += ' · busca: "' + state.query + '"';
    els.count.textContent = text;
  }

  /* ---------------------------------------------------------------------------
   * Grade da matriz.
   * ------------------------------------------------------------------------- */
  function cardHTML(course) {
    var area = displayArea(course);
    var isSlot = !!course.slot;
    var assigned = isSlot && state.assigned.has(course.code);
    var code = course.code;
    var name = course.name;
    var prereqCount = (course.prereqs || []).length;
    var footLabel = isSlot
      ? (assigned ? course.slotName : "Livre escolha")
      : (area.curto || area.nome);
    var rel = isSlot
      ? (assigned ? electiveByCode.get(state.assigned.get(course.code)).code : "escolher")
      : (prereqCount ? prereqCount + (prereqCount === 1 ? " pré-req." : " pré-reqs.") : "sem pré-req.");

    return '<button type="button" class="course-card' + (isSlot ? " course-card--slot" : "") +
      (assigned ? " is-assigned" : "") +
      '" data-code="' + esc(course.code) + '" data-area="' + esc(course.area) +
      '" aria-pressed="false" style="--area-color:' + esc(area.cor) + ";--area-soft:" + esc(area.fundo) + '">' +
      '<span class="course-card__top"><span class="course-card__code">' + esc(code) +
      '</span><span class="course-card__load">' + fmt(course.hr) + " h/r</span></span>" +
      '<span class="course-card__name">' + esc(name) + "</span>" +
      '<span class="course-card__foot"><span class="course-card__area">' + esc(footLabel) +
      '</span><span class="course-card__rel">' + esc(rel) + "</span></span>" +
      "</button>";
  }

  function semesterHead(semester) {
    var stats = semesterStats(semester);
    return '<div class="sem-head" data-semester="' + semester + '">' +
      '<span class="sem-head__num">' + semester + "º</span>" +
      '<span class="sem-head__label">' + esc(meta.semestre_rotulo || "Período") + "</span>" +
      '<span class="sem-head__meta">' + fmt(stats.hr) + " h/r</span></div>";
  }

  function renderGrid(visible) {
    if (!els.grid) return;
    if (!visible.length) {
      els.grid.innerHTML = '<div class="matrix-empty"><strong>Nenhum componente encontrado.</strong>' +
        "<span>Ajuste a busca ou remova os filtros de área para ver a matriz completa.</span></div>";
      return;
    }

    var byArea = new Map(areas.map(function (area) { return [area.id, []]; }));
    visible.forEach(function (course) {
      if (!byArea.has(course.area)) byArea.set(course.area, []);
      byArea.get(course.area).push(course);
    });

    if (state.mode === "columns") {
      var htmlCols = '<div class="matrix-grid matrix-grid--columns" style="--semestres:' + semesters.length + '">';
      semesters.forEach(function (semester) {
        var list = visible.filter(function (course) { return course.semester === semester; });
        htmlCols += '<div class="sem-col"><div class="sem-col__head">' + semesterHead(semester) + "</div>" +
          '<div class="matrix-cell' + (list.length ? "" : " is-empty") + '">' +
          list.map(cardHTML).join("") + "</div></div>";
      });
      htmlCols += "</div>";
      els.grid.innerHTML = htmlCols;
      return;
    }

    var html = '<div class="matrix-grid matrix-grid--swimlane" style="--semestres:' + semesters.length + '">';
    html += '<div class="matrix-corner"><span class="matrix-corner__label">Área de conhecimento</span></div>';
    semesters.forEach(function (semester) { html += semesterHead(semester); });

    areas.forEach(function (area) {
      var all = byArea.get(area.id) || [];
      if (!all.length) return;
      var totalArea = courses.filter(function (course) { return displayArea(course).id === area.id; }).length;
      var visibleCount = all.length;

      html += '<div class="area-head" style="--area-color:' + esc(area.cor) + ';--area-soft:' + esc(area.fundo) +
        '"><span class="area-head__dot" aria-hidden="true"></span><span class="area-head__name">' +
        esc(area.nome) + '</span><span class="area-head__count" title="' + visibleCount + " de " + totalArea +
        ' componentes visíveis">' + visibleCount + "</span></div>";

      semesters.forEach(function (semester) {
        var list = all.filter(function (course) { return course.semester === semester; });
        html += '<div class="matrix-cell' + (list.length ? "" : " is-empty") + '" data-semester="' + semester +
          '" data-area="' + esc(area.id) + '">' + list.map(cardHTML).join("") + "</div>";
      });
    });
    html += "</div>";
    els.grid.innerHTML = html;
  }

  /* ---------------------------------------------------------------------------
   * Destaque da seleção e desenho das conexões.
   * ------------------------------------------------------------------------- */
  function applySelection() {
    var chain = state.selected ? computeChain(state.selected, currentByCode, currentDependents) : null;
    var related = new Set();
    if (chain) {
      related.add(state.selected);
      chain.directPrereqs.forEach(function (code) { related.add(code); });
      chain.indirectPrereqs.forEach(function (_, code) { related.add(code); });
      chain.directDependents.forEach(function (code) { related.add(code); });
      chain.indirectDependents.forEach(function (_, code) { related.add(code); });
    }

    els.grid.querySelectorAll(".course-card").forEach(function (card) {
      var code = card.dataset.code;
      var isSelected = code === state.selected;
      var isPrereq = !!(chain && chain.directPrereqs.has(code));
      var isPrereqIndirect = !!(chain && chain.indirectPrereqs.has(code));
      var isUnlock = !!(chain && chain.directDependents.has(code));
      var isUnlockIndirect = !!(chain && chain.indirectDependents.has(code));
      card.classList.toggle("is-selected", isSelected);
      card.classList.toggle("is-prereq", isPrereq);
      card.classList.toggle("is-prereq-indirect", isPrereqIndirect);
      card.classList.toggle("is-unlock", isUnlock);
      card.classList.toggle("is-unlock-indirect", isUnlockIndirect);
      card.classList.toggle("is-muted", !!chain && !related.has(code));
      card.setAttribute("aria-pressed", String(isSelected));
    });
  }

  function svgEl(name, attrs) {
    var node = document.createElementNS("http://www.w3.org/2000/svg", name);
    Object.keys(attrs).forEach(function (key) { node.setAttribute(key, attrs[key]); });
    return node;
  }

  function cardBoxes() {
    var canvasRect = els.canvas.getBoundingClientRect();
    var boxes = new Map();
    els.grid.querySelectorAll(".course-card").forEach(function (card) {
      if (card.offsetParent === null) return;
      var rect = card.getBoundingClientRect();
      boxes.set(card.dataset.code, {
        x: rect.left - canvasRect.left,
        y: rect.top - canvasRect.top,
        w: rect.width,
        h: rect.height
      });
    });
    return boxes;
  }

  function drawEdges() {
    var svg = els.svg;
    if (!svg || !els.canvas) return;
    var layer = svg.querySelector("g");
    if (!layer) return;
    layer.innerHTML = "";

    var chain = state.selected ? computeChain(state.selected, currentByCode, currentDependents) : null;
    var edges = chain ? chainEdges(chain, currentByCode) : [];
    if (!chain && !state.allEdges) {
      svg.setAttribute("width", "0");
      svg.setAttribute("height", "0");
      return;
    }

    var boxes = cardBoxes();
    var width = els.canvas.scrollWidth;
    var height = els.canvas.scrollHeight;
    svg.setAttribute("width", String(width));
    svg.setAttribute("height", String(height));

    if (state.allEdges) {
      currentByCode.forEach(function (course) {
        (course.prereqs || []).forEach(function (prereq) {
          var from = boxes.get(prereq);
          var to = boxes.get(course.code);
          if (!from || !to) return;
          layer.appendChild(makePath(from, to, "edge edge--ghost", null));
        });
      });
    }

    if (!chain) return;
    edges.forEach(function (edge) {
      var from = boxes.get(edge.from);
      var to = boxes.get(edge.to);
      if (!from || !to) return;
      var classes = "edge edge--" + edge.kind + (edge.direct ? "" : " edge--indirect");
      var marker = edge.kind === "unlock"
        ? (edge.direct ? "arrow-unlock" : "arrow-unlock-indirect")
        : (edge.direct ? "arrow-prereq" : "arrow-indirect");
      layer.appendChild(makePath(from, to, classes, marker));
    });
  }

  function makePath(from, to, className, marker) {
    var x1 = from.x + from.w;
    var y1 = from.y + from.h / 2;
    var x2 = to.x;
    var y2 = to.y + to.h / 2;
    var d;
    var gap = x2 - x1;
    if (gap < 90) {
      /* Colunas vizinhas: desenha uma curva em cotovelo no corredor entre as colunas,
         evitando voltas que atravessam os cartões. */
      var bend = x1 + Math.max(10, gap / 2);
      d = "M" + x1 + "," + y1 + " H" + bend + " V" + y2 + " H" + x2;
    } else {
      var dx = Math.max(28, Math.min(110, gap / 2));
      d = "M" + x1 + "," + y1 + " C" + (x1 + dx) + "," + y1 + " " + (x2 - dx) + "," + y2 + " " + x2 + "," + y2;
    }
    var path = svgEl("path", { d: d, class: className });
    if (marker) path.setAttribute("marker-end", "url(#" + marker + ")");
    return path;
  }

  var edgeFrame = null;
  function scheduleEdges() {
    if (edgeFrame) window.cancelAnimationFrame(edgeFrame);
    edgeFrame = window.requestAnimationFrame(function () {
      edgeFrame = null;
      drawEdges();
    });
  }

  /* ---------------------------------------------------------------------------
   * Inspetor do componente selecionado.
   * ------------------------------------------------------------------------- */
  function chipList(codes, kind) {
    if (!codes.length) return '<span class="muted">Nenhum.</span>';
    return codes.map(function (code) {
      var node = currentByCode.get(code);
      return '<button type="button" class="chip chip--' + kind + '" data-jump="' + esc(code) + '">' +
        esc(node ? node.name : code) + "</button>";
    }).join("");
  }

  function suggestions() {
    return courses
      .filter(function (course) { return !course.slot; })
      .map(function (course) {
        return {
          course: course,
          count: (currentDependents.get(course.code) || []).length
        };
      })
      .sort(function (a, b) { return b.count - a.count || a.course.semester - b.course.semester; })
      .slice(0, 3);
  }

  function emptyInspector() {
    var chips = suggestions().map(function (item) {
      return '<button type="button" class="chip" data-jump="' + esc(item.course.code) + '">' +
        esc(item.course.name) + "</button>";
    }).join("");
    return '<div class="inspector-empty">' +
      '<span class="inspector-empty__icon">' + (window.IFPE_ICON_GRID || "") + "</span>" +
      "<div><h2>Clique em um componente curricular</h2>" +
      "<p>Veja a ementa, a carga horária, os pré-requisitos diretos e indiretos e os componentes que ele desbloqueia. " +
      "Você também pode simular optativas e usar a busca e os filtros por área.</p>" +
      '<p class="small">Sugestões com mais conexões: </p><div class="chip-row">' + chips + "</div></div></div>";
  }

  function inspectorHTML() {
    if (!state.selected) return emptyInspector();
    var course = currentByCode.get(state.selected);
    if (!course) return emptyInspector();
    var area = displayArea(course);
    var chain = computeChain(course.code, currentByCode, currentDependents);
    var isSlot = !!course.slot;
    var assigned = isSlot ? electiveByCode.get(state.assigned.get(course.code)) : null;

    var metaPills = '<span class="pill">' + course.semester + "º " + esc(meta.semestre_rotulo || "período") + "</span>" +
      '<span class="pill pill--area" style="--area-color:' + esc(area.cor) + '">' + esc(area.nome) + "</span>" +
      '<span class="pill">' + fmt(course.credits) + " créditos</span>" +
      '<span class="pill">' + fmt(course.ha) + " h/a · " + fmt(course.hr) + " h/r</span>";

    var ementa = course.ementa
      ? "<p>" + esc(course.ementa) + "</p>"
      : '<p class="muted">Ementa detalhada disponível no Projeto Pedagógico do Curso.</p>';

    if (isSlot) {
      var slotsUsed = new Set(Array.from(state.assigned.entries())
        .filter(function (entry) { return entry[0] !== course.code; })
        .map(function (entry) { return entry[1]; }));
      var options = '<option value="">— Selecionar optativa —</option>';
      var grouped = areas.map(function (groupArea) {
        var list = electives.filter(function (item) { return item.area === groupArea.id; });
        if (!list.length) return "";
        var opts = list.map(function (item) {
          var used = slotsUsed.has(item.code);
          var selected = assigned && assigned.code === item.code;
          return '<option value="' + esc(item.code) + '"' + (selected ? " selected" : "") +
            (used ? " disabled" : "") + ">" + esc(item.name) + (used ? " (já vinculada)" : "") + "</option>";
        }).join("");
        return '<optgroup label="' + esc(groupArea.nome) + '">' + opts + "</optgroup>";
      }).join("");

      var actions = assigned
        ? '<button type="button" class="btn btn--secondary btn--sm" data-unlink="' + esc(course.code) + '">Remover vínculo</button>'
        : "";

      return '<div class="inspector">' +
        '<div class="inspector__main">' +
        '<span class="eyebrow">Componente optativo · ' + esc(course.slotName) + "</span>" +
        "<h2>" + esc(assigned ? assigned.name : course.slotName) + ' <span class="inspector__code">' + esc(course.code) + "</span></h2>" +
        '<div class="pill-row">' + metaPills + "</div>" +
        (assigned ? ementa : "<p>Escolha uma disciplina optativa para ocupar este slot. Os pré-requisitos e a carga horária passam a ser considerados na cadeia da matriz.</p>") +
        '<label class="field-label" for="optativa-select">Disciplina optativa</label>' +
        '<select class="select" id="optativa-select" data-slot-select="' + esc(course.code) + '">' + options + grouped + "</select>" +
        (assigned ? '<div class="inspector__actions">' + actions + "</div>" : "") +
        "</div>" +
        '<div class="inspector__side">' +
        '<section class="chain-box"><h3>Pré-requisitos</h3><div class="chip-row">' +
        chipList(Array.from((chain && chain.directPrereqs) || []), "prereq") + "</div>" +
        (chain && chain.indirectPrereqs.size ? '<p class="small">' + chain.indirectPrereqs.size + " pré-requisito(s) encadeado(s).</p>" : "") +
        "</section>" +
        '<section class="chain-box"><h3>Desbloqueia</h3><div class="chip-row">' +
        chipList(Array.from((chain && chain.directDependents) || []), "unlock") + "</div>" +
        (chain && chain.indirectDependents.size ? '<p class="small">' + chain.indirectDependents.size + " dependência(s) indireta(s).</p>" : "") +
        "</section>" +
        "</div></div>";
    }

    var prereqNames = Array.from(chain ? chain.directPrereqs : []).map(function (code) {
      var node = currentByCode.get(code);
      return node ? node.name : code;
    });

    return '<div class="inspector">' +
      '<div class="inspector__main">' +
      '<span class="eyebrow">Componente curricular</span>' +
      "<h2>" + esc(course.name) + ' <span class="inspector__code">' + esc(course.code) + "</span></h2>" +
      '<div class="pill-row">' + metaPills + "</div>" +
      ementa +
      (course.equivalencia ? '<p class="small">Equivalência na matriz anterior: ' + esc(course.equivalencia) + "</p>" : "") +
      '<p class="small">Pré-requisitos diretos: ' + (prereqNames.length ? esc(prereqNames.join(" · ")) : "não há") + ".</p>" +
      "</div>" +
      '<div class="inspector__side">' +
      '<section class="chain-box"><h3>Pré-requisitos diretos</h3><div class="chip-row">' +
      chipList(Array.from(chain ? chain.directPrereqs : []), "prereq") + "</div>" +
      (chain && chain.indirectPrereqs.size ? '<p class="small">' + chain.indirectPrereqs.size + " encadeado(s) até a origem.</p>" : "") +
      "</section>" +
      '<section class="chain-box"><h3>Desbloqueia diretamente</h3><div class="chip-row">' +
      chipList(Array.from(chain ? chain.directDependents : []), "unlock") + "</div>" +
      (chain && chain.indirectDependents.size ? '<p class="small">' + chain.indirectDependents.size + " dependência(s) indireta(s).</p>" : "") +
      "</section>" +
      "</div></div>";
  }

  function renderInspector() {
    if (!els.inspector) return;
    els.inspector.innerHTML = inspectorHTML();
  }

  /* ---------------------------------------------------------------------------
   * Distribuição da carga horária por área (gráfico de barras clicável).
   * ------------------------------------------------------------------------- */
  function renderAnalytics() {
    if (!els.areas) return;
    var hasOptativaArea = areas.some(function (area) { return area.id === "optativa"; });
    var totals = new Map();
    var total = 0;

    courses.forEach(function (course) {
      var areaId = course.area;
      if (course.slot && !hasOptativaArea) areaId = "__slots";
      var value = Number(course.hr) || 0;
      totals.set(areaId, (totals.get(areaId) || 0) + value);
      total += value;
    });

    var rows = [];
    areas.forEach(function (area) {
      var value = totals.get(area.id) || 0;
      if (value) rows.push({ id: area.id, nome: area.nome, curto: area.curto, cor: area.cor, fundo: area.fundo, value: value });
    });
    if (!hasOptativaArea && totals.get("__slots")) {
      rows.push({ id: "__slots", nome: "Optativas (livre escolha)", curto: "Optativas", cor: "#525252", fundo: "#f4f4f4", value: totals.get("__slots") });
    }

    var html = rows.map(function (row) {
      var pct = total ? (row.value / total) * 100 : 0;
      var active = state.areaFilter.has(row.id);
      return '<button type="button" class="bar-row' + (active ? " is-active" : "") +
        '" data-area-filter="' + esc(row.id) + '" aria-pressed="' + String(active) +
        '" style="--area-color:' + esc(row.cor) + ';--area-soft:' + esc(row.fundo) + ';--bar:' + pct.toFixed(2) + '%">' +
        '<span class="bar-row__label"><span class="bar-row__dot" aria-hidden="true"></span>' +
        esc(row.curto || row.nome) + "</span>" +
        '<span class="bar-row__track" aria-hidden="true"><span class="bar-row__fill"></span></span>' +
        '<span class="bar-row__value">' + fmt(row.value) + " h/r<small>" + fmt(pct.toFixed(1)) + "%</small></span></button>";
    }).join("");

    els.areas.innerHTML = html +
      '<p class="data-note">Percentuais calculados sobre os ' + fmt(total) +
      " h/r dos componentes curriculares, sem incluir extensão e atividades complementares. Clique em uma barra para filtrar a matriz.</p>";
  }

  /* ---------------------------------------------------------------------------
   * Catálogo de optativas e slots.
   * ------------------------------------------------------------------------- */
  function updateSlotStatus() {
    if (!els.slots) return;
    if (!slotCourses.length) {
      els.slots.textContent = "Este curso não possui componentes optativos.";
      return;
    }
    els.slots.textContent = slotCourses.map(function (slot) {
      var code = state.assigned.get(slot.code);
      var item = code ? electiveByCode.get(code) : null;
      var current = currentByCode.get(slot.code);
      var label = current && current.slotName ? current.slotName : slot.name;
      return label + ": " + (item ? item.name : "livre");
    }).join(" · ");
    if (els.clearLinks) els.clearLinks.hidden = state.assigned.size === 0;
  }

  function renderElectives() {
    if (!els.electives) return;
    var assignedCodes = new Set(state.assigned.values());
    var html = electives.map(function (item) {
      var area = areaById.get(item.area) || { nome: item.area, curto: item.area, cor: "#525252", fundo: "#f4f4f4" };
      var slots = [];
      state.assigned.forEach(function (code, slot) {
        if (code === item.code) {
          var slotCourse = courses.find(function (course) { return course.code === slot; });
          slots.push(slotCourse ? slotCourse.name : slot);
        }
      });
      var prereqs = (item.prereqs || []).length ? "Pré: " + item.prereqs.join(", ") : "Sem pré-requisito";
      return '<button type="button" class="elective-card' + (assignedCodes.has(item.code) ? " is-assigned" : "") +
        '" data-elective="' + esc(item.code) + '" style="--area-color:' + esc(area.cor) + ";--area-soft:" + esc(area.fundo) + '">' +
        '<span class="elective-card__top"><span class="elective-card__code">' + esc(item.code) +
        '</span><span class="elective-card__area">' + esc(area.curto || area.nome) + "</span></span>" +
        '<span class="elective-card__name">' + esc(item.name) + "</span>" +
        '<span class="elective-card__meta">' + fmt(item.hr) + " h/r · " + esc(prereqs) + "</span>" +
        (slots.length ? '<span class="elective-card__assigned">Vinculada a ' + esc(slots.join(", ")) + "</span>" : "") +
        "</button>";
    }).join("");
    els.electives.innerHTML = html;
  }

  /* ---------------------------------------------------------------------------
   * Ações.
   * ------------------------------------------------------------------------- */
  function selectCourse(code, options) {
    var opts = options || {};
    if (opts.toggle !== false && state.selected === code) {
      state.selected = null;
    } else {
      state.selected = code;
    }
    renderAll();
    if (state.selected) {
      var course = currentByCode.get(state.selected);
      var chain = computeChain(state.selected, currentByCode, currentDependents);
      if (course && chain) {
        announce(course.name + " selecionado. " + chain.directPrereqs.size +
          " pré-requisito(s) direto(s) e " + chain.directDependents.size + " componente(s) desbloqueado(s).");
      }
      if (opts.focus !== false) {
        var card = els.grid.querySelector('.course-card[data-code="' + state.selected + '"]');
        if (card) card.focus({ preventScroll: true });
      }
    }
    syncURL();
  }

  function toggleArea(areaId) {
    if (!areaId) state.areaFilter.clear();
    else if (state.areaFilter.has(areaId)) state.areaFilter.delete(areaId);
    else state.areaFilter.add(areaId);
    renderAll();
  }

  function targetSlot() {
    if (state.selected && currentByCode.get(state.selected) && currentByCode.get(state.selected).slot) {
      return state.selected;
    }
    var free = slotCourses.find(function (slot) { return !state.assigned.has(slot.code); });
    return free ? free.code : (slotCourses[0] ? slotCourses[0].code : null);
  }

  function assignElective(code, slotCode) {
    var item = electiveByCode.get(code);
    if (!item) return;
    var slot = slotCode || targetSlot();
    if (!slot) {
      announce("Este curso não possui slots de optativa.");
      return;
    }
    Array.from(state.assigned.entries()).forEach(function (entry) {
      if (entry[1] === code && entry[0] !== slot) state.assigned.delete(entry[0]);
    });
    state.assigned.set(slot, code);
    state.selected = slot;
    renderAll();
    var slotCourse = currentByCode.get(slot);
    announce(item.name + " vinculada a " + (slotCourse ? slotCourse.slotName : slot) + ".");
  }

  function clearLinks() {
    state.assigned.clear();
    renderAll();
    announce("Vínculos de optativas removidos.");
  }

  function clearAll() {
    state.selected = null;
    state.areaFilter.clear();
    state.query = "";
    if (els.search) els.search.value = "";
    renderAll();
    announce("Filtros e seleção limpos.");
  }

  function syncURL() {
    try {
      var url = new URL(window.location.href);
      if (state.selected) url.searchParams.set("d", state.selected);
      else url.searchParams.delete("d");
      window.history.replaceState(null, "", url);
    } catch (error) { /* ambientes sem History API */ }
  }

  function copyLink() {
    var text = window.location.href;
    var done = function () { announce("Link copiado para a área de transferência."); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function () { announce("Não foi possível copiar o link."); });
      return;
    }
    var input = document.createElement("textarea");
    input.value = text;
    input.setAttribute("readonly", "");
    input.style.position = "fixed";
    input.style.opacity = "0";
    document.body.appendChild(input);
    input.select();
    try {
      document.execCommand("copy");
      done();
    } catch (error) {
      announce("Não foi possível copiar o link.");
    }
    document.body.removeChild(input);
  }

  function renderAll(options) {
    var opts = options || {};
    var scrollLeft = els.shell ? els.shell.scrollLeft : 0;

    currentByCode = new Map(effectiveCourses().map(function (course) { return [course.code, course]; }));
    currentDependents = buildDependents(currentByCode);

    var visible = Array.from(currentByCode.values()).filter(matches);
    renderFilters();
    renderGrid(visible);
    renderInspector();
    renderElectives();
    updateSlotStatus();
    updateCount(visible.length);
    applySelection();

    if (els.clear) {
      els.clear.disabled = !state.selected && !state.query && !state.areaFilter.size;
    }
    if (els.shell && opts.keepScroll) els.shell.scrollLeft = scrollLeft;
    scheduleEdges();
  }

  /* ---------------------------------------------------------------------------
   * Eventos.
   * ------------------------------------------------------------------------- */
  if (els.grid) {
    els.grid.addEventListener("click", function (event) {
      var card = event.target.closest(".course-card");
      if (!card) return;
      selectCourse(card.dataset.code);
    });
  }

  if (els.filters) {
    els.filters.addEventListener("click", function (event) {
      var chip = event.target.closest("[data-area]");
      if (!chip) return;
      toggleArea(chip.dataset.area);
    });
  }

  if (els.areas) {
    els.areas.addEventListener("click", function (event) {
      var row = event.target.closest("[data-area-filter]");
      if (!row) return;
      toggleArea(row.dataset.areaFilter);
      if (els.app) els.app.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  if (els.electives) {
    els.electives.addEventListener("click", function (event) {
      var card = event.target.closest("[data-elective]");
      if (!card) return;
      assignElective(card.dataset.elective);
    });
  }

  if (els.inspector) {
    els.inspector.addEventListener("click", function (event) {
      var jump = event.target.closest("[data-jump]");
      if (jump) {
        selectCourse(jump.dataset.jump, { toggle: false });
        return;
      }
      var unlink = event.target.closest("[data-unlink]");
      if (unlink) {
        state.assigned.delete(unlink.dataset.unlink);
        renderAll();
        announce("Vínculo removido.");
      }
    });

    els.inspector.addEventListener("change", function (event) {
      var select = event.target.closest("[data-slot-select]");
      if (!select) return;
      var slot = select.dataset.slotSelect;
      if (select.value) assignElective(select.value, slot);
      else {
        state.assigned.delete(slot);
        renderAll();
        announce("Slot de optativa liberado.");
      }
    });
  }

  if (els.search) {
    var searchTimer = null;
    els.search.addEventListener("input", function (event) {
      window.clearTimeout(searchTimer);
      var value = event.target.value;
      searchTimer = window.setTimeout(function () {
        state.query = value;
        renderAll({ keepScroll: true });
      }, 130);
    });
  }

  if (els.clear) els.clear.addEventListener("click", clearAll);
  if (els.clearLinks) els.clearLinks.addEventListener("click", clearLinks);

  els.modes.forEach(function (button) {
    button.addEventListener("click", function () {
      state.mode = button.dataset.mode;
      els.modes.forEach(function (other) {
        var active = other === button;
        other.classList.toggle("is-active", active);
        other.setAttribute("aria-pressed", String(active));
      });
      renderAll();
      announce("Visualização " + (state.mode === "swimlane" ? "por áreas e períodos" : "em grade compacta") + ".");
    });
  });

  if (els.allEdges) {
    els.allEdges.addEventListener("change", function () {
      state.allEdges = els.allEdges.checked;
      drawEdges();
    });
  }

  var copyButton = root.querySelector("[data-copy-link]");
  if (copyButton) copyButton.addEventListener("click", copyLink);

  window.addEventListener("resize", scheduleEdges);
  if (window.ResizeObserver && els.canvas) {
    new ResizeObserver(scheduleEdges).observe(els.canvas);
  }
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(scheduleEdges).catch(function () {});
  }

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && state.selected) {
      state.selected = null;
      renderAll();
      announce("Seleção limpa.");
      return;
    }
    if (event.key === "/" && els.search && document.activeElement !== els.search &&
        !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) {
      event.preventDefault();
      els.search.focus();
    }
  });

  window.addEventListener("popstate", function () {
    var code = new URL(window.location.href).searchParams.get("d");
    state.selected = code && currentByCode.has(code) ? code : null;
    renderAll();
  });

  /* ---------------------------------------------------------------------------
   * Inicialização.
   * ------------------------------------------------------------------------- */
  renderAnalytics();

  var initial = null;
  try {
    initial = new URL(window.location.href).searchParams.get("d");
  } catch (error) { /* ignora */ }
  if (initial && courses.some(function (course) { return course.code === initial; })) {
    state.selected = initial;
  }

  renderAll();

  if (state.selected) {
    var selectedCourse = currentByCode.get(state.selected);
    if (selectedCourse) {
      announce(selectedCourse.name + " selecionado a partir do link compartilhado.");
    }
  }
})();
