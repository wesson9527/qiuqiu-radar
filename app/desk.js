"use strict";
const $ = (id) => document.getElementById(id),
  chainName = { 56: "BSC", 8453: "Base", 196: "X Layer" },
  slug = { 56: "bsc", 8453: "base", 196: "xlayer" };
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const key = (r) =>
    r.launch && !r.at
      ? "launch-" + asset(r)
      : [
          r.c,
          r.a,
          r.t,
          r.kind.replace(/[^123a-zA-Z]/g, "") || r.n,
          r.goal || 0,
          ["自选地址", "早鸟组", "同题材快打组"].indexOf(r.kind),
          r.usd || 0,
        ].join("-"),
  asset = (r) => r.c + "-" + r.a;
const short = (a) => a.slice(0, 7) + "…" + a.slice(-5),
  usd = (n) =>
    n == null
      ? "—"
      : "$" + n.toLocaleString("en-US", { maximumFractionDigits: 1 });
const time = (t) =>
  new Date((t + 28800) * 1000).toISOString().slice(5, 19).replace("T", " ");
let data,
  mode = "launch",
  raw = false,
  editing = false,
  revision = -1,
  chain = "",
  filter = "",
  selected = "",
  version = -1,
  dirty = false,
  seq = 0,
  stars = new Set();
try {
  stars = new Set(JSON.parse(localStorage.qqFav || "[]"));
} catch {}
function notice(t) {
  $("toast").hidden = false;
  $("toast").textContent = t;
  setTimeout(() => ($("toast").hidden = true), 2400);
}
async function request(body) {
  if (window.qqRequest) return window.qqRequest(body);
  const res = await fetch(
    body ? "/watch" : "/data",
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Radar": "1" },
          body: JSON.stringify(body),
        }
      : { cache: "no-store" },
  );
  if (!res.ok) throw Error(res.status);
  return res.json();
}
function render() {
  if (!data) return;
  const name = $("pool").value,
    cfg = {
      ...(data.watch.pools?.[name] ||
        (name === "自选地址" && !data.watch.pools
          ? data.watch
          : {
              wallets: {},
              count: name === "早鸟组" ? 2 : 3,
              seconds: name === "同题材快打组" ? 300 : 120,
            })),
      version: data.watch.version,
    },
    total = Object.keys(data.watch.wallets).length,
    mine = mode === "watch",
    history = mode === "history",
    has = Object.keys(cfg.wallets).length;
  const ids = Object.keys(slug).filter((c) => !chain || slug[c] === chain);
  const launch = mode === "launch",
    fusion = mode === "join",
    market = mode === "market";
  const decks = launch ? data.launch : data.feeds;
  const fresh = (c) => data.now - (decks[c]?.t || 0) < 90;
  const ok =
    ids.every(fresh) &&
    (!total || ids.every((c) => data.now - (data.checked[c] || 0) < 60));
  $("health").textContent = ok ? "采集正常" : "等待更新";
  $("health").className = ok ? "ok" : "";
  $("times").textContent = ids
    .map(
      (c) =>
        chainName[c] + " " + (fresh(c) ? time(decks[c].t).slice(-8) : "未更新"),
    )
    .join("　");
  const all = ids.flatMap((c) => data.feeds[c]?.rows || []),
    groups = data.groups.filter(
      (g) => ids.includes(g.c) && (!mine || g.kind === name),
    ),
    events = data.events.filter((e) => ids.includes(e.c));
  const pads = ids.flatMap((c) => data.launch[c]?.rows || []),
    joins = data.joins.filter((r) => ids.includes(r.c)),
    pass = all.filter((r) => !r.issues?.length);
  const scanned = ids.reduce((n, c) => n + (data.launch[c]?.scanned || 0), 0);
  const gaps = ids.flatMap((c) =>
    (data.launch[c]?.missing || []).map((stage) => chainName[c] + " " + stage),
  );
  document.querySelector("h1").textContent = document.querySelector(
    '[data-mode="' + mode + '"]',
  ).textContent;
  $("smart").hidden = !market;
  if (!editing && revision !== data.policy.version) {
    for (const k of fields) $(k).value = data.policy[k];
    revision = data.policy.version;
  }
  $("raw").textContent = raw ? "看筛选结果" : "看原始记录";
  $("coverage").textContent = launch
    ? "扫描 " +
      scanned +
      " · 范围内 " +
      pads.length +
      " · 6 小时内 · 市值 ≤ $150K · 流动性 ≥ $3K" +
      (gaps.length ? " · 未更新 " + gaps.join(" / ") : "")
    : market
      ? "OKX 原始 " +
        all.length +
        " · 通过 " +
        pass.length +
        " · 币龄待核 " +
        all.filter((r) => r.issues?.includes("币龄待核")).length
      : fusion
        ? "最近 5 分钟 · 同链同合约 · 量价、聪明钱、地址池至少两类触发"
        : mine
          ? "各组分别计数 · 同一钱包只计一次"
          : "";
  document.querySelector(".keyline").innerHTML = launch
    ? '<span class="lime">● 量价信号</span><span class="blue">● 待核</span><span class="warn">● 风险异动</span><span>○ 观察</span>'
    : fusion
      ? '<span class="lime">● 三源共振</span><span class="blue">● 双源共振</span>'
      : '<span class="lime">● 聪明钱</span><span class="blue">● KOL</span><span class="warn">● 巨鲸</span><span>◎ 地址池</span>';
  document.querySelector(".explain").textContent = launch
    ? "越靠外，估算新增买入笔数越多 · 标签为市值"
    : "越靠外，参与地址越多 · 标签为信号市值";
  $("stats").innerHTML = [
    ["量价信号", pads.filter((r) => r.kind === "量价信号").length],
    ["聪明钱通过", pass.length],
    ["监控地址", total],
    ["多源共振", joins.length],
    [
      "近 30 分钟推送",
      data.push === false
        ? "关闭"
        : events.filter((e) => e.sent && data.now - e.at <= 1800).length,
    ],
  ]
    .map(
      ([s, n], i) =>
        '<div class="stat">' +
        s +
        '<strong class="' +
        (!i ? "lime" : "") +
        '">' +
        n +
        "</strong></div>",
    )
    .join("");
  $("editor").hidden = !mine;
  $("summary").textContent = has
    ? has +
      " 个地址 · " +
      cfg.seconds +
      " 秒内至少 " +
      cfg.count +
      " 个买入" +
      (has < cfg.count ? " · 数量不足，暂无法触发" : "") +
      " · " +
      ids
        .map(
          (c) =>
            chainName[c] +
            (data.now - (data.checked[c] || 0) < 60 ? " 正常" : " 等待更新"),
        )
        .join(" / ")
    : "添加地址后开始监控 BSC、Base 和 X Layer";
  if (!dirty && version !== cfg.version) {
    $("lines").value = Object.entries(cfg.wallets)
      .map(([a, n]) => (a + " " + n).trim())
      .join("\n");
    $("count").value = cfg.count;
    $("seconds").value = cfg.seconds;
    version = cfg.version;
  }
  document.querySelector(".layout").classList.toggle("walletMode", mine);
  document
    .querySelectorAll("[data-mode]")
    .forEach((b) => b.classList.toggle("on", b.dataset.mode === mode));
  document
    .querySelectorAll("[data-chain]")
    .forEach((b) => b.classList.toggle("on", b.dataset.chain === chain));
  $("label").textContent = launch
    ? "新币追踪"
    : fusion
      ? "共振排行"
      : mine
        ? "集中买入"
        : history
          ? "最近 24 小时"
          : mode === "star"
            ? "收藏合约"
            : "链上买入";
  $("radarBox").hidden = history;
  $("filters").innerHTML = (
    launch
      ? ["", "量价信号", "待核", "异动"]
      : fusion
        ? ["", "2 源", "3 源"]
        : mine
          ? ["", "已达标"]
          : history
            ? ["", "已发送", "未发送"]
            : ["", "聪明钱", "KOL", "巨鲸"]
  )
    .map(
      (f) =>
        '<button data-filter="' +
        f +
        '" class="' +
        (filter === f ? "on" : "") +
        '">' +
        (f || "全部") +
        "</button>",
    )
    .join("");
  const q = $("search").value.trim().toLowerCase(),
    sort = $("sort").value;
  const rank = (r) =>
    r.level ||
    {
      量价信号: 6,
      量价待核: 5,
      异动观察: 4,
      异动待核: 3,
      风险异动: 2,
      观察中: 1,
    }[r.kind] ||
    0;
  let rows = (
    launch
      ? pads
      : fusion
        ? joins
        : mine
          ? groups
          : history
            ? events
            : mode === "star"
              ? [...pads, ...all]
              : raw
                ? all
                : pass
  )
    .filter(
      (r) =>
        (mode !== "star" || stars.has(asset(r))) &&
        (r.s + " " + r.a).toLowerCase().includes(q) &&
        (!filter ||
          (mine
            ? r.n >= r.goal
            : history
              ? !!r.sent === (filter === "已发送")
              : r.kind.includes(filter))),
    )
    .sort(
      (a, b) =>
        ((launch || fusion) && sort === "t"
          ? rank(b) - rank(a) || (launch ? b.n - a.n : 0)
          : 0) ||
        (b[sort] || 0) - (a[sort] || 0) ||
        b.t - a.t,
    );
  const r = rows.find((x) => key(x) === selected) || rows[0];
  if (!history) drawRadar(rows, r);
  $("list").innerHTML =
    rows
      .map(
        (x) =>
          '<button class="line token ' +
          (history ? "event " : "") +
          (x === r ? "chosen" : "") +
          '" data-key="' +
          key(x) +
          '"><span>' +
          logo(x) +
          '<i class="' +
          slug[x.c] +
          '"></i>' +
          esc(x.s) +
          "<small>" +
          chainName[x.c] +
          " · " +
          time(x.t).slice(0, 11) +
          "</small></span><span>" +
          x.n +
          (x.launch ? " 笔买入<small>" : " 地址<small>") +
          x.kind +
          '</small></span><span class="lime">' +
          capK(x.cap) +
          "<small>" +
          (history
            ? x.sent === null
              ? "待发送"
              : x.sent
                ? "已发送"
                : "未发送"
            : x.goal
              ? x.n + " / " + x.goal
              : x.fusion
                ? "共振"
                : usd(x.usd)) +
          "</small></span></button>",
      )
      .join("") ||
    '<div class="empty">' +
      (mine
        ? has
          ? "窗口内尚无买入"
          : "请先添加监控地址"
        : history
          ? "暂时没有提醒记录"
          : "没有匹配的信号") +
      "</div>";
  if (!r) {
    $("detail").innerHTML = fusion
      ? "尚无共振。只有通过筛选的独立来源才计入。"
      : market
        ? "可查看原始记录，核对未通过的条件。"
        : mine
          ? "同链同合约按钱包去重，单个地址多次买入只算一次。"
          : "选择信号查看合约与参与地址";
    return;
  }
  $("detail").innerHTML =
    '<div class="split"><h2>' +
    logo(r) +
    esc(r.s) +
    '</h2><button class="pill alt" id="fav">' +
    (stars.has(asset(r)) ? "★ 已收藏" : "☆ 收藏") +
    '</button></div><p><i class="' +
    slug[r.c] +
    '"></i>' +
    chainName[r.c] +
    "　·　" +
    time(r.t) +
    ' 北京时间</p><div class="split"><code>' +
    short(r.a) +
    '</code><button class="pill" data-copy="' +
    r.a +
    '">复制 CA</button></div><div class="duo"><div><small>信号市值</small><b class="lime quote">' +
    capK(r.cap) +
    "</b></div><div><small>" +
    (r.launch
      ? "估算新增成交额"
      : r.fusion
        ? "独立来源"
        : r.goal
          ? "触发进度"
          : "聚合买入额") +
    "</small><b>" +
    (r.fusion ? r.level + " / 3" : r.goal ? r.n + " / " + r.goal : usd(r.usd)) +
    '</b></div></div><div class="split"><strong>' +
    r.kind +
    " · " +
    r.n +
    (r.launch ? " 笔买入</strong><small>" : " 个地址</strong><small>") +
    (r.goal
      ? r.seconds + " 秒窗口"
      : r.sold == null
        ? ""
        : "已卖出 " + Number(r.sold).toFixed(1) + "%") +
    "</small></div><p>" +
    (r.launch
      ? launchInfo(r)
      : r.fusion
        ? r.evidence.map((e) => esc(e.kind) + " · " + time(e.t)).join("<br>")
        : r.goal
          ? "名单内独立买家，按成交时间统计。"
          : "OKX · " +
            (r.born
              ? "触发币龄 " + ((r.t - r.born) / 3600).toFixed(1) + " 小时"
              : "币龄待核") +
            " · " +
            (r.issues?.length
              ? "未通过 " + esc(r.issues.join("、"))
              : "通过筛选")) +
    (r.wallets.length ? "<br>点击地址复制。</p>" : "</p>") +
    r.wallets
      .map(
        (a) =>
          '<button class="wallet" data-copy="' +
          a +
          '">' +
          esc(data.watch.wallets[a] || "") +
          " " +
          a +
          "</button>",
      )
      .join("");
  $("fav").onclick = () => {
    const k = asset(r);
    if (stars.has(k)) stars.delete(k);
    else stars.add(k);
    try {
      localStorage.qqFav = JSON.stringify([...stars]);
    } catch {
      notice("仅本次打开有效");
    }
    render();
  };
}
document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const d = b.dataset;
  if (d.copy) {
    try {
      await navigator.clipboard.writeText(d.copy);
      notice("已复制");
    } catch {
      b.textContent = d.copy;
    }
    return;
  }
  if ("mode" in d) {
    mode = d.mode;
    filter = "";
    selected = "";
    document.querySelector(".layout").classList.remove("selected");
  } else if ("chain" in d) {
    chain = d.chain;
    selected = "";
  } else if ("filter" in d) filter = d.filter;
  else if (d.key) {
    selected = d.key;
    document.querySelector(".layout").classList.add("selected");
  } else return;
  render();
  if (d.key && innerWidth < 940)
    $("detail").scrollIntoView({ behavior: "smooth" });
});
$("rules").oninput = () => (dirty = true);
$("rules").onsubmit = async (e) => {
  e.preventDefault();
  const btn = e.target.querySelector("button");
  btn.disabled = true;
  try {
    const res = await request({
      version,
      pool: $("pool").value,
      lines: $("lines").value,
      count: +$("count").value,
      seconds: +$("seconds").value,
    });
    if (!res.ok) throw Error();
    dirty = false;
    $("result").textContent = "已保存，开始新一轮统计";
    await load();
  } catch {
    $("result").textContent =
      "保存失败，请检查地址格式、重复项与连接。如已在别处修改，请刷新后重试。";
  } finally {
    btn.disabled = false;
  }
};
async function load() {
  const id = ++seq;
  try {
    const d = await request();
    if (id !== seq) return;
    if (!d.watch) throw Error();
    if (
      !data &&
      d.watch.pools?.["早鸟组"] &&
      !Object.keys(d.watch.pools["自选地址"].wallets).length
    )
      $("pool").value = "早鸟组";
    for (const r of [
      ...Object.values(d.feeds).flatMap((f) => f.rows),
      ...Object.values(d.launch).flatMap((f) => f.rows),
      ...d.joins,
      ...d.groups,
      ...d.events,
    ])
      r.icon = d.icons?.[asset(r)] || "";
    data = d;
    render();
  } catch {
    $("health").className = "";
    $("health").textContent = "离线 · 数据可能已过期";
  }
}
$("search").oninput = render;
$("sort").onchange = render;
$("refresh").onclick = load;
function launchInfo(r) {
  const d = r.delta;
  return (
    esc(r.pad) +
    " · " +
    Math.floor((r.t - r.born) / 60) +
    " 分钟 · 流动性 " +
    usd(r.liq) +
    "<br>" +
    (d
      ? d.dt +
        " 秒 · 涨跌 " +
        d.pct.toFixed(1) +
        "% · 低点反弹 " +
        d.bounce.toFixed(1) +
        "%<br>估算买入 " +
        d.b +
        " 笔 · 卖出 " +
        d.s +
        " 笔"
      : "等待有效的相邻采样") +
    "<br>按 OKX 滚动 1 小时数据估算。<br>" +
    (r.fail.length
      ? '<span class="warn">拦截 · ' + esc(r.fail.join("、")) + "</span><br>"
      : "") +
    (r.missing.length ? "待核 · " + esc(r.missing.join("、")) + "<br>" : "") +
    (r.post
      ? '<a class="lime" target="_blank" rel="noopener noreferrer" href="https://x.com/' +
        esc(r.post) +
        '">' +
        (r.first ? "样本内首发" : "同帖跟随") +
        " · 查看原帖 ↗</a><br>" +
        esc(r.excerpt)
      : "")
  );
}
const fields = ["cap", "age", "amount", "buyers", "sold"];
$("raw").onclick = () => {
  raw = !raw;
  filter = "";
  selected = "";
  render();
};
$("policy").oninput = () => (editing = true);
$("policy").onsubmit = async (e) => {
  e.preventDefault();
  try {
    const policy = Object.fromEntries(fields.map((k) => [k, +$(k).value]));
    policy.version = revision;
    if (!(await request({ policy })).ok) throw Error();
    editing = false;
    $("saved").textContent = "已同步服务器";
    await load();
  } catch {
    $("saved").textContent = "保存失败，请刷新并检查其他窗口的修改";
  }
};
function begin() {
  load();
  setInterval(() => {
    if (!document.hidden) load();
  }, 12000);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) load();
  });
}
if (window.qqReady) window.qqReady.then(begin);
else begin();

function logo(r) {
  return r.icon && /^[a-zA-Z0-9+/=]+$/.test(r.icon)
    ? '<img class="coin" src="data:image/webp;base64,' + r.icon + '" alt="">'
    : "";
}
$("pool").onchange = () => {
  dirty = false;
  version = -1;
  selected = "";
  $("result").textContent = "";
  render();
};
$("rules").addEventListener("input", () => {
  $("pool").disabled = true;
});
$("rules").addEventListener("submit", () => {
  $("pool").disabled = false;
});
if (window.qqReady) $("wide").textContent = "网页版 ↗";
$("wide").onclick = async () => {
  try {
    if (window.qqOpen) await window.qqOpen();
    else if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch {
    notice("请在浏览器打开 http://127.0.0.1:18766/");
  }
};
