"use strict";
const capK = (v) =>
  !v ? "—" : v > 0 && v < 50 ? "<$0.1K" : "$" + Math.round(v / 100) / 10 + "K";
const pulseLayer = document.getElementById("contacts"),
  field = document.getElementById("field");
let lastScope,
  scopeWidth = 0;
function drawRadar(rows, sel) {
  lastScope = [rows, sel];
  const W = field.clientWidth,
    H = field.clientHeight,
    mobile = W < 500;
  if (!W) return;
  scopeWidth = W;
  const left = W / 2,
    mid = H / 2,
    rx = left - (mobile ? 14 : 34),
    ry = mid - (mobile ? 25 : 33);
  const curve = (x, y, r) =>
    '<ellipse cx="' +
    x +
    '" cy="' +
    y +
    '" rx="' +
    rx * r +
    '" ry="' +
    ry * r +
    '"/>';
  const ray = (a, r, s, cls) =>
    '<line class="' +
    cls +
    '" x1="' +
    (left + rx * Math.cos(a) * r) +
    '" y1="' +
    (mid + ry * Math.sin(a) * r) +
    '" x2="' +
    (left + rx * Math.cos(a) * s) +
    '" y2="' +
    (mid + ry * Math.sin(a) * s) +
    '"/>';
  let rings =
    '<g class="orbit">' +
    [0.15, 0.32, 0.49, 0.66, 0.83, 1].map((n) => curve(left, mid, n)).join("") +
    '</g><g class="threshold">' +
    curve(left, mid, 0.66) +
    "</g>";
  for (let i = 0; i < 180; i++) {
    const a = (Math.PI * i) / 90;
    if (i % 15 === 0) rings += ray(a, 0.08, 1, "spoke");
    rings += ray(a, i % 5 ? 0.986 : 0.958, 1, i % 5 ? "tick" : "tick long");
  }
  for (const [r, label] of [
    [0.32, "3"],
    [0.66, "5"],
    [1, "10+"],
  ])
    rings +=
      '<text x="' +
      (left + 5) +
      '" y="' +
      (mid - ry * r - 5) +
      '">' +
      label +
      "</text>";
  document.getElementById("gridlines").innerHTML = rings;
  const candidates = [...new Set([sel, ...rows])]
    .filter(Boolean)
    .slice(0, mobile ? 6 : 11);
  const taken = [],
    items = [];
  for (const r of candidates) {
    const gain = r.n,
      radius =
        gain <= 3
          ? 0.16 + (0.16 * gain) / 3
          : gain <= 5
            ? 0.32 + 0.17 * (gain - 3)
            : 0.66 + 0.28 * Math.min(1, (gain - 5) / 5);
    const phase = (parseInt(r.a.slice(2, 7), 16) / 1048576) * Math.PI * 2;
    const v = r.usd || 0,
      sz = (mobile ? 24 : 30) + Math.min(15, Math.log10(v + 1) * 4),
      big = r === sel;
    const risk = !!r.why,
      hot = true;
    const name = [...(r.s || r.name || "—")].slice(0, mobile ? 8 : 9).join("");
    const label = esc(name) + " <em>" + capK(r.cap) + "</em>";
    const width = Math.min(
      mobile ? 148 : 164,
      65 +
        Array.from(name).reduce(
          (n, c) => n + (c.charCodeAt(0) > 128 ? 12 : 7),
          0,
        ),
    );
    let best,
      penalty = Infinity;
    for (let i = 0; i < 144; i++) {
      const a = phase + ((i % 48) * Math.PI) / 24,
        rad = Math.min(
          gain <= 3 ? 0.316 : gain <= 5 ? 0.655 : 0.955,
          radius + Math.floor(i / 48) * 0.05,
        );
      const x = left + Math.cos(a) * rx * rad,
        y = mid + Math.sin(a) * ry * rad;
      for (const side of [1, -1]) {
        const cy = y + side * (sz / 2 + 16),
          box = [
            x - width / 2,
            Math.min(y - sz / 2, cy - 12),
            x + width / 2,
            Math.max(y + sz / 2, cy + 12),
          ];
        if (box[0] < 3 || box[1] < 4 || box[2] > W - 3 || box[3] > H - 4)
          continue;
        let p = i * 0.3 + (side < 0 ? 1 : 0);
        for (const b of taken.concat([
          [left - 17, mid - 17, left + 17, mid + 17],
          [left, mid - ry * 0.66 - 20, left + 35, mid - ry * 0.66],
        ])) {
          const dx = Math.min(box[2], b[2]) - Math.max(box[0], b[0]),
            dy = Math.min(box[3], b[3]) - Math.max(box[1], b[1]);
          if (dx > -9 && dy > -10) p += 100 + (dx + 6) * (dy + 7);
        }
        if (p < penalty) {
          penalty = p;
          best = { x, y, box, side };
        }
      }
    }
    if (!best || penalty >= 100) continue;
    const { x, y, box, side } = best;
    taken.push(box);
    const color = r.fusion
      ? r.level === 3
        ? "#bdff39"
        : "#68cdff"
      : r.launch
        ? r.kind === "量价信号"
          ? "#bdff39"
          : r.kind.includes("待核")
            ? "#68cdff"
            : r.kind === "风险异动"
              ? "#ffb768"
              : "#adb7b2"
        : r.goal
          ? "#eee"
          : r.kind.includes("聪明钱")
            ? "#bdff39"
            : r.kind.includes("KOL")
              ? "#68cdff"
              : "#ffb768";
    const ico =
      r.icon && /^[a-zA-Z0-9+/=]+$/.test(r.icon)
        ? '<img src="data:image/webp;base64,' + r.icon + '" alt="">'
        : "";
    const text =
      esc(r.s) +
      " · " +
      chainName[r.c] +
      " · " +
      capK(r.cap) +
      " · " +
      r.n +
      (r.launch ? " 笔买入" : " 个地址");
    items.push(
      '<button style="--x:' +
        x +
        "px;--y:" +
        y +
        "px;--sz:" +
        sz +
        "px;--tone:" +
        color +
        ";--halo:" +
        (sz * 1.55 + Math.log10(v + 1) * 10) +
        'px" data-key="' +
        key(r) +
        '" class="contact ' +
        (big ? "selected " : "") +
        (hot ? "hot " : "") +
        (risk ? "risk " : "") +
        (side < 0 ? "above" : "") +
        '" aria-label="' +
        text +
        '" title="' +
        text +
        '"><span class="beacon"><b>' +
        esc([...name][0]) +
        "</b>" +
        ico +
        '<i class="' +
        slug[r.c] +
        '"></i></span><span class="caption">' +
        label +
        "</span></button>",
    );
  }
  pulseLayer.innerHTML =
    items.join("") || '<div class="waiting">等待匹配的行情</div>';
  document.getElementById("dotsN").textContent =
    "雷达显示 " + items.length + " / " + rows.length + " 条信号";
}
new ResizeObserver(() => {
  if (lastScope && field.clientWidth && field.clientWidth !== scopeWidth)
    drawRadar(...lastScope);
}).observe(field);
document.getElementById("pause").onclick = (e) => {
  const paused = field.classList.toggle("paused");
  e.currentTarget.textContent = paused ? "▷ 继续动画" : "Ⅱ 暂停动画";
};
