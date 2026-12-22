/* Сайт-презентация к защите СРС. Данные — window.DATA (scripts/make_web_deck.py), 3D — three.js r149 (локально). */
(() => {
  "use strict";
  const D = window.DATA, S = D.S;
  const $ = (sel, el = document) => el.querySelector(sel);
  const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
  const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const NS = "http://www.w3.org/2000/svg";

  // ---------- числа по-русски ----------
  const num = (x, nd = 1, sign = false) => {
    const s = Math.abs(x).toFixed(nd).replace(".", ",");
    return (x < 0 ? "−" : sign ? "+" : "") + s;
  };
  const best = S.best_model;
  const meanAnom = D.years.map((_, i) => D.cells.reduce((a, c) => a + c.anom[i], 0) / D.cells.length);

  const COUNT = {
    warming_cities: S.warming_cities, snow_change_pct: S.snow_change_pct, spring_days: -S.spring_change,
    best_mae: S.best_mae, fc2035: S.fc2035, fc2050: S.fc2050, src_r: S.src_r, station_r: S.station_r,
    iso_up: S.iso_now - S.iso_then, frost_change: S.frost_change,
  };
  const FILL = {
    hottest: `самый тёплый год — ${S.hottest_year}: ${num(S.hottest_anom, 1, true)} °C · реанализ ERA5`,
    hydro: `~${D.hydro.share}%`,
    hydro_src: `Our World in Data / Ember, ${D.hydro.year}`,
    elev_note: `Связь с высотой слабая (r = ${num(S.elev_r, 2)}); при учёте координат значима долгота.`,
    url_short: D.url.replace(/^https?:\/\//, ""),
    best_note: `${best} — лучшая из ${D.backtest.length} моделей. Лучшая сложная — ${S.best_ml}: ${num(S.best_ml_mae, 2)} °C.`,
    fc2035: `${num(S.fc2035, 1, true)} °C`,
    fc2035_note: `в 2035 г. к норме 1951–1980<br>95%: ${num(S.fc2035_lo, 1, true)}…${num(S.fc2035_hi, 1, true)} °C`,
    fc2050_note: `в 2050 г.<br>95%: ${num(S.fc2050_lo, 1, true)}…${num(S.fc2050_hi, 1, true)} °C — интервал растёт с горизонтом`,
    sens_note: `Без рекордного 2025 г. прогноз на 2035 — ${num(S.fc2035_no2025, 1, true)} °C. Это статистика, а не климатическая модель.`,
    station_note: `ERA5 и станция Бишкек (${S.station_years} полных лет)`,
    src_note: `Но скорость потепления разная: ${num(S.src_trend_era5, 2)} у ERA5 и ${num(S.src_trend_merra, 2)} у MERRA-2 °C за 10 лет — главное ограничение работы.`,
    iso_note: `поднялась среднегодовая изотерма 0 °C:<br>${S.iso_then} м (1981–1990) → ${S.iso_now} м (2016–2025)`,
    snow_share: `${num(S.snow_share_then)} → ${num(S.snow_share_now)}%`,
  };
  $$("[data-fill]").forEach(el => { el.innerHTML = FILL[el.dataset.fill] ?? ""; });
  $$("[data-count]").forEach(el => { el.textContent = fmtCount(el, COUNT[el.dataset.count]); });

  function fmtCount(el, v) { return num(v, +el.dataset.dec, el.hasAttribute("data-sign")); }
  function countUp(slide) {
    $$("[data-count]", slide).forEach(el => {
      const target = COUNT[el.dataset.count];
      if (REDUCED) { el.textContent = fmtCount(el, target); return; }
      const t0 = performance.now(), dur = 1400;
      const step = now => {
        const k = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - k, 3);
        el.textContent = fmtCount(el, target * e);
        if (k < 1 && slide.classList.contains("active")) requestAnimationFrame(step);
        else el.textContent = fmtCount(el, target);
      };
      requestAnimationFrame(step);
    });
  }

  // ---------- шкала цвета RdBu_r ----------
  const scaleCss = D.scale.map(c => `rgb(${c})`);
  const legendGrad = `linear-gradient(90deg, ${scaleCss.join(",")})`;
  $$(".legend-bar").forEach(el => { el.style.background = legendGrad; });
  function colorAt(v, lo, hi) {
    const t = Math.min(1, Math.max(0, (v - lo) / (hi - lo))) * (D.scale.length - 1);
    const i = Math.min(D.scale.length - 2, Math.floor(t)), f = t - i, a = D.scale[i], b = D.scale[i + 1];
    return [0, 1, 2].map(k => (a[k] + (b[k] - a[k]) * f) / 255);
  }

  // ---------- сцена 1920×1080 под любой экран ----------
  const stage = $("#stage");
  function fit() {
    const k = Math.min(innerWidth / 1920, innerHeight / 1080);
    stage.style.transform = `translate(-50%, -50%) scale(${k})`;
    stage.style.transformOrigin = "center center";
    Globe.resize();
  }

  // ---------- 1. полосы потепления ----------
  function titleHook(slide) {
    const cv = $(".stripes-canvas", slide), ctx = cv.getContext("2d"), ticker = $(".year-ticker", slide);
    cv.width = 1920; cv.height = 1080;
    const a = D.nat.anom, n = a.length;
    const sorted = [...a].sort((x, y) => x - y), lim = Math.max(Math.abs(sorted[Math.floor(n * .03)]), Math.abs(sorted[Math.floor(n * .97)]));
    const w = 1920 / n;
    slide.classList.remove("done");
    ctx.fillStyle = "#0b1020"; ctx.fillRect(0, 0, 1920, 1080);
    const draw = upto => {
      for (let i = 0; i < upto; i++) {
        const c = colorAt(a[i], -lim, lim).map(v => Math.round(v * 255));
        ctx.fillStyle = `rgb(${c})`; ctx.fillRect(Math.floor(i * w), 0, Math.ceil(w) + 1, 1080);
      }
    };
    if (REDUCED) { draw(n); slide.classList.add("done"); return; }
    const t0 = performance.now(), dur = 3600;
    const step = now => {
      const k = Math.min(1, (now - t0) / dur), upto = Math.round(k * n);
      draw(upto);
      ticker.textContent = D.nat.years[Math.max(0, upto - 1)];
      if (k < 1 && slide.classList.contains("active")) requestAnimationFrame(step);
      else { draw(n); setTimeout(() => slide.classList.add("done"), 300); }
    };
    requestAnimationFrame(step);
  }

  // ---------- 3D: рельеф страны ----------
  const Globe = (() => {
    if (!window.THREE) return { resize() {}, show() {}, hide() {} };
    const Z = 0.00024;  // метры → единицы сцены (1 единица ≈ 1° широты)
    // index.html?lite — для слабого ноутбука: без сглаживания и контуров, обычное разрешение
    const LITE = /[?&]lite/.test(location.search);
    const renderer = new THREE.WebGLRenderer({ antialias: !LITE, alpha: true, powerPreference: "high-performance" });
    renderer.setPixelRatio(LITE ? 1 : Math.min(devicePixelRatio, 2));
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(30, 16 / 9, .1, 200);
    scene.add(new THREE.HemisphereLight(0xe8eeff, 0x1a2244, .95));
    const sun = new THREE.DirectionalLight(0xffffff, .85); sun.position.set(-5, 9, 6); scene.add(sun);

    const meshes = D.cells.map(c => {
      const mat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: .8, metalness: 0 });
      const geos = c.rings.map(r => {
        const sh = new THREE.Shape(r.map(([x, y]) => new THREE.Vector2(x, y)));
        const g = new THREE.ExtrudeGeometry(sh, { depth: c.elev * Z, bevelEnabled: false });
        g.rotateX(-Math.PI / 2);
        return g;
      });
      const grp = new THREE.Group();
      geos.forEach(g => {
        grp.add(new THREE.Mesh(g, mat));
        if (LITE) return;
        const edges = new THREE.LineSegments(new THREE.EdgesGeometry(g, 30),
          new THREE.LineBasicMaterial({ color: 0x0b1020, transparent: true, opacity: .35 }));
        grp.add(edges);
      });
      scene.add(grp);
      return mat;
    });
    D.border.forEach(r => {
      const pts = r.map(([x, y]) => new THREE.Vector3(x, .003, -y));
      scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts),
        new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: .75 })));
    });

    let host = null, mode = "trend", running = false, theta = -.35, phi = 1.0, drag = null, lastT = 0, labels = [];
    const R = 13.5, target = new THREE.Vector3(.2, .2, .1);
    let time = { t0: 0, dur: 13000, done: false };

    function paint(year) {
      if (mode === "trend") { D.cells.forEach((c, i) => meshes[i].color.setRGB(...colorAt(c.trend, -.5, .5))); return; }
      const f = Math.max(0, Math.min(D.years.length - 1, year - D.years[0])), i0 = Math.floor(f), i1 = Math.min(i0 + 1, D.years.length - 1), k = f - i0;
      D.cells.forEach((c, i) => meshes[i].color.setRGB(...colorAt(c.anom[i0] * (1 - k) + c.anom[i1] * k, -2.5, 2.5)));
      return meanAnom[i0] * (1 - k) + meanAnom[i1] * k;
    }

    function placeCamera() {
      camera.position.set(target.x + R * Math.sin(phi) * Math.sin(theta), target.y + R * Math.cos(phi),
        target.z + R * Math.sin(phi) * Math.cos(theta));
      camera.lookAt(target);
    }

    function frame(now) {
      if (!running) return;
      const dt = lastT ? Math.min(50, now - lastT) : 16; lastT = now;
      if (!drag && !REDUCED) theta += dt * .00004;  // медленный облёт
      placeCamera();
      if (mode === "time") {
        const k = REDUCED ? 1 : Math.min(1, (now - time.t0) / time.dur);
        const e = k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
        const year = D.years[0] + e * (D.years.length - 1);
        const m = paint(year);
        $(".time-year", host.parentNode).textContent = Math.round(year);
        $(".t-anom", host.parentNode).textContent = `${num(m, 1, true)} °C`;
        $(".time-fill", host.parentNode).style.width = `${k * 100}%`;
      }
      renderer.render(scene, camera);
      labels.forEach(({ el, v }) => {  // подписи городов — HTML поверх 3D: чёткая кириллица
        const p = v.clone().project(camera);
        el.style.left = `${(p.x + 1) / 2 * host.offsetWidth}px`; el.style.top = `${(1 - p.y) / 2 * host.offsetHeight}px`;
        el.style.opacity = p.z < 1 ? 1 : 0;
      });
      requestAnimationFrame(frame);
    }

    function resize() {
      if (!host) return;
      const w = host.offsetWidth, h = host.offsetHeight;
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.setViewOffset(w, h, -w * .15, 0, w, h);  // страна правее: слева текст
      camera.updateProjectionMatrix();
    }

    function show(h, m) {
      host = h; mode = m; host.appendChild(renderer.domElement);
      labels.forEach(l => l.el.remove());
      labels = D.cities.map(c => {
        const el = document.createElement("div"); el.className = "city-label"; el.textContent = c.name; host.appendChild(el);
        const cell = D.cells.reduce((b, x) => (dist(x, c) < dist(b, c) ? x : b));
        return { el, v: new THREE.Vector3(c.xy[0], cell.elev * Z + .05, -c.xy[1]) };
      });
      resize(); paint(D.years[0]);
      if (mode === "time") time.t0 = performance.now() + 600;
      if (!running) { running = true; lastT = 0; requestAnimationFrame(frame); }
    }
    const dist = (cell, city) => {
      const [x, y] = cell.rings[0][0]; return (x - city.xy[0]) ** 2 + (y - city.xy[1]) ** 2;
    };
    function hide() { running = false; }
    window.__fps = () => new Promise(res => { let n = 0; const t0 = performance.now();
      const f = () => { n++; performance.now() - t0 < 3000 ? requestAnimationFrame(f) : res(n / 3); }; requestAnimationFrame(f); });
    function replay() { if (mode === "time") time.t0 = performance.now(); }

    renderer.domElement.addEventListener("pointerdown", e => { drag = { x: e.clientX, y: e.clientY, t: theta, p: phi }; renderer.domElement.setPointerCapture(e.pointerId); });
    renderer.domElement.addEventListener("pointermove", e => {
      if (!drag) return;
      theta = drag.t - (e.clientX - drag.x) * .006;
      phi = Math.max(.35, Math.min(1.35, drag.p - (e.clientY - drag.y) * .004));
    });
    renderer.domElement.addEventListener("pointerup", () => { drag = null; });
    return { resize, show, hide, replay };
  })();

  // ---------- графики (SVG) ----------
  const el = (tag, attrs = {}, parent) => {
    const n = document.createElementNS(NS, tag);
    Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v));
    if (parent) parent.appendChild(n);
    return n;
  };
  const txt = (s, attrs, parent) => { const t = el("text", attrs, parent); t.textContent = s; return t; };

  function backtestChart() {
    const svg = $(".bt-chart"), rows = D.backtest, max = Math.max(...rows.map(r => r.mae)) * 1.12, x0 = 300, W = 560, h = 56;
    rows.forEach((r, i) => {
      const y = 20 + i * (h + 10);
      txt(r.model, { x: x0 - 18, y: y + h / 2 + 8, "text-anchor": "end", class: r.best ? "label" : "" }, svg);
      const b = el("rect", { x: x0, y, width: r.mae / max * W, height: h, rx: 8, class: "bar",
        fill: r.best ? "#ff6b4a" : r.base ? "#3a4566" : "#5b6aa0" }, svg);
      b.style.transitionDelay = `${.2 + i * .08}s`;
      txt(num(r.mae, 2), { x: x0 + r.mae / max * W + 14, y: y + h / 2 + 9, class: "val fade" }, svg);
    });
    const ly = 20 + rows.length * (h + 10) + 20;
    [["#5b6aa0", "ARIMA и машинное обучение"], ["#3a4566", "базовые модели"]].forEach(([c, t], i) => {
      el("rect", { x: x0 + i * 400, y: ly, width: 22, height: 22, rx: 4, fill: c }, svg);
      txt(t, { x: x0 + i * 400 + 34, y: ly + 19 }, svg);
    });
  }

  function forecastChart() {
    const svg = $(".fc-chart"), X = y => 70 + (y - 1940) / 110 * 900, Y = v => 470 - (v + 1.5) / 6 * 450;
    for (let v = -1; v <= 4; v++) {
      el("line", { x1: 70, x2: 970, y1: Y(v), y2: Y(v), class: "grid" }, svg);
      txt(num(v, 0, v > 0), { x: 55, y: Y(v) + 7, "text-anchor": "end" }, svg);
    }
    [1940, 1960, 1980, 2000, 2020, 2040].forEach(y => txt(y, { x: X(y), y: 510, "text-anchor": "middle" }, svg));
    el("line", { x1: X(2025.5), x2: X(2025.5), y1: 20, y2: 480, stroke: "#8f98b3", "stroke-dasharray": "6 8" }, svg);
    txt("прогноз →", { x: X(2027), y: 40 }, svg);
    const F = D.forecast, band = F.years.map((y, i) => `${X(y)},${Y(F.hi[i])}`).concat(F.years.map((y, i) => `${X(y)},${Y(F.lo[i])}`).reverse());
    el("polygon", { points: band.join(" "), fill: "rgba(255,107,74,.18)", class: "fade" }, svg);
    const ny = D.nat.years, na = D.nat.anom;
    const roll = na.map((_, i) => { const s = na.slice(Math.max(0, i - 5), i + 5); return s.reduce((a, b) => a + b, 0) / s.length; });
    const path = (xs, ys, attrs) => el("path", { d: xs.map((x, i) => `${i ? "L" : "M"}${X(x)},${Y(ys[i])}`).join(""), fill: "none", ...attrs }, svg);
    const lines = [path(ny, na, { stroke: "#5b6aa0", "stroke-width": 2 }), path(ny, roll, { stroke: "#eef1f8", "stroke-width": 4.5 }),
      path([2025, ...F.years], [roll[roll.length - 1], ...F.mean], { stroke: "#ff6b4a", "stroke-width": 5 })];
    lines.forEach((p, i) => { p.classList.add("draw"); p.style.transitionDelay = `${i * .9}s`; });
    const i35 = F.years.indexOf(2035);
    el("circle", { cx: X(2035), cy: Y(F.mean[i35]), r: 10, fill: "#ff6b4a", class: "fade" }, svg);
    txt(`2035: ${num(F.mean[i35], 1, true)} °C`, { x: X(2035) - 14, y: Y(F.mean[i35]) - 26, "text-anchor": "end", class: "val fade" }, svg);
    [["#5b6aa0", "факт"], ["#eef1f8", "среднее за 10 лет"], ["#ff6b4a", "тренд с 1975 + 95% интервал"]].forEach(([c, t], i) => {
      el("rect", { x: 70 + i * 290, y: 540, width: 28, height: 6, fill: c }, svg); txt(t, { x: 108 + i * 290, y: 550 }, svg);
    });
  }

  function sourcesChart() {
    const svg = $(".src-chart"), rows = D.sources, Y = v => 440 - v / .6 * 400, bw = 42;
    for (let v = 0; v <= .6001; v += .2) {
      el("line", { x1: 60, x2: 890, y1: Y(v), y2: Y(v), class: "grid" }, svg);
      txt(num(v, 1), { x: 48, y: Y(v) + 7, "text-anchor": "end" }, svg);
    }
    rows.forEach((r, i) => {
      const cx = 120 + i * 112;
      [[r.era5, "#ff6b4a", -bw - 3], [r.merra, "#4aa3ff", 3]].forEach(([v, c, dx], j) => {
        const b = el("rect", { x: cx + dx, y: Y(v), width: bw, height: Y(0) - Y(v), rx: 5, fill: c, class: "vbar" }, svg);
        b.style.transitionDelay = `${.2 + i * .08 + j * .04}s`;
      });
      txt(r.city, { x: cx, y: 476, "text-anchor": "middle", class: "label" }, svg);
    });
    [["#ff6b4a", "ERA5 — точка города"], ["#4aa3ff", "MERRA-2 — ячейка сетки"]].forEach(([c, t], i) => {
      el("rect", { x: 60 + i * 330, y: 506, width: 22, height: 22, rx: 4, fill: c }, svg); txt(t, { x: 94 + i * 330, y: 525 }, svg);
    });
    txt("тренд, °C за 10 лет, 1981–2025", { x: 890, y: 14, "text-anchor": "end" }, svg);
  }

  function snowChart() {
    const svg = $(".snow-svg"), lo = 2800, hi = 3300, Y = h => 500 - (h - lo) / (hi - lo) * 470, X = y => 120 + (y - 1981) / 44 * 760;
    // силуэт хребта: высоты условные, это фон, а не данные
    const ridge = [[0, 560], [60, 470], [150, 330], [230, 380], [320, 170], [400, 260], [470, 120], [560, 230], [640, 90],
      [720, 210], [800, 160], [900, 300], [900, 560]];
    el("polygon", { points: ridge.map(p => p.join(",")).join(" "), fill: "#162045" }, svg);
    el("polygon", { points: ridge.map(([x, y]) => `${x},${y + 40}`).join(" "), fill: "#0f1735" }, svg);
    for (let h = 2900; h <= 3200; h += 100) {
      el("line", { x1: 120, x2: 880, y1: Y(h), y2: Y(h), class: "grid", "stroke-dasharray": "3 9" }, svg);
      txt(`${h} м`, { x: 104, y: Y(h) + 7, "text-anchor": "end" }, svg);
    }
    const then = el("line", { x1: 120, x2: 880, y1: Y(S.iso_then), y2: Y(S.iso_then), stroke: "#4aa3ff", "stroke-width": 3, "stroke-dasharray": "10 8" }, svg);
    void then;
    txt(`1981–1990: ${S.iso_then} м`, { x: 130, y: Y(S.iso_then) + 34, class: "label" }, svg);
    const iy = D.iso.years, ih = D.iso.h0;
    const p = el("path", { d: iy.map((y, i) => `${i ? "L" : "M"}${X(y)},${Y(ih[i])}`).join(""), fill: "none", stroke: "rgba(238,241,248,.55)", "stroke-width": 2.5, class: "draw" }, svg);
    void p;
    const now = el("line", { x1: 120, x2: 880, y1: Y(S.iso_now), y2: Y(S.iso_now), stroke: "#ff6b4a", "stroke-width": 4, class: "fade" }, svg);
    void now;
    txt(`2016–2025: ${S.iso_now} м`, { x: 130, y: Y(S.iso_now) - 16, class: "val fade" }, svg);
    txt("высота среднегодовой изотермы 0 °C по годам (сетка MERRA-2)", { x: 120, y: 548 }, svg);
  }

  function tiles() {
    const list = [
      ["Описательная статистика", "нормы, разброс, годовой ход температуры"],
      ["Проверка гипотез", "t-тест Уэлча: потепление значимо во всех 7 городах"],
      ["Корреляция", `высота и тренд: r = ${num(S.elev_r, 2)} — связь слабая`],
      ["Временные ряды", `тренд ${num(S.trend_1975, 2, true)} °C/10 лет; Манн–Кендалл с поправкой`],
      ["Регрессия", "значима долгота: восток теплеет медленнее"],
      ["Кластеризация", `KMeans, K = ${S.K}: климатические зоны страны`],
      ["Машинное обучение", "ARIMA, лес, бустинг — против простых моделей"],
    ];
    const host = $(".tiles");
    list.forEach(([t, d], i) => host.insertAdjacentHTML("beforeend", `<div class="tile"><div class="n">${i + 1}</div><h3>${t}</h3><p>${d}</p></div>`));
    host.insertAdjacentHTML("beforeend", `<div class="tile extra"><div class="n">+</div><h3>Надёжность</h3><p>ERA5 против MERRA-2, станция Бишкек, суша планеты, поправки на автокорреляцию</p></div>`);
  }

  function facts() {
    const list = [
      [`${num(S.warming_cities, 1, true)} °C`, "2016–2025 к норме 1951–1980 в 7 областных центрах", "warm"],
      [`${num(S.trend_1975, 2)} / ${num(S.trend_grid, 2)}`, "°C за 10 лет: города (ERA5, с 1975) / вся страна (MERRA-2, с 1981)", ""],
      [`+${S.iso_now - S.iso_then} м`, "поднялась среднегодовая изотерма 0 °C", "warm"],
      [`на ${num(-S.spring_change, 0)} дней`, "раньше наступает весна", "green"],
      [`${num(S.fc2035, 1, true)} °C`, `к 2035 г., если тренд 1975–2025 сохранится (95%: ${num(S.fc2035_lo, 1, true)}…${num(S.fc2035_hi, 1, true)})`, "warm"],
    ];
    const host = $(".facts");
    list.forEach(([v, t, c]) => host.insertAdjacentHTML("beforeend", `<div class="fact"><div class="big ${c}">${v}</div><p>${t}</p></div>`));
    host.insertAdjacentHTML("beforeend", `<div class="fact limit"><div class="big gold">!</div><p>Реанализы расходятся в скорости потепления: важно направление, а не третий знак после запятой</p></div>`);
  }

  tiles(); facts(); backtestChart(); forecastChart(); sourcesChart(); snowChart();
  $$(".chart .draw").forEach(p => p.style.setProperty("--len", Math.ceil(p.getTotalLength())));

  // каскадное появление элементов
  const STAGGER = ".kicker, h2, .card, .step, .tile, .fact, .side > *, .demo-steps li, .demo-row .qr-card, .end-left > *, .huge-qr, .hook-text, .s-hook .muted, .foot-note, .s-hook .huge";
  $$(".slide").forEach(s => {
    if (s.classList.contains("s-title") || s.classList.contains("s-3d")) return;
    $$(STAGGER, s).forEach((n, i) => { n.classList.add("reveal"); n.style.transitionDelay = `${.08 + i * .09}s`; });
  });

  // ---------- навигация ----------
  const slides = $$(".slide"), notes = $("#notes"), bar = $("#progress div"), counter = $("#counter");
  let cur = -1;
  const HOOKS = {
    title: s => titleHook(s),
    "globe-trend": s => Globe.show($(".globe-host", s), "trend"),
    "globe-time": s => Globe.show($(".globe-host", s), "time"),
  };
  function go(i) {
    i = Math.max(0, Math.min(slides.length - 1, i));
    if (i === cur) return;
    if (cur >= 0) slides[cur].classList.remove("active");
    Globe.hide();
    cur = i;
    const s = slides[cur];
    void s.offsetWidth;  // перезапуск CSS-переходов при повторном входе
    s.classList.add("active");
    HOOKS[s.dataset.hook]?.(s);
    countUp(s);
    bar.style.width = `${(cur + 1) / slides.length * 100}%`;
    counter.textContent = `${cur + 1} / ${slides.length}`;
    notes.textContent = s.dataset.notes || "";
    history.replaceState(null, "", `#${cur + 1}`);
  }
  function replay() {
    const s = slides[cur], h = s.dataset.hook;
    if (h === "globe-time") Globe.replay();
    else { s.classList.remove("active"); void s.offsetWidth; s.classList.add("active"); HOOKS[h]?.(s); countUp(s); }
  }
  addEventListener("keydown", e => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const next = ["ArrowRight", "ArrowDown", "PageDown", "Space", "Enter"], prev = ["ArrowLeft", "ArrowUp", "PageUp", "Backspace"];
    if (next.includes(e.code)) { e.preventDefault(); go(cur + 1); }
    else if (prev.includes(e.code)) { e.preventDefault(); go(cur - 1); }
    else if (e.code === "Home") go(0);
    else if (e.code === "End") go(slides.length - 1);
    else if (e.code === "KeyF") (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(() => {});
    else if (e.code === "KeyN") notes.classList.toggle("on");
    else if (e.code === "KeyR") replay();
    else if (e.code === "KeyH") document.body.classList.toggle("show-help");
  });
  addEventListener("resize", fit);
  fit();
  go((parseInt(location.hash.slice(1), 10) || 1) - 1);
  document.body.classList.add("show-help");
  setTimeout(() => document.body.classList.remove("show-help"), 5000);
})();
