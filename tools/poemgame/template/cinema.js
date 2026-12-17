"use strict";
// Match the star positions to the rendered pixels, including the part cropped by cover.
function placeLights() {
  if (active || !$("scene").firstElementChild) return;
  const img = $("scene").firstElementChild,
    w = img.clientWidth,
    h = img.clientHeight;
  if (!w || !h) return;
  const ratio = img.naturalWidth ? img.naturalWidth / img.naturalHeight : w / h;
  const fullW = Math.max(w, h * ratio),
    fullH = fullW / ratio;
  const edge = Math.min(43, w * 0.095);
  const banner = document.querySelector(".brand").getBoundingClientRect();
  const top = Math.max(30, banner.bottom - img.getBoundingClientRect().y + (w < 650 ? 20 : 29));
  const bottom = h < 460 ? 50 : 72;
  const gap = w < 370 ? 46 : w < 550 ? 54 : 80;
  const positions = [];
  for (const e of all) {
    const left = (fullW * e.point[0]) / 100 - (fullW - w) * 0.5,
      y = (fullH * e.point[1]) / 100 - (fullH - h) * 0.58;
    const x = Math.min(Math.max(left, edge), w - edge),
      t = Math.min(Math.max(y, top), h - bottom);
    // Find the nearest spot with room for a label and a full tap target.
    let p = { x, y: t },
      best = Infinity;
    for (let dy = -96; dy <= 96; dy += 8) {
      for (let dx = -96; dx <= 96; dx += 8) {
        const dist = dx * dx + dy * dy,
          px = x + dx,
          py = t + dy;
        if (dist >= best || px < edge || px > w - edge || py < top || py > h - bottom) continue;
        if (
          positions.some(
            (a) => Math.abs(a.x - px) < gap && Math.abs(a.y - py) < (w < 550 ? 35 : 44),
          )
        )
          continue;
        p = { x: px, y: py };
        best = dist;
      }
    }
    positions.push(p);
    const pin = pins[e.id];
    pin.style.left = p.x + "px";
    pin.style.top = p.y + "px";
    pin.style.setProperty("--delay", -0.52 * Number(e.id) + "s");
  }
}
function prepareCinema() {
  sym.brush = "M14 5l5 5M3 21l6-2L21 7l-4-4L5 15l-2 6M5 15l4 4";
  const painting = $("painting");
  painting.prepend(document.querySelector("header"));
  const names = document.createElement("button");
  names.id = "names";
  names.innerHTML =
    '<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M2 12Q12-3 22 12Q12 27 2 12Z"/><circle cx="12" cy="12" r="3.8"/></svg>景名';
  names.setAttribute("aria-pressed", "false");
  names.onclick = () =>
    names.setAttribute("aria-pressed", String($("pins").classList.toggle("named")));
  document.querySelector("nav").prepend(names);
  $("help").setAttribute("aria-label", "玩法");
  $("guide").firstElementChild.innerHTML = sparkle();
  const seal = document.querySelector(".seal");
  seal.textContent = "卷";
  document.querySelector(".brand").append(seal);
  new ResizeObserver(placeLights).observe(painting);
  document.fonts.ready.then(placeLights);
}
function sparkle() {
  return '<svg class="spark" aria-hidden="true" viewBox="0 0 32 32" fill="currentColor"><path d="M16 0C18 12 20 14 32 16C20 18 18 20 16 32C14 20 12 18 0 16C12 14 14 12 16 0Z"/></svg>';
}
function lightLabel(e) {
  const glyph = fresh(e) ? sparkle() : solved[e.id] === "shown" ? "阅" : "成";
  return (
    '<b aria-hidden="true">' + glyph + "</b><span>" + safe(e.id) + " " + safe(e.name) + "</span>"
  );
}
function showReading(e, words, stamp) {
  let lines = "";
  for (let j = 0; j < words.length; j += 2) {
    lines +=
      "<div>" +
      words
        .slice(j, j + 2)
        .map((t) => (norm(t) === e.answer ? "<mark>" + safe(t) + "</mark>" : safe(t)))
        .join("") +
      "</div>";
  }
  const direction = e.hints
    .map(
      (h, i) =>
        '<section class="meaning"><h3>' +
        icon(i ? "book" : "brush") +
        hintNames[i] +
        '</h3><p class="source">' +
        safe(h.text) +
        '</p><p class="explain">' +
        safe(h.explanation) +
        "</p></section>",
    )
    .join("");
  popup(
    '<div class="plate"><article class="page' +
      (words.length > 8 ? " epic" : "") +
      '"><div class="plateArt" id="plateArt"></div>' +
      '<div class="verse"><div class="verseHead"><h2>' +
      safe(e.title) +
      "</h2>" +
      (extras?.button || "") +
      "</div>" +
      '<p class="by">' +
      safe(e.dynasty) +
      " · " +
      safe(e.author) +
      '</p><div class="lines">' +
      lines +
      "</div></div></article>" +
      '<section class="notes"><div class="readingTitle"><span class="stamp">' +
      safe(stamp) +
      "</span><span>" +
      safe(e.id) +
      " · " +
      safe(e.name) +
      "</span></div>" +
      "<h2>画中解诗</h2>" +
      direction +
      '<section class="afterword"><h3>品读</h3><p id="reflection">' +
      safe(e.reflection) +
      "</p></section>" +
      '<div class="actions"><button class="primary" id="continue">' +
      (done() ? "查看全卷" : "返回画卷") +
      "</button>" +
      (!done() ? '<button class="small" id="nextScene">下一景 ' + icon("back") + "</button>" : "") +
      "</div></section></div>",
  );
  if ($("nextScene"))
    $("nextScene").onclick = () => {
      const rest = all.slice(all.indexOf(e) + 1).concat(all);
      dismiss();
      select(rest.find(fresh));
    };
}
function illustrateLibrary() {
  for (const btn of document.querySelectorAll(".lib button")) {
    const e = idOf(btn.dataset.id);
    if (fresh(e) || !media["scene" + e.id]) continue;
    const art = document.createElement("img");
    art.alt = "";
    art.src = media["scene" + e.id];
    art.style.objectPosition = e.focus + "% 33%";
    btn.prepend(art);
    btn.classList.add("collected");
  }
}
