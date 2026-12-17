// Brush primitives in scroll coordinates. Each vignette is composed again for the poem plate.
function paint(canvas, motif = "scroll", plate = false) {
  const main = motif === "scroll",
    W = 1200,
    H = 1000,
    c = canvas.getContext("2d");
  canvas.width = main ? 2400 : 1800;
  canvas.height = main ? 2000 : 1500;
  c.scale(canvas.width / W, canvas.height / H);
  let seed = [...motif].reduce((s, ch) => (s * 31 + ch.charCodeAt(0)) >>> 0, plate ? 5 : 4);
  const rand = () => (seed = (Math.imul(1664525, seed) + 1013904223) >>> 0) / 4294967296;
  const R = (a, b) => a + (b - a) * rand(),
    pick = (a) => a[Math.floor(rand() * a.length)];
  const night = ["moon", "gate", "temple"].includes(motif),
    green = ["rain", "skiff", "ridge", "market", "moon"].includes(motif);
  const ink = night ? "#112836" : "#163946",
    snow = night ? "#aac7cf" : green ? "#9dba9a" : "#f7f6eb";
  const wrap = (x, y, s, fn) => {
    c.save();
    c.translate(x, y);
    c.scale(s, s);
    fn();
    c.restore();
  };
  function grad(y, z, ...colors) {
    const g = c.createLinearGradient(0, y, 0, z);
    colors.forEach((v, i) => g.addColorStop(i / (colors.length - 1), v));
    return g;
  }
  function rect(x, y, w, h, color) {
    c.fillStyle = color;
    c.fillRect(x, y, w, h);
  }
  function dot(x, y, rx, ry, color, angle = 0) {
    c.beginPath();
    c.ellipse(x, y, rx, ry, angle, 0, 2 * Math.PI);
    c.fillStyle = color;
    c.fill();
  }
  function path(ps, color, width = 0) {
    c.beginPath();
    for (let i = 0; i < ps.length; i += 2)
      i ? c.lineTo(ps[i], ps[i + 1]) : c.moveTo(ps[i], ps[i + 1]);
    if (width) {
      c.strokeStyle = color;
      c.lineWidth = width;
      c.stroke();
    } else {
      c.closePath();
      c.fillStyle = color;
      c.fill();
    }
  }
  function curve(d, color, w = 0) {
    const p = new Path2D(d);
    if (w) {
      c.lineWidth = w;
      c.strokeStyle = color;
      c.stroke(p);
    } else {
      c.fillStyle = color;
      c.fill(p);
    }
  }
  function glow(x, y, r, color) {
    const g = c.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, color);
    g.addColorStop(1, color.slice(0, 7) + "00");
    dot(x, y, r, r, g);
  }
  // Midpoint displacement retains large folds under the dry brush texture.
  function ridge(pts, rough) {
    const a = [];
    function split(x, y, X, Y) {
      if (X - x < 3) {
        a.push([x, y]);
        return;
      }
      const m = (X + x) / 2,
        h = (Y + y) / 2 + R(-1, 1) * rough * Math.pow(X - x, 0.72);
      split(x, y, m, h);
      split(m, h, X, Y);
    }
    for (let i = 0; i < pts.length - 2; i += 2) split(...pts.slice(i, i + 4));
    a.push(pts.slice(-2));
    return a;
  }
  function peaks(p, base, tint, fade, rough, amount) {
    const a = ridge(p, rough);
    const shape = [...a.flat(), p[p.length - 2], base, p[0], base];
    c.save();
    path(shape, grad(Math.min(...a.map((t) => t[1])), base, tint, fade));
    c.clip();
    // Triangular faces and striations.
    for (let i = 2; i < a.length; i++) {
      const [x, y] = a[i],
        h = base - y,
        slope = a[i - 2][1] - y;
      let length = h * R(0.16, 1.3),
        lean = R(0.18, 0.48) * length;
      const light = slope > 0;
      c.globalAlpha = R(0.025, 0.16);
      path(
        [
          x - 5,
          y,
          x + 4,
          y - 7,
          x + R(-25, 20) - lean,
          y + length,
          x - lean * 0.6 - 7,
          y + length * 0.48,
        ],
        light ? snow : ink,
      );
      if (amount && (rand() < 0.76 || light)) {
        c.globalAlpha = R(0.25, 0.94);
        const z = R(0.5, 1.5) * amount * (light ? 1 : 0.42);
        path(
          [
            x - 7,
            y - 7,
            x + 3,
            y - 7,
            x + 3,
            y + z * 0.15,
            x - R(0, 6),
            y + z * 0.38,
            x - R(2, 14),
            y + z,
            x - 7,
            y + z * 0.23,
          ],
          snow,
        );
        c.globalAlpha = 0.46;
        dot(x, y + R(0, z * 0.8), R(1, 4), R(0.3, 2), snow);
      }
    }
    for (let i = 0; i < 1250; i++) {
      const [x, y] = pick(a),
        d = R(0, base - y);
      c.globalAlpha = R(0.04, 0.25) * (1 - d / (base - y));
      dot(x - 0.25 * d, y + d, R(0.2, 1.8), R(1, 10), pick([ink, snow]), 0.4);
    }
    c.restore();
  }
  function fog(y, r, opacity) {
    c.save();
    c.globalAlpha = opacity;
    rect(
      0,
      y - r,
      W,
      r * 2,
      grad(y - r, y + r, "#faf8ef00", night ? "#8fa9b4" : "#faf8ef", "#faf8ef00"),
    );
    c.restore();
  }
  function pine(x, y, s, col = ink, load = 1) {
    wrap(x, y, s, () => {
      const tilt = R(-13, 13);
      path([-3, 3, tilt, -114, 4, -23, 4, 1], col);
      for (let i = 0; i < 15; i++) {
        let v = i / 15,
          h = -104 + v * 78 + R(-3, 3),
          xx = tilt * (1 - v * 0.78),
          dir = i % 2 ? 1 : -1,
          z = (v * 0.85 + 0.18) * R(28, 50),
          tip = xx + dir * z;
        path([xx, h - 9, tip, h + 8, xx, h + 1], col);
        for (let j = 0; j < 12; j++) {
          let m = rand(),
            ax = xx + (tip - xx) * m,
            ay = h - 6 + m * 11 + R(-4, 5);
          dot(ax, ay, z * 0.32, 4 + v * 2, col, dir * R(-0.1, 0.36));
          if (j % 3 === 0) path([ax - 6, ay, ax + dir * 4, ay - 9, ax + 7, ay], col);
        }
        if (load) {
          for (let j = 0; j < 8; j++) {
            let k = R(0.13, 1);
            dot(
              xx + (tip - xx) * k,
              h - 11 + k * 10 + R(-2, 2),
              R(0.1, 0.47) * z,
              R(1, 4) * load,
              snow,
              dir * 0.07,
            );
          }
        }
      }
    });
  }
  function rock(x, y, w, h, trees = 0, col = "#244b54") {
    const rim = ridge(
      [
        x - w,
        y,
        x - w * 0.72,
        y - h * 0.5,
        x - w * 0.23,
        y - h * 0.94,
        x + w * 0.23,
        y - h,
        x + w * 0.84,
        y - h * 0.32,
        x + w,
        y - 3,
      ],
      0.53,
    );
    path([x - w, y + 3, ...rim.flat(), x + w, y + 6], grad(y - h, y, col, ink));
    for (let j = 0; j < w * 0.9; j++) {
      let [a, b] = pick(rim),
        q = R(0.2, 0.94);
      path(
        [a, b, a - R(0, 14), b + (y - b) * q, a + R(0, 9), b + 4],
        pick(["#f8f3dc45", "#0a273637", "#091d2c6f"]),
      );
    }
    for (let j = 0; j < trees; j++) {
      const [a, b] = pick(rim);
      pine(a, b + 5, (R(0.2, 0.78) * h) / 90, col);
    }
    for (let [a, b] of rim) {
      dot(a, b, R(3, 12), R(2, 7), snow);
      if (rand() < 0.32) dot(a, b + 9, R(3, 7), 2, "#eeeede99");
    }
    for (let j = 0; j < w / 4; j++)
      dot(x + R(-w, w), y + R(6, 16), R(1, 10), R(0.4, 2), "#1d415264");
  }
  function house(x, y, s, levels = 1) {
    wrap(x, y, s, () => {
      const wood = "#553a2d",
        tile = "#132f39";
      for (let n = 0; n < levels; n++) {
        const k = Math.pow(0.83, n);
        c.save();
        c.scale(k, k);
        rect(-61, -53, 122, 54, wood);
        rect(-54, -44, 108, 43, grad(-45, 0, "#ae5629", "#ffcb6d", "#ed9042"));
        for (let i = -54; i <= 54; i += 9) rect(i - 1, -46, 2.8, 47, wood);
        for (let i = -60; i <= 60; i += 30) rect(i - 2.5, -55, 6, 58, "#271f1a");
        for (let i of [-42, -33, -11, -5]) rect(-60, i, 120, 2.8, wood);
        rect(-72, -2, 144, 6, tile);
        rect(-72, -14, 144, 2.6, "#943c24");
        for (let i = -72; i <= 72; i += 12) rect(i - 1.6, -18, 3, 18, "#6f3724");
        // Swooping eaves with a ridge of snow.
        curve(
          "M-97 -74 Q-91 -46 0 -103 Q83 -49 97 -75 Q91 -53 63 -50 Q2 -39 -66 -50 Q-88 -52 -97 -74",
          tile,
        );
        curve(
          "M-95 -73 Q-75 -59 -30 -98 L30 -98 Q73 -60 95 -73 Q58 -40 0 -57 Q-58 -45 -95 -73",
          snow,
        );
        curve("M-96 -74 Q-78 -64 -31 -99 L30 -99 Q77 -62 96 -74", tile, 3);
        for (let i = -12; i <= 12; i++) {
          const a = i * 6.2;
          path([a * 0.4, -95, a, -56 - Math.abs(a) * 0.11], "#38535a80", 1);
        }
        curve("M-43 -106 Q0 -96 43 -106 L37 -97 L-37 -97Z", ink);
        if (levels > 1 && n === levels - 1) {
          path([-49, -85, 0, -140, 49, -85], tile);
          path([-38, -92, 0, -131, 27, -93], snow);
          rect(-2, -172, 4, 45, tile);
          for (let j = 0; j < 4; j++) dot(0, -147 + j * 6, 3 + j, 2.1, tile);
        }
        for (let b of [-69, 69]) {
          rect(b, -53, 1.2, 31, "#391f18");
          dot(b, -33, 5, 7, "#d04f2b");
          dot(b, -33, 2, 5, "#ffb33b");
          glow(b, -33, 19, "#ff7c3277");
        }
        c.restore();
        c.translate(0, -85 * k);
      }
    });
  }
  function person(x, y, s, col = "#af3e21", hat = false) {
    wrap(x, y, s, () => {
      path([-6, 2, -3, -24, 3, -24, 7, 4], ink);
      dot(0, -35, 4.7, 6, ink);
      path([-6, -29, 1, -33, 6, -27, 11, -5, 2, -7, -11, -4, -6, -19, -10, -12, -15, -14], col);
      path([-6, -26, -13, -21, -26, -19, -30, -22, -20, -22, -6, -30], col);
      if (hat) path([-12, -35, 1, -43, 13, -35], "#855433");
    });
  }
  function boat(x, y, s, sail = false, angler = false) {
    wrap(x, y, s, () => {
      for (let i = 0; i < 48; i++) dot(R(-94, 100), R(1, 27), R(3, 40), R(0.4, 1.6), "#15384744");
      curve("M-95 -17 Q-8 4 94 -17 L72 -1 Q13 11 -68 2Z", "#291e18");
      curve("M-95 -17 Q-8 4 94 -17", "#bd7743", 3);
      curve("M-52 -10 Q-44 -60 18 -33 L36 -9Z", "#6f432a");
      curve("M-52 -16 Q-44 -60 18 -33 L24 -24 Q-11 -33 -52 -16", snow);
      for (let j = -3; j <= 3; j++) path([j * 9 - 10, -31, j * 9, -11], "#2a251e", 2.3);
      if (sail) {
        rect(-5, -167, 3, 149, ink);
        curve("M-3 -163 Q50 -132 60 -55 L-4 -46Z", "#dbad71");
        for (let j = 0; j < 8; j++)
          path([-4, -56 - j * 12, 55 - j * j * 0.8, -65 - j * 12], "#724532", 1.5);
      }
      if (angler) {
        person(51, -10, 0.85, "#895028", true);
        curve("M54 -29 Q178 -118 235 -47", ink, 2);
        path([235, -47, 234, 17], ink, 0.8);
      } else person(50, -10, 0.86);
      dot(-62, -19, 4.5, 6, "#d8491a");
      glow(-62, -19, 17, "#ffc54b9f");
    });
  }
  function flowers(x, y, s, bloom) {
    wrap(x, y, s, () => {
      function shoot(a, b, ang, l, w, n) {
        let xx = a,
          yy = b;
        for (let j = 0; j < 5; j++) {
          const nx = xx + l * 0.2 * Math.cos(ang),
            ny = yy + l * 0.2 * Math.sin(ang);
          const k = w * (1 - j * 0.085);
          path(
            [
              xx - k * 0.45,
              yy + k * 0.3,
              xx,
              yy - k * 0.63,
              nx + k * 0.45,
              ny - k * 0.35,
              nx,
              ny + k * 0.5,
            ],
            "#332e2a",
          );
          path([xx, yy, nx, ny], "#342e27", k * 0.68);
          if (j % 2 === 0 && w > 8) path([xx, yy - k * 0.49, nx, ny - k * 0.46], snow, k * 0.26);
          if (n && (j === 1 || j === 3 || j === 4))
            shoot(
              nx,
              ny,
              ang + (j === 4 ? 0.33 : (j === 1 ? -1 : 1) * R(0.4, 1.12)),
              l * R(0.44, 0.72),
              w * 0.4,
              n - 1,
            );
          if (w < 5) {
            for (let i = 0; i < 3; i++) {
              const u = nx + R(-8, 8),
                v = ny + R(-8, 8),
                z = R(1.4, 4.1);
              dot(
                u,
                v,
                z,
                z * 0.76,
                pick(bloom ? ["#fffdf1", "#fffdf1", "#d6deda"] : ["#ad251d", "#db5730", "#93201d"]),
              );
              dot(u + 1, v + 1, z * 0.28, z * 0.33, "#efbc72");
            }
          }
          xx = nx;
          yy = ny;
          ang += R(-0.33, 0.33);
        }
      }
      shoot(0, 0, -0.69, 295, 32, 4);
      shoot(-90, -75, -1.07, 242, 26, 4);
    });
  }
  function flock(x, y, s) {
    for (let i = 0; i < 10; i++) {
      const a = i * 21 * s,
        b = Math.abs(4 - i) * R(7, 16) * s;
      wrap(x + a, y + b + R(-5, 5), R(0.36, 1) * s, () =>
        curve("M-13 -6 Q-8 -7 0 -1 Q9 -11 13 -10 Q5 -5 0 3Z", ink),
      );
    }
  }
  const sunX = main ? 797 : plate ? 739 : 590,
    sunY = main ? 164 : 212,
    sunR = main ? 58 : plate ? 69 : 110;
  rect(
    0,
    0,
    W,
    H,
    night
      ? grad(0, 630, "#122d40", "#537484", "#c4bda0")
      : green
        ? grad(0, 640, "#91b9b6", "#f7eacb", "#f5f0d8")
        : grad(0, 590, "#b4cdd1", "#e3e6dc", "#fff2d8", "#e5ece7"),
  );
  if (motif !== "fisher" && motif !== "rain" && motif !== "plum") {
    glow(sunX, sunY, sunR * 2.7, night ? "#fffbd572" : "#ffecbbcc");
    dot(
      sunX,
      sunY,
      sunR,
      sunR,
      night ? "#fff3ce" : grad(sunY - sunR, sunY + sunR, "#de6244", "#ed8a55", "#f8c594"),
    );
  }
  for (let j = 0; j < 46; j++)
    dot(R(0, W), R(60, 340), R(10, 220), R(0.6, 4), night ? "#93a9ab25" : "#fffced58");
  peaks(
    [-10, 140, 120, 111, 290, 228, 437, 76, 530, 225, 700, 175, 875, 251, 1060, 128, 1205, 195],
    500,
    "#628a97",
    "#dfebe6",
    1.22,
    31,
  );
  fog(307, 108, 0.74);
  peaks(
    [
      -8, 238, 160, 141, 236, 203, 315, 110, 367, 212, 417, 166, 508, 256, 624, 328, 773, 259, 917,
      300, 1060, 192, 1215, 110,
    ],
    525,
    night ? "#254655" : "#466c7f",
    night ? "#94abad" : "#f4f3e9",
    1.35,
    38,
  );
  fog(404, 126, 0.84);
  const lake = night
    ? ["#8ba6a6", "#29536a", "#0d2c42"]
    : green
      ? ["#fbe6bf", "#6caaab", "#204e53"]
      : ["#e8eee8", "#95bbc2", "#326376"];
  rect(0, 443, W, H, grad(443, 994, ...lake));
  for (let i = 0; i < 1850; i++) {
    let a = R(0, 1200),
      b = R(445, 1000),
      t = (b - 442) / 558;
    dot(a, b, R(2, 46) * (t + 0.32), R(0.23, 1.4), pick(["#effff978", "#14334621", "#86a8ac47"]));
  }
  for (let i = 0; i < 250; i++) {
    const b = R(460, 960);
    dot(
      sunX - 20 + R(-1, 1) * (0.18 * b - 40),
      b,
      R(1, 27),
      R(0.4, 2.1),
      night ? "#fff1af9f" : "#fff0c08c",
    );
  }
  peaks(
    [-4, 303, 102, 224, 162, 302, 290, 372, 390, 383, 539, 479],
    481,
    night ? "#14394d" : "#385f6a",
    "#c5d6d1",
    1.04,
    19,
  );
  peaks(
    [626, 453, 795, 378, 896, 371, 1126, 235, 1210, 176],
    463,
    night ? "#102e41" : "#36606e",
    "#9db9bd",
    1.18,
    23,
  );
  fog(447, 60, 0.64);
  if (main || motif === "temple" || motif === "sun" || motif === "skiff") {
    rock(1056, 492, 310, 120, 94, "#446674");
    house(1008, 397, main ? 0.69 : 1.06, motif === "sun" ? 2 : 4);
    house(905, 419, 0.46);
    house(1081, 430, 0.57);
    pine(1123, 441, 1.34);
  }
  if (!["fisher", "moon", "gate", "pear", "wine", "rain", "plum"].includes(motif))
    flock(main ? 475 : 250, main ? 94 : 136, main ? 0.69 : 0.94);
  rock(78, 552, 307, 162, 115, "#315967");
  if (main || motif === "market" || motif === "skiff") {
    house(214, 485, 0.58);
    house(126, 490, 0.8);
    house(298, 503, 0.5);
    boat(487, 518, 0.43, true);
    boat(539, 503, 0.22, true);
  }
  if (main) {
    rock(1130, 617, 312, 105, 82, "#284654");
    // Arch bridge and foot traffic.
    curve(
      "M742 579 Q790 587 836 551 Q918 481 1020 572 L1020 590 L956 583 Q877 483 811 587 L742 588Z",
      "#445257",
    );
    curve("M739 578 Q790 585 836 549 Q918 480 1020 570", snow, 7);
    for (let i = 0; i < 16; i++) {
      let k = i / 15,
        x = 802 + k * 170,
        y = 569 - 49 * Math.sin(Math.PI * k);
      path([x, y - 17, x, y + 5], ink, 2);
      if (i < 15) path([x, y - 14, x + 11, y - 14 - 10 * Math.cos(Math.PI * k)], ink, 1.7);
    }
    person(870, 523, 0.6);
    rock(744, 598, 78, 24, 3);
    boat(660, 575, 0.37);
    rock(86, 669, 267, 97, 29);
    house(131, 609, 0.91);
    house(251, 631, 0.68);
    pine(17, 638, 1.95);
    person(234, 649, 0.69);
    person(200, 653, 0.57);
    boat(571, 720, 0.95, false, true);
    rock(1148, 817, 366, 150, 48);
    pine(993, 736, 1.64);
    rect(1038, 678, 32, 70, ink);
    flowers(1008, 765, 0.68, true);
    house(1114, 764, 1.17);
    house(962, 788, 0.67);
    person(882, 797, 1.39);
    path([860, 772, 841, 804], ink, 2);
    for (let i = 0; i < 24; i++) dot(869 + i * 9, 801 + Math.sin(i * 0.5) * 3, 3, 1.3, "#6f8893");
    rock(1210, 1015, 474, 170, 9);
    house(1099, 988, 1.58);
    pine(1188, 970, 1.99);
    rock(90, 1040, 467, 192, 12);
    pine(67, 951, 2.4);
    flowers(-12, 1015, 1.01, false);
    flowers(22, 1094, 1.12, false);
    pine(467, 1049, 1.28);
    pine(533, 1070, 0.99);
    pine(901, 1062, 1.15);
    pine(844, 1064, 0.73);
  } else {
    if (night) rect(0, 0, W, H, "#0a25424a");
    if (motif === "fisher") {
      fog(340, 340, 0.77);
      fog(565, 160, 0.59);
      boat(518, 616, plate ? 0.88 : 1.72, false, true);
    }
    if (["skiff", "ridge", "moon", "sun", "temple", "market"].includes(motif)) {
      boat(plate ? 417 : 552, 637, plate ? 0.9 : 1.48, ["skiff", "ridge"].includes(motif));
      if (motif === "moon" || motif === "temple") {
        for (let j = 0; j < 75; j++)
          dot(sunX + R(-55, 55), R(478, 701), R(1, 37), R(0.7, 2), "#fff3c681");
        if (motif === "temple") flowers(-20, 696, 1.03, false);
      }
      if (motif === "market") {
        rock(1000, 721, 311, 123, 8);
        house(965, 650, 1.05);
        person(836, 685, 1.56);
        person(776, 693, 1.22);
        person(916, 708, 1.29);
      }
    }
    if (motif === "gate") {
      rock(783, 784, 564, 190, 16);
      house(870, 622, plate ? 1.45 : 2.12);
      for (let i = 0; i < 25; i++) dot(280 + i * 10, 740 - i * 3 + R(-3, 3), 4, 2, ink);
      person(550, 665, 2.86);
      path([520, 595, 498, 664], ink, 4);
      pine(1160, 667, 3.4);
      glow(870, 594, 110, "#ffbd623d");
    }
    if (motif === "rain") {
      rock(973, 746, 550, 369, 128);
      for (let i = 0; i < 58; i++) {
        let x = R(657, 725);
        path([x, 479, x - 29, 511, x - 45, 634, x - 61, 657, x - 100, 742], "#f9fffa7d", R(1, 4));
      }
      pine(373, 737, 3.41);
      for (let i = 0; i < 900; i++) {
        let x = R(0, W),
          y = R(0, H);
        path([x, y, x - 4, y + 24], "#d9ffff66", 1.6);
      }
    }
    if (motif === "plum" || motif === "pear") {
      rock(108, 867, 571, 182, 6);
      if (motif === "plum") {
        rect(0, 497, 471, 238, "#dedacc");
        rect(0, 473, 505, 30, ink);
        rect(0, 470, 510, 14, snow);
      } else {
        house(1029, 467, 0.8, 2);
        path([960, 303, 960, 233, 1008, 252, 960, 265], "#b73b20");
      }
      flowers(130, 794, plate ? 1.26 : 1.62, true);
      flowers(170, 865, 1.38, true);
    }
    if (motif === "wine") {
      for (let x of [0, 135, 1049, 1170]) rect(x, 0, 33, 760, "#422d27");
      rect(0, 603, W, 397, grad(610, 760, "#754739", "#372926"));
      wrap(600, 622, plate ? 1 : 1.3, () => {
        dot(0, 0, 352, 35, "#180e09aa");
        dot(-100, -61, 76, 69, "#a63722");
        rect(-180, -98, 160, 25, "#733521");
        dot(-100, -32, 45, 23, "#ff9e33");
        glow(-100, -37, 205, "#ff972790");
        curve("M-170 -101 Q-235 -215 -93 -208 Q-5 -212 -34 -101Z", "#313333");
        curve("M-46 -158 Q-8 -149 14 -193 L31 -185 Q1 -110 -54 -112Z", "#313333");
        curve("M-153 -190 Q-108 -332 -54 -190", ink, 9);
        dot(-101, -208, 43, 8, "#525153");
        dot(-101, -218, 9, 7, "#26282a");
        for (let x of [80, 208]) {
          dot(x, -27, 40, 36, snow);
          dot(x, -39, 43, 18, "#faf7e5");
          dot(x, -39, 35, 12, "#9b9955");
        }
        curve("M20 -210 Q0 -237 20 -274 T13 -358", "#fffbdb99", 3);
      });
    }
    if (motif !== "wine") {
      rock(-57, 1040, 482, 212, 11);
      pine(25, 926, 2.98);
      rock(1174, 1030, 430, 216, 24);
      pine(1108, 905, 2.53);
    }
  }
  // Fine pigment grain is shared with the paper via CSS.
}
