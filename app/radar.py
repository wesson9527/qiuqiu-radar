import strategy as st
import logos
from source import CHAINS, signals, buys
import threading, time, json, html, os, re, urllib.request, math
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def now():
    return int(time.time())


start = now()
file = Path(os.getenv("STATE_DIRECTORY", ".")) / "state.json"
lock = threading.RLock()
state = (
    json.loads(file.read_text())
    if file.exists()
    else dict(
        watch=dict(version=0, wallets={}, seconds=120, count=3, since=start),
        feeds={},
        checked={},
        events=[],
        trades=[],
    )
)


state.setdefault("policy", dict(st.DEFAULT))
state.setdefault("evidence", [])
state.setdefault("first", {})
launch = {}
samples = {}
meta = {}
checks = {}
posts = {}


def save():
    tmp = file.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, allow_nan=False))
    tmp.replace(file)


def address(a):
    return bool(re.fullmatch("0x[a-fA-F0-9]{40}", a))


def number(n):
    v = float(n or 0)
    return v if math.isfinite(v) else 0


def pools(cfg):
    return cfg.get("pools") or {
        "自选地址": {k: cfg[k] for k in ("wallets", "count", "seconds", "since")}
    }


def configure(body):
    if "policy" in body:
        p = body["policy"]
        limits = dict(
            cap=(1, 1000000),
            age=(0, 87600),
            amount=(0, 10000000),
            buyers=(1, 1000),
            sold=(0, 100),
        )
        if any(
            type(p[k]) != int or not lo <= p[k] <= hi for k, (lo, hi) in limits.items()
        ):
            raise ValueError()
        with lock:
            if p["version"] != state["policy"]["version"]:
                raise RuntimeError()
            state["policy"] = dict({k: p[k] for k in limits}, version=p["version"] + 1)
            state["evidence"] = [
                r for r in state["evidence"] if r.get("launch") or r.get("goal")
            ]
            classify(False)
            save()
        return
    name_id = body.get("pool", "自选地址")
    if name_id not in ("自选地址", "早鸟组", "同题材快打组"):
        raise ValueError()
    wallets = {}
    for line in body["lines"].splitlines():
        if not line.strip():
            continue
        a, *name = line.strip().split(None, 1)
        a = a.lower()
        if not address(a) or a in wallets or len("".join(name)) > 32:
            raise ValueError()
        wallets[a] = "".join(name)
    n, sec = int(body["count"]), int(body["seconds"])
    if not 2 <= n <= 20 or not 30 <= sec <= 900 or len(wallets) > 20:
        raise ValueError()
    with lock:
        old = state["watch"]
        if old["version"] != body["version"]:
            raise RuntimeError()
        updated = {
            **pools(old),
            name_id: dict(wallets=wallets, count=n, seconds=sec, since=now() + 1),
        }
        union = {
            a: name for pool in updated.values() for a, name in pool["wallets"].items()
        }
        if len(union) > 20:
            raise ValueError()
        state.update(
            watch=dict(
                version=old["version"] + 1,
                pools=updated,
                wallets=union,
                since=min(x["since"] for x in updated.values()),
                seconds=updated["自选地址"]["seconds"],
                count=updated["自选地址"]["count"],
            ),
            checked={},
            trades=[r for r in state["trades"] if r["w"] in union],
        )
        save()


def normalize(c, x):
    tok = x["token"]
    return dict(
        c=c,
        logo=tok.get("logo", ""),
        a=tok["tokenAddress"].lower(),
        s=str(tok.get("symbol") or "?")[:42],
        t=int(x["timestamp"]) // 1000,
        cap=number(tok.get("marketCapUsd")),
        n=int(x["triggerWalletCount"]),
        usd=number(x.get("amountUsd")),
        kind=" / ".join(
            {"1": "聪明钱", "2": "KOL", "3": "巨鲸"}.get(i.strip(), "其他")
            for i in str(x["walletType"]).split(",")
        ),
        sold=x.get("soldRatioPercent"),
        wallets=[
            w.lower()
            for w in (x.get("triggerWalletAddress") or "").split(",")
            if address(w)
        ][:100],
    )


def group(trades, cfg, t):
    if "pools" in cfg:
        return [
            dict(g, kind=name, pool=name)
            for name, p in pools(cfg).items()
            for g in group(trades, p, t)
        ]
    groups = {}
    for r in sorted(trades, key=lambda r: r["t"], reverse=True):
        if (
            not max(cfg["since"], t - cfg["seconds"]) <= r["t"] <= t
            or r["w"] not in cfg["wallets"]
        ):
            continue
        g = groups.setdefault(
            (r["c"], r["a"]),
            dict(
                c=r["c"],
                a=r["a"],
                s=r["s"],
                cap=r["cap"],
                t=r["t"],
                wallets=[],
                n=0,
                kind="自选地址",
                seconds=cfg["seconds"],
                goal=cfg["count"],
            ),
        )
        if r["w"] not in g["wallets"]:
            g["wallets"].append(r["w"])
            g["n"] += 1
    return list(groups.values())


def record(r):
    t = now()
    if r["t"] < start:
        return
    if not 0 <= t - r["t"] <= 300:
        return
    src = r.get("pool", "平台")
    state["evidence"] = [
        e
        for e in state["evidence"]
        if t - e["t"] <= 300
        and (e["c"], e["a"], e.get("pool", "平台")) != (r["c"], r["a"], src)
    ]
    state["evidence"].append(r)
    joins = st.combine(state["evidence"], t)
    hit = next((x for x in joins if x["c"] == r["c"] and x["a"] == r["a"]), None)
    if hit:
        register(hit)
    else:
        register(r)


def classify(push=True):
    for c, f in state["feeds"].items():
        for r in sorted(f["rows"], key=lambda r: r["t"]):
            r["born"] = meta.get((c, r["a"]), {}).get("born") or r.get("born") or 0
            r["issues"] = st.smart(r, state["policy"])
            if (
                not r["issues"]
                and push
                and not r.get("handled")
                and start <= r["t"] <= now()
            ):
                r["handled"] = True
                record(r)


def register(r):
    if os.getenv("PUSH") != "1":
        return
    t = now()
    if r["t"] < max(start, t - 180) or r["t"] > t + 10:
        return
    if any(
        e["c"] == r["c"]
        and e["a"] == r["a"]
        and e.get("pool", "自选地址" if "goal" in e else "")
        == r.get("pool", "自选地址" if "goal" in r else "")
        and t - e["at"] < 1800
        for e in state["events"]
    ):
        return
    state["events"].insert(0, dict(r, at=t, sent=None))


def deliver(e):
    title = (
        e["kind"] + " · " + str(e["seconds"]) + " 秒集中买入"
        if "goal" in e
        else "OKX · " + e["kind"]
    )
    amount = " · $" + format(e["usd"], ",.0f") if "usd" in e else ""
    cap = (
        "$" + str(round(e["cap"] / 1000, 1)).removesuffix(".0") + "K"
        if e["cap"]
        else "未知"
    )
    msg = f"<b>{html.escape(e['s'])} · {CHAINS[e['c']]}</b>　市值 {cap}\n{title} · {e['n']} 个地址{amount}\n<code>{e['a']}</code>"
    if e.get("launch"):
        msg = f"<b>{html.escape(e['s'])} · {CHAINS[e['c']]}</b>　市值 {cap}\n发射台 · {e['kind']} · 估算新增买入 {e['n']} 笔{amount}\n<code>{e['a']}</code>"
        msg += "\n" + html.escape(
            " · ".join(e["fail"] + e["missing"]) or "原帖匹配 · 样本内首发"
        )
    elif e.get("fusion"):
        msg = (
            f"<b>{html.escape(e['s'])} · {CHAINS[e['c']]}</b>　市值 {cap}\n★ {e['kind']} · 5 分钟内\n"
            + " + ".join(x["kind"] for x in e["evidence"])
            + "\n<code>"
            + e["a"]
            + "</code>"
        )
    if "goal" in e:
        msg += "\n" + "、".join(
            html.escape(state["watch"]["wallets"].get(a) or a[:8]) for a in e["wallets"]
        )
    payload = dict(
        chat_id=os.environ["TG_CHAT_ID"],
        text=msg,
        parse_mode="HTML",
        disable_web_page_preview=True,
        reply_markup={
            "inline_keyboard": [[{"text": "复制 CA", "copy_text": {"text": e["a"]}}]]
        },
    )
    req = urllib.request.Request(
        "https://api.telegram.org/bot" + os.environ["TG_BOT_TOKEN"] + "/sendMessage",
        json.dumps(payload).encode(),
        {"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=9) as f:
        return bool(json.load(f)["ok"])


def sender():
    while True:
        time.sleep(1)
        with lock:
            e = next((e for e in reversed(state["events"]) if e["sent"] is None), None)
            if not e:
                continue
            e["sent"] = False
            save()
        try:
            sent = now() - e["t"] <= 180 and deliver(e)
        except Exception:
            sent = False
        with lock:
            e["sent"] = sent
            save()


def scan(c, cfg):
    raw = buys(c, list(cfg["wallets"]))["trades"]
    with lock:
        if cfg != state["watch"]:
            return
        t = now()
        seen = {
            (r["c"], r["tx"], r["w"], r["a"]): r
            for r in state["trades"]
            if r["t"] >= t - 1800
        }
        for x in raw:
            if str(x["chainIndex"]) != c or str(x["tradeType"]) != "1":
                continue
            w = x["walletAddress"].lower()
            a = x["tokenContractAddress"].lower()
            ts = int(x["tradeTime"]) // 1000
            if (
                w not in cfg["wallets"]
                or not address(a)
                or not x["txHash"]
                or not max(cfg["since"], t - 1800) <= ts <= t
            ):
                continue
            k = (c, x["txHash"], w, a)
            if k in seen:
                continue
            seen[k] = dict(
                c=c,
                tx=k[1],
                w=w,
                a=a,
                t=ts,
                s=str(x.get("tokenSymbol") or "?")[:42],
                cap=number(x.get("marketCap")),
            )
        state["trades"] = sorted(seen.values(), key=lambda r: -r["t"])
        for g in group(state["trades"], cfg, t):
            if g["c"] == c and g["n"] >= g["goal"]:
                record(g)
        state["checked"][c] = t
        save()


def poll():
    due = {}
    while True:
        for c in CHAINS:
            cfg = state["watch"]
            for custom in (True, False):
                if custom and not cfg["wallets"]:
                    continue
                k = (c, custom)
                if time.time() < due.get(k, 0):
                    continue
                due[k] = time.time() + (15 if custom else 30)
                try:
                    if custom:
                        scan(c, cfg)
                    else:
                        rows = [
                            normalize(c, x)
                            for x in signals(c)
                            if str(x["chainIndex"]) == c
                            and address(x["token"]["tokenAddress"])
                        ]
                        with lock:
                            old = {
                                (x["t"], x["a"], x["kind"]): x
                                for x in state["feeds"].get(c, {}).get("rows", [])
                            }
                            for r in rows:
                                before = old.get((r["t"], r["a"], r["kind"]), {})
                                r.update(
                                    handled=before.get("handled", False),
                                    born=before.get("born", 0),
                                )
                            state["feeds"][c] = dict(t=now(), rows=rows)
                            classify()
                            state["events"] = [
                                e for e in state["events"] if now() - e["at"] < 86400
                            ]
                            save()
                except Exception as e:
                    print(c, custom, type(e).__name__, flush=True)
                time.sleep(1.05)
        time.sleep(0.5)


def launch_loop():
    while True:
        begin = now()
        for c in CHAINS:
            try:
                found, quotes, miss = st.launches(c)
                t = now()
                with lock:
                    first = state["first"]
                    for a, x in found.items():
                        born = int(x["createdTimestamp"]) // 1000
                        meta.setdefault((c, a), {})["born"] = born
                        post = st.postid(x)
                        if post:
                            k = c + ":" + post.split("/")[-1]
                            first[k] = min(first.get(k, [born, a]), [born, a])
                    state["first"] = {
                        k: v for k, v in first.items() if t - v[0] < 86400
                    }
                    rows = []
                    for a, x in found.items():
                        post = st.postid(x)
                        key = (c, a)
                        try:
                            r, snap = st.evaluate(
                                c,
                                a,
                                x,
                                quotes.get(a, {}),
                                t,
                                samples.get(key),
                                bool(
                                    post
                                    and first[c + ":" + post.split("/")[-1]][1] == a
                                ),
                                meta[key]
                                if t - meta[key].get("checked", 0) < 600
                                else {},
                                checks.get(key, ({}, 0))[0]
                                if t - checks.get(key, ({}, 0))[1] < 300
                                else {},
                                posts.get(post, ("", 0))[0],
                            )
                        except (ValueError, KeyError, TypeError):
                            continue
                        if r:
                            samples[key] = snap
                            rows.append(r)
                            if r["kind"] == "量价信号":
                                record(r)
                            elif r["kind"] in ("异动观察", "风险异动", "异动待核"):
                                register(dict(r, pool="异动"))
                    for k in list(samples):
                        if t - samples[k]["t"] >= 90:
                            del samples[k]
                    launch[c] = dict(
                        t=t,
                        rows=rows,
                        scanned=len(found),
                        quoted=len(quotes),
                        missing=miss,
                    )
                    classify()
                    save()
            except Exception as e:
                print("launch", c, type(e).__name__, flush=True)
        time.sleep(max(2, 25 - (now() - begin)))


def enrich():
    while True:
        time.sleep(3)
        t = now()
        with lock:
            candidates = [r for f in launch.values() for r in f["rows"]]
            signals = [
                r
                for f in state["feeds"].values()
                for r in f["rows"]
                if not r.get("born") and not st.smart(r, dict(state["policy"], age=0))
            ]
            targets = sorted(signals, key=lambda r: -r["t"]) + sorted(
                candidates,
                key=lambda r: (bool(r["fail"]), not r["post"], -r["n"], -r["usd"]),
            )
            target = next(
                (
                    (r["c"], r["a"])
                    for r in targets
                    if t - meta.get((r["c"], r["a"]), {}).get("checked", 0) > 500
                ),
                None,
            )
            for k in list(meta):
                if t - max(meta[k].get("born", 0), meta[k].get("checked", 0)) > 86400:
                    del meta[k]
        if target:
            try:
                info = st.advanced(*target)
            except Exception:
                info = {}
            with lock:
                info = {k: v for k, v in info.items() if v}
                meta.setdefault(target, {}).update(
                    **info, checked=now() if info else t - 450
                )
                classify()


def audit():
    while True:
        time.sleep(2)
        t = now()
        with lock:
            rows = [
                r
                for f in launch.values()
                for r in f["rows"]
                if not r["fail"] and r["post"]
            ]
        for r in sorted(rows, key=lambda r: (-r["n"], -r["usd"])):
            post = r["post"]
            key = (r["c"], r["a"])
            if t - posts.get(post, ("", 0))[1] > 600:
                try:
                    text = st.posttext(post)
                except Exception:
                    text = ""
                posts[post] = (text, t if text else t - 480)
            if t - checks.get(key, ({}, 0))[1] > 240:
                try:
                    tax = st.security(*key)
                except Exception:
                    tax = {}
                checks[key] = (tax, t)
                break
        for cache in (checks, posts):
            for k in list(cache):
                if t - cache[k][1] > 3600:
                    del cache[k]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def valid(self):
        host = self.headers.get("Host", "")
        return (
            re.fullmatch(r"(127\.0\.0\.1|localhost):(8766|8767|18766)", host)
            and self.headers.get("Origin", "http://" + host) == "http://" + host
        )

    def send(self, d, m="application/json"):
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", m + "; charset=utf-8")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Length", str(len(d)))
        self.end_headers()
        self.wfile.write(d)

    def do_GET(self):
        if not self.valid():
            return self.send_error(403)
        if self.path == "/data":
            with lock:
                t = now()
                data = dict(
                    {k: v for k, v in state.items() if k not in ("first", "evidence")},
                    now=t,
                    launch=launch,
                    joins=st.combine(state["evidence"], t),
                    groups=group(state["trades"], state["watch"], t),
                    trades=state["trades"][:60],
                    events=[e for e in state["events"] if t - e["at"] < 86400][:100],
                    push=os.getenv("PUSH") == "1",
                )
                icons = {}
                for c, f in list(data["feeds"].items()) + list(launch.items()):
                    for r in f["rows"]:
                        logo = logos.lookup(r.get("logo"))
                        if logo:
                            icons[c + "-" + r["a"]] = logo
                data["icons"] = icons
                payload = json.dumps(data, ensure_ascii=False).encode()
            return self.send(payload)
        m = {
            "/": "text/html",
            "/desk.css": "text/css",
            "/desk.js": "text/javascript",
            "/scope.js": "text/javascript",
            "/mark.svg": "image/svg+xml",
        }
        if self.path not in m:
            return self.send_error(404)
        self.send(Path(self.path[1:] or "desk.html").read_bytes(), m[self.path])

    def do_POST(self):
        if (
            not self.valid()
            or self.path != "/watch"
            or self.headers.get("X-Radar") != "1"
        ):
            return self.send_error(403)
        try:
            n = int(self.headers["Content-Length"])
            if not 0 < n <= 12000:
                raise ValueError()
            configure(json.loads(self.rfile.read(n)))
        except RuntimeError:
            return self.send_error(409)
        except Exception:
            return self.send_error(400)
        self.send(b'{"ok":true}')


if __name__ == "__main__":
    logos.start()
    server = ThreadingHTTPServer(("127.0.0.1", int(os.getenv("PORT", "8766"))), Handler)
    for job in (poll, launch_loop, enrich, audit):
        threading.Thread(target=job, daemon=True).start()
    if os.getenv("PUSH") == "1":
        threading.Thread(target=sender, daemon=True).start()
    server.serve_forever()
