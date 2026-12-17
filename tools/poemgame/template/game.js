"use strict";
const $ = (id) => document.getElementById(id);
const game = JSON.parse($("script").textContent),
  cinema = game.edition === "cinema",
  fixed = new Set((game.fixed || []).map((point) => point.join(","))),
  all = game.entries,
  media = game.media;
const sym = {
  grid: "M3 3H21V21H3ZM3 12H21M12 3V21",
  hand: "M7 10V6a5 5 0 0 1 10 0v1M10 16V6a2 2 0 0 1 4 0v6l5 1q3 1 2 5l-2 4H10l-6-8q1-3 6 2Z",
  back: "M20 12H4M11 5l-7 7 7 7",
  x: "M6 6l12 12M18 6L6 18",
  help: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M9 9a3 3 0 0 1 6 0q0 2-3 3v2M12 17v.3",
  expand: "M4 9V4h5M15 4h5v5M4 15v5h5M15 20h5v-5",
  shrink: "M4 9h5V4M15 4v5h5M4 15h5v5M15 20v-5h5",
  reset: "M3 5v6h6M3 11a9 9 0 1 1 2 7",
  book: "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14",
  shuffle: "M3 6h3c5 0 6 12 11 12h4l-3-3m3 3-3 3M3 18h3q2 0 4-3M14 9q2-3 4-3h3l-3-3m3 3-3 3",
  tick: "M5 12l5 5L20 6",
};
const icon = (k) =>
  '<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="' +
  sym[k] +
  '"/></svg>';
document.querySelectorAll("[data-icon]").forEach((i) => (i.innerHTML = icon(i.dataset.icon)));
const safe = (v) => String(v).replace(/[&<>"']/g, (ch) => "&#" + ch.charCodeAt(0) + ";");
const idOf = (id) => all.find((e) => e.id === id);
const norm = (t) => t.normalize("NFKC").replace(/[\s\p{P}]/gu, "");
const key = (cinema ? "poemgame:cinema:" : "poemgame:v1:") + game.key;
const $modal = $("modal"),
  answer = $("answer");
let solved = {},
  hints = {},
  active = null,
  selectedArt = null,
  composing = false,
  restored = false;
let toastTimer;
const extras = typeof setupPlayback === "function" ? setupPlayback() : null;
const hintNames = extras?.names || ["诗缘", "寻句"];
const total = () => Object.keys(solved).length,
  done = () => total() === all.length;
const fresh = (e) => !solved[e.id];
const axis = (e) => (e.dir === "H" ? "横" : "纵") + "向 · " + e.answer.length + " 字";
function save() {
  try {
    localStorage.setItem(key, JSON.stringify({ solved, hints, muted: extras?.muted }));
  } catch {
    notify("浏览器未允许存档，进度仅保留在当前页面");
  }
}
try {
  let s = JSON.parse(localStorage.getItem(key) || "{}");
  all.forEach((e) => {
    if (["first", "second", "shown"].includes(s.solved?.[e.id])) solved[e.id] = s.solved[e.id];
    if (s.hints?.[e.id]) hints[e.id] = true;
  });
  if (extras) extras.muted = !!s.muted;
  restored = total() > 0;
} catch {}
function notify(t) {
  clearTimeout(toastTimer);
  $("toast").textContent = t;
  $("toast").className = "on";
  toastTimer = setTimeout(() => ($("toast").className = ""), 2600);
}
function message(t = "", warn = false) {
  $("feedback").textContent = t;
  $("feedback").className = warn ? "warn" : "";
}
function artwork(container, e, plate = false) {
  if (cinema) plate = false;
  const k = e ? (plate ? "art" : "scene") + e.id : "panorama";
  let node = document.createElement(media[k] ? "img" : "canvas");
  const desc = cinema
    ? e
      ? e.alt || e.name
      : game.alt
    : e
      ? plate
        ? e.art
        : e.scene
      : game.panorama;
  if (cinema) {
    container.style.setProperty("--crop", e ? e.focus + "% 43%" : "50% 58%");
    if (!e && media[k]) node.onload = placeLights;
    if (e && media[k])
      node.onload = () =>
        node.toggleAttribute("data-wide", node.naturalWidth > 2 * node.naturalHeight);
  }
  node.setAttribute("role", "img");
  node.setAttribute("aria-label", desc);
  if (media[k]) {
    node.alt = desc;
    node.src = media[k];
  } else paint(node, e?.motif, plate);
  container.style.setProperty("--focus", e ? e.point[0] + "% " + e.point[1] + "%" : "50% 50%");
  const crops = { sun: "20%", skiff: "60%", gate: "27%", wine: "25%", temple: "34%" };
  if (plate) container.style.setProperty("--crop", (crops[e.motif] || "50%") + " 50%");
  container.replaceChildren(node);
}
function weather() {
  if (matchMedia("(prefers-reduced-motion:reduce)").matches) return;
  function detect(description) {
    const text = description.replace(/(?:无|不要|将要|即将|不)下?[雨雪]|[雨雪]前/g, "");
    return /雨/.test(text) ? "rain" : /雪/.test(text) ? "snow" : "clear";
  }
  const effects = new Map(all.map((e) => [e.id, e.weather || detect(e.scene)]));
  const panorama = detect(game.panorama);
  let last = 0;
  const n = $("snow"),
    c = n.getContext("2d"),
    flakes = Array.from({ length: 119 }, () => [Math.random(), Math.random(), Math.random()]);
  function frame(t) {
    requestAnimationFrame(frame);
    if (t - last < 42 || $modal.open) return;
    last = t;
    if (n.width !== n.clientWidth || n.height !== n.clientHeight) {
      n.width = n.clientWidth;
      n.height = n.clientHeight;
    }
    c.clearRect(0, 0, n.width, n.height);
    const effect = active ? effects.get(active.id) : panorama;
    if (effect === "clear") return;
    for (const [x, y, z] of flakes) {
      const a = n.width * ((x + 0.02 * Math.sin(t * 0.0005 + y * 74) + t * 0.000011 + 1) % 1);
      const b = n.height * ((y + t * 0.00006 * (0.4 + z)) % 1);
      c.fillStyle = "rgba(255,255,248," + (0.4 + z * 0.52) + ")";
      if (effect === "rain") {
        const h = (b * 4) % n.height;
        c.strokeStyle = "rgba(220,242,247,.52)";
        c.beginPath();
        c.moveTo(a, h);
        c.lineTo(a - 2, h + 8);
        c.stroke();
      } else {
        c.beginPath();
        c.arc(a, b, 0.5 + z * 1.7, 0, Math.PI * 2);
        c.fill();
      }
    }
  }
  requestAnimationFrame(frame);
}
const cells = new Map(),
  pins = {};
$("board").style.setProperty("--cols", game.board.width);
$("board").style.setProperty("--rows", game.board.height);
function highlight(ids = []) {
  cells.forEach((cell) =>
    cell.node.classList.toggle(
      "hot",
      cell.owners.some((e) => ids.includes(e.id)),
    ),
  );
  all.forEach((e) => pins[e.id].classList.toggle("lit", ids.includes(e.id)));
}
function init() {
  $("name").textContent = document.title = game.title;
  $("count").textContent = "/ " + all.length;
  for (const e of all) {
    const pin = document.createElement("button");
    pins[e.id] = pin;
    pin.className = "pin";
    pin.dataset.id = e.id;
    pin.style.left = e.point[0] + "%";
    pin.style.top = e.point[1] + "%";
    pin.onclick = () => select(e);
    $("pins").append(pin);
    for (let i = 0; i < e.answer.length; i++) {
      const x = e.x + (e.dir === "H" ? i : 0),
        y = e.y + (e.dir === "V" ? i : 0),
        k = x + "," + y;
      if (!cells.has(k)) {
        const node = document.createElement("button");
        node.className = "cell";
        node.style.gridArea = y + 1 + "/" + (x + 1);
        const cell = { node, owners: [], starts: [], value: e.answer[i], given: fixed.has(k) };
        cells.set(k, cell);
        node.onclick = () => {
          const group = cell.owners,
            other = group.filter(fresh);
          const next =
            group.includes(active) && group.length > 1
              ? group.find((a) => a !== active)
              : other[0] || group[0];
          select(next);
        };
        node.onpointerenter = (ev) => {
          if (ev.pointerType === "mouse") highlight(cell.owners.map((a) => a.id));
        };
        node.onpointerleave = () => highlight();
        $("board").append(node);
      }
      const cell = cells.get(k);
      cell.owners.push(e);
      if (!i) cell.starts.push(e.id);
    }
    pin.onpointerenter = (ev) => {
      if (ev.pointerType === "mouse") highlight([e.id]);
    };
    pin.onpointerleave = () => highlight();
  }
  if (cinema) prepareCinema();
  $("clue1").dataset.label = hintNames[0];
  $("clue2").dataset.label = hintNames[1];
  extras?.init();
  scrollView();
  weather();
}
function refresh(latest) {
  $("solved").textContent = total();
  $("meter").innerHTML = all
    .map((_, i) => '<span class="' + (i < total() ? "red" : "") + '"></span>')
    .join("");
  for (const e of all) {
    const pin = pins[e.id];
    pin.classList.toggle("done", !fresh(e));
    pin.innerHTML = cinema
      ? lightLabel(e)
      : "<b>" + (fresh(e) ? e.id : icon("tick")) + "</b><span>" + safe(e.name) + "</span>";
    pin.setAttribute("aria-label", e.id + " " + e.name + (fresh(e) ? "" : " 已完成"));
  }
  let delay = 0;
  cells.forEach(({ node, owners, starts, value, given }) => {
    let known = owners.some((e) => !fresh(e)),
      label = cinema && starts.length > 1 ? starts.map(Number).join("/") : starts.join("·");
    node.classList.toggle("active", owners.includes(active));
    node.classList.toggle("known", known);
    node.classList.toggle("given", given && !known);
    node.classList.toggle("fresh", owners.includes(latest));
    node.innerHTML =
      known || given ? '<b class="glyph">' + safe(value) + "</b>" : "<span>" + label + "</span>";
    if (given && !known && label) node.dataset.start = label;
    else delete node.dataset.start;
    if (owners.includes(latest))
      node.firstElementChild.style.animationDelay = delay++ * 0.045 + "s";
    node.setAttribute(
      "aria-label",
      owners.map((e) => e.id + " " + axis(e)).join(" / ") +
        (known ? " " + value : given ? " 预填 " + value : " 空格"),
    );
  });
  $("entry").hidden = done();
  $("finished").hidden = !done();
  $("reveal").hidden = !active;
  $("guide").hidden = !!active;
  $("guide").querySelector("span").textContent = done()
    ? "本卷已成，点印重温全诗"
    : cinema
      ? "轻点星光，入画猜诗"
      : "点画中朱印，入景猜诗";
  $("another").innerHTML = icon("shuffle") + (active ? "换一题" : "随机一题");
}
function scrollView() {
  extras?.stop();
  active = null;
  highlight();
  document.body.classList.remove("play");
  $("pins").hidden = false;
  $("detail").hidden = true;
  if (selectedArt !== "scroll") {
    artwork($("scene"));
    selectedArt = "scroll";
  }
  $("prompt").textContent = "写下诗句";
  if (cinema && matchMedia("(max-width:820px),(max-aspect-ratio:9/10)").matches)
    window.scrollTo(0, 0);
  answer.placeholder = cinema ? "输入本卷中的任意一句" : "输入任意一句诗";
  answer.value = "";
  message(
    restored
      ? "已恢复上次的进度。"
      : fixed.size
        ? "朱字是预填字。点一格，去读这句的诗缘。"
        : "也可点击田字格，查看对应的画中诗。",
  );
  $("pattern").hidden = true;
  restored = false;
  refresh();
}
function select(e) {
  if (!fresh(e)) return reward(e, true);
  active = e;
  extras?.stop();
  highlight();
  extras?.chime();
  document.body.classList.add("play");
  $("pins").hidden = true;
  $("detail").hidden = false;
  if (selectedArt !== e.id) {
    artwork($("scene"), e);
    selectedArt = e.id;
  }
  $("number").textContent = e.id;
  $("sceneTitle").textContent = e.name;
  $("clue1").textContent = e.hints[0].text;
  $("clue2").hidden = !hints[e.id];
  $("clue2").textContent = e.hints[1].text;
  renderHintButton();
  if (fixed.size) {
    const strip = $("pattern");
    const chars = Array.from(e.answer, (ch, i) => {
      const k = [e.x + (e.dir === "H" ? i : 0), e.y + (e.dir === "V" ? i : 0)].join(",");
      const cell = cells.get(k);
      if (cell.owners.some((o) => !fresh(o))) return "<b>" + safe(ch) + "</b>";
      return cell.given ? '<b class="seed">' + safe(ch) + "</b>" : "<b></b>";
    });
    strip.innerHTML = chars.join("");
    strip.hidden = false;
  }
  $("prompt").textContent = e.id + " · " + axis(e);
  answer.placeholder = "输入" + e.answer.length + "字诗句";
  answer.value = "";
  message(
    extras
      ? hints[e.id]
        ? "两条提示已展开，交叉格也能帮你。"
        : extras.guide
      : "请写整句，包含格中已有的字。",
  );
  refresh();
  if (matchMedia("(max-width:820px),(max-aspect-ratio:9/10)").matches) window.scrollTo(0, 0);
}
function renderHintButton() {
  const expanded = !$("clue2").hidden;
  $("more").setAttribute("aria-expanded", String(expanded));
  $("more").innerHTML = extras
    ? extras.label(expanded)
    : icon("book") + (expanded ? "收起提示" : "第二条提示");
}
$("more").onclick = () => {
  const e = active;
  const first = !hints[e.id];
  if (first) {
    hints[e.id] = true;
    save();
  }
  $("clue2").hidden = extras ? false : !$("clue2").hidden;
  renderHintButton();
  if (!extras) message("请写整句，包含格中已有的字。");
  if (extras) {
    message("两条提示已展开，交叉格也能帮你。");
    if (!first || !extras.muted) extras.hint(e);
  }
};
function submitSolution() {
  const raw = norm(answer.value);
  if (!raw) return message("请先写下诗句。", true);
  const exact = all.find((e) => [e.answer, ...(e.aliases || [])].some((v) => norm(v) === raw));
  if (exact) {
    if (cinema && active && exact !== active)
      return message("这句属于另一处景。请写出当前画中的诗句。", true);
    if (!fresh(exact)) return message("这句已经入卷，可在诗集中重读。");
    return solve(exact, false);
  }
  if (active) {
    const lines = active.text.match(/[\u3400-\u9fff]+/g),
      ix = lines.indexOf(active.answer);
    if (lines.includes(raw) || norm(active.title) === raw) {
      message("找对诗了！请写《" + active.title + "》第 " + (ix + 1) + " 句。", true);
    } else if (raw.length !== active.answer.length) {
      message("这里要填 " + active.answer.length + " 个字，你写了 " + raw.length + " 个。", true);
    } else {
      const n = Array.from(raw).filter((ch, i) => ch === active.answer[i]).length;
      message(
        n ? "有 " + n + " 个字的位置对了，再读一遍。" : "再读读提示，留意所求的是哪一句。",
        true,
      );
    }
  } else
    message(
      cinema ? "本卷还没找到这句。试试点一处星光。" : "本卷还没找到这句。试试点一处朱印。",
      true,
    );
}
function solve(e, shown) {
  solved[e.id] = shown ? "shown" : hints[e.id] ? "second" : "first";
  save();
  answer.value = "";
  active = e;
  refresh(e);
  if (!shown) extras?.chime(true);
  reward(e, false);
}
const labels = { first: "妙手得之", second: "会意成诗", shown: "赏读原诗" };
function popup(html, narrow = false) {
  extras?.stop();
  $("inside").innerHTML = html;
  $modal.classList.toggle("narrow", narrow);
  if (cinema) {
    $modal.classList.toggle("reading", !!$("plateArt"));
    $modal.setAttribute("aria-label", $("inside").querySelector("h2")?.textContent || "画中寻诗");
  }
  if (!$modal.open) $modal.showModal();
  $modal.scrollTop = 0;
}
function dismiss() {
  extras?.stop();
  $modal.close();
  $modal.classList.remove("reading");
  $("inside").replaceChildren();
  if (active && !fresh(active)) scrollView();
}
function reward(e, review) {
  const words = e.text.match(/[^，。！？；、]+[，。！？；、]?/g);
  const list = words
    .map((t) =>
      norm(t) === e.answer
        ? "<div><mark>" + safe(t) + "</mark></div>"
        : "<div>" + safe(t) + "</div>",
    )
    .join("");
  const many = words.length > 8;
  const stamp = !review && done() ? "全卷已成 · " + total() + " 景" : labels[solved[e.id]];
  if (cinema) showReading(e, words, stamp);
  else
    popup(
      '<div class="plate"><div class="plateArt" id="plateArt"></div><article class="page"><span class="stamp">' +
        stamp +
        "</span><h2>" +
        safe(e.title) +
        '</h2><p class="by">' +
        safe(e.dynasty) +
        " · " +
        safe(e.author) +
        '</p><div class="lines' +
        (many ? " long" : "") +
        '" tabindex="0">' +
        list +
        "</div>" +
        (many ? '<p class="readtip">上下滚动，读完 ' + words.length + " 句</p>" : "") +
        '<div class="actions">' +
        (extras?.button || "") +
        '<button class="primary" id="continue">' +
        (done() ? "查看全卷" : "返回画卷") +
        "</button></div></article></div>",
    );
  artwork($("plateArt"), e, true);
  extras?.bind(e);
  $("continue").onclick = () => {
    dismiss();
    scrollView();
    if (done()) library();
  };
  const line = $("inside").querySelector("mark");
  if (!cinema && line && many) {
    const list = line.parentNode.parentNode;
    list.scrollTop = Math.max(
      0,
      line.getBoundingClientRect().top - list.getBoundingClientRect().top - list.clientHeight * 0.4,
    );
  }
}
function library() {
  const n = Object.values(solved).filter((x) => x === "shown").length;
  popup(
    '<div class="pop"><h2>' +
      (done() ? "满卷皆诗" : "诗集") +
      "</h2><p>共 " +
      all.length +
      " 景　·　猜中 " +
      (total() - n) +
      " 句　·　赏读 " +
      n +
      ' 句</p><div class="lib">' +
      all
        .map(
          (e) =>
            '<button data-id="' +
            e.id +
            '"><span>' +
            e.id +
            "</span>" +
            (fresh(e) ? safe(e.name) : "<b>" + safe(e.title) + "</b>") +
            "</button>",
        )
        .join("") +
      "</div></div>",
  );
  if (cinema) illustrateLibrary();
  $("inside")
    .querySelectorAll("[data-id]")
    .forEach(
      (b) =>
        (b.onclick = () => {
          const e = idOf(b.dataset.id);
          dismiss();
          select(e);
        }),
    );
}
function confirmAction(title, copy, action, yes) {
  popup(
    '<div class="pop"><h2>' +
      title +
      "</h2><p>" +
      copy +
      '</p><div class="actions"><button class="small" id="cancel">取消</button><button class="primary" id="yes">' +
      action +
      "</button></div></div>",
    true,
  );
  $("cancel").onclick = dismiss;
  $("yes").onclick = () => {
    dismiss();
    yes();
  };
}
$("help").innerHTML = icon("help") + "<span>玩法</span>";
$("help").onclick = () =>
  popup(
    '<div class="pop"><h2>如何寻诗</h2><p><b>一 · 入景</b>　点画中' +
      (cinema ? "星光" : "朱印") +
      "或田字格，选一处景。格子交叉处再点一次，可以切换方向。</p><p><b>二 · 猜句</b>　" +
      (extras
        ? "先看画，再按需点第二条提示。"
        : "先读「诗缘」，想不起时再展开「寻句」。朱色是预填字，每句已有一字。") +
      "输入整句，标点和空格都可以省略。</p><p><b>三 · 落墨</b>　答对后共用的字会同时填入相交的诗句。想跳过可以换一题，或选择「赏原诗」直接揭晓，单独计入赏读。</p><p>全卷共 " +
      all.length +
      " 句。" +
      (cinema
        ? "点「景名」展开所有题签。点诗集，重温全诗与两条提示的解析。外画是想象中的江山，内画随各首诗变换时令。"
        : "诗集可重看原文。") +
      (extras?.help || "重来会保留预填字。") +
      "</p></div>",
    true,
  );
$("library").onclick = $("recap").onclick = library;
$("reveal").onclick = () =>
  confirmAction(
    "赏读这首诗？",
    "将显示完整原诗并填入答案。本题记为赏读，不计入猜中。",
    "赏原诗",
    () => solve(active, true),
  );
$("restart").onclick = () =>
  confirmAction("重新寻诗？", "本卷的答题和提示记录将清空。", "清空重来", () => {
    solved = {};
    hints = {};
    save();
    scrollView();
  });
$("answerform").onsubmit = (ev) => {
  ev.preventDefault();
  if (!composing) submitSolution();
};
answer.oncompositionstart = () => (composing = true);
answer.oncompositionend = () => (composing = false);
$("another").onclick = () => {
  const opts = all.filter((e) => fresh(e) && active !== e);
  if (opts.length) select(opts[Math.floor(Math.random() * opts.length)]);
  else message("这是最后一题，慢慢想。");
};
$("close").onclick = dismiss;
$modal.oncancel = (ev) => {
  ev.preventDefault();
  dismiss();
};
$modal.onclick = (ev) => {
  if (ev.target === $modal) dismiss();
};
$("back").onclick = scrollView;
$("expand").innerHTML = icon("expand");
if (!document.fullscreenEnabled) $("expand").hidden = true;
$("expand").onclick = async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch {
    notify("当前浏览器无法切换全屏");
  }
};
document.onfullscreenchange = () => {
  $("expand").innerHTML = icon(document.fullscreenElement ? "shrink" : "expand");
  $("expand").setAttribute("aria-label", document.fullscreenElement ? "退出全屏" : "进入全屏");
};
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$modal.open && active && !e.isComposing) scrollView();
});
init();
