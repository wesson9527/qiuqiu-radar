"""Onchain OS launch candidates and time-bounded signal joins."""

import json, math, re, time, urllib.request, html
from source import request

PADS = {
    "56": {
        "135086": "Four.Meme",
        "129826": "Flap",
        "142127": "Flap Tax",
        "141983": "Flap PoolLaunch",
    },
    "8453": {"134522": "Bankr", "130981": "Clanker", "135007": "Flaunch"},
}
XL = {
    "137823": "Dyor.fun",
    "141193": "Dyor V2",
    "141146": "Dyor V3",
    "129826": "Flap",
    "142127": "Flap Tax",
    "138002": "OK.MEME",
    "130981": "Clanker",
    "141222": "XLaunch",
    "142635": "XLaunch V2",
}
DEFAULT = dict(cap=150, age=24, amount=300, buyers=2, sold=60, version=0)


def num(v):
    try:
        x = float(v)
        return x if math.isfinite(x) and x >= 0 else None
    except (ValueError, TypeError):
        return None


def smart(r, p):
    issues = []
    if not 0 < r["cap"] <= p["cap"] * 1000:
        issues.append("市值")
    if r["usd"] < p["amount"]:
        issues.append("买入额")
    if r["n"] < p["buyers"]:
        issues.append("地址数")
    s = num(r.get("sold"))
    if s is None or s > p["sold"]:
        issues.append("卖出比例")
    if p["age"]:
        if not r.get("born"):
            issues.append("币龄待核")
        elif not 0 <= r["t"] - r["born"] <= 3600 * p["age"]:
            issues.append("币龄")
    return issues


def advanced(c, a):
    d = request(
        "/api/v6/dex/market/token/advanced-info?chainIndex="
        + c
        + "&tokenContractAddress="
        + a
    )
    if d.get("tokenContractAddress", "").lower() != a or str(d["chainIndex"]) != c:
        raise ValueError()
    return dict(
        born=int(d.get("createTime") or 0) // 1000,
        risk=str(d.get("riskControlLevel") or "0"),
    )


def launches(c):
    pads = PADS.get(c, {})
    args = "&protocolIdList=" + ",".join(pads) if pads else ""
    found = {}
    miss = []
    for stage in ("NEW", "MIGRATING", "MIGRATED"):
        try:
            ls = request(
                "/api/v6/dex/market/memepump/tokenList?chainIndex="
                + c
                + "&stage="
                + stage
                + args
                + "&maxMarketCapUsd=150000&maxTokenAge=360"
            )
            for x in ls:
                a = x["tokenAddress"].lower()
                if str(x["chainIndex"]) != c or not re.fullmatch("0x[a-f0-9]{40}", a):
                    continue
                if pads and str(x["protocolId"]) not in pads:
                    continue
                if (
                    0
                    <= time.time() - int(x.get("createdTimestamp") or 0) / 1000
                    <= 21600
                ):
                    found[a] = x
        except Exception:
            miss.append(stage)
    if len(miss) == 3:
        raise ValueError("no stages")
    quotes = {}
    for pos in range(0, len(found), 50):
        args = [
            dict(chainIndex=c, tokenContractAddress=a)
            for a in list(found)[pos : pos + 50]
        ]
        data = request(
            "/api/v6/dex/market/price-info", json.dumps(args, separators=(",", ":"))
        )
        for q in data:
            if str(q["chainIndex"]) == c:
                quotes[q["tokenContractAddress"].lower()] = q
    return found, quotes, miss


def security(c, a):
    url = (
        "https://api.gopluslabs.io/api/v1/token_security/"
        + c
        + "?contract_addresses="
        + a
    )
    with urllib.request.urlopen(
        urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=5
    ) as f:
        d = json.load(f)["result"][a]
    return {
        k: d.get(k)
        for k in (
            "buy_tax",
            "sell_tax",
            "is_honeypot",
            "cannot_sell_all",
            "hidden_owner",
            "is_proxy",
        )
    }


def posttext(post):
    url = (
        "https://publish.twitter.com/oembed?omit_script=true&url=https://twitter.com/"
        + post
    )
    with urllib.request.urlopen(url, timeout=4) as f:
        body = html.unescape(
            re.sub("<[^>]+>", " ", json.load(f)["html"].split("</p>")[0])
        )
    return re.sub(r"https?://\S+", "", body).strip()[:2000]


def matched(text, x):
    for k in ("symbol", "name"):
        name = str(x.get(k) or "").strip().casefold().lstrip("$")
        if len(name) >= 2 and (
            name in text.casefold()
            if not name.isascii()
            else re.search(
                r"(?<![a-z0-9])" + re.escape(name) + r"(?![a-z0-9])", text.casefold()
            )
        ):
            return True
    return False


def postid(x):
    m = re.fullmatch(
        r"https?://(?:www\.)?(?:twitter|x)\.com/([a-zA-Z0-9_]{1,32}/status/[0-9]{6,25})/?(?:[?#].*)?",
        str((x.get("social") or {}).get("x")),
    )
    return m[1] if m else ""


def decide(c, delta, fail, missing):
    if not delta or delta["v"] <= 0 or delta["b"] <= 0:
        return "采样中"
    pct = delta["pct"]
    price = (
        0 < pct <= 25
        if c == "56"
        else 0 <= pct <= 20 and delta["s"] > 0 and delta["v"] > delta["prev"] > 0
    )
    if price and not fail:
        return "量价待核" if missing else "量价信号"
    if delta["b"] >= 2 and delta["bounce"] >= 20 - 1e-8:
        return "风险异动" if fail else "异动待核" if missing else "异动观察"
    return "观察中"


def evaluate(c, a, x, q, t, old, first, meta, tax, text):
    born = int(x["createdTimestamp"]) // 1000
    cap = num(q.get("marketCap"))
    liq = num(q.get("liquidity"))
    price = num(q.get("price"))
    if not (
        price
        and cap
        and cap <= 150000
        and liq
        and liq >= 3000
        and 0 <= t - born <= 21600
    ):
        return None, None
    m = x["market"]
    tags = x.get("tags") or {}
    vals = [num(m.get(k)) for k in ("buyTxCount1h", "sellTxCount1h", "volumeUsd1h")]
    post = postid(x)
    fail = []
    missing = []
    if not post:
        missing.append("无原帖")
    elif not first:
        fail.append("同帖非首发")
    elif not text:
        missing.append("原帖待核")
    elif not matched(text, x):
        fail.append("帖文未匹配")
    for k, label, lim in [
        ("top10HoldingsPercent", "前十持仓", 35),
        ("bundlersPercent", "捆绑", 12),
        ("devHoldingsPercent", "开发者持仓", 7),
    ]:
        value = num(tags.get(k))
        if value is None:
            missing.append(label)
        elif value >= lim:
            fail.append(label + " ≥" + str(lim) + "%")
    if meta.get("risk", "0") == "0":
        missing.append("OKX 风控")
    elif meta["risk"] != "1":
        fail.append("OKX 风险等级 " + meta["risk"])
    for k, label in [("buy_tax", "买税"), ("sell_tax", "卖税")]:
        n = num(tax.get(k))
        if n is None:
            missing.append(label)
        elif n >= 0.03:
            fail.append(label + " ≥3%")
    if tax.get("is_honeypot") not in ("0", "1"):
        missing.append("蜜罐检测")
    elif tax["is_honeypot"] == "1":
        fail.append("蜜罐")
    if tax.get("cannot_sell_all") == "1":
        fail.append("卖出限制")
    delta = None
    line = [price]
    if (
        old
        and old["born"] == born
        and 0 < t - old["t"] < 90
        and None not in old["vals"] + vals
        and all(i >= j for i, j in zip(vals, old["vals"]))
    ):
        b, s, v = [i - j for i, j in zip(vals, old["vals"])]
        line = (old["line"] + line)[-12:]
        delta = dict(
            b=int(b),
            s=int(s),
            v=v,
            prev=old["dv"],
            pct=(price / old["price"] - 1) * 100,
            bounce=(price / min(line) - 1) * 100,
            dt=t - old["t"],
        )
    kind = decide(c, delta, fail, missing)
    snap = dict(
        born=born, t=t, vals=vals, price=price, line=line, dv=delta["v"] if delta else 0
    )
    pad = str(x["protocolId"])
    r = dict(
        c=c,
        a=a,
        t=t,
        born=born,
        s=str(x.get("symbol") or "?")[:42],
        cap=cap,
        liq=liq,
        price=price,
        kind=kind,
        launch=True,
        n=delta["b"] if delta else 0,
        usd=snap["dv"],
        delta=delta,
        fail=fail,
        missing=missing,
        post=post,
        first=bool(post and first),
        excerpt=text[:140],
        pad=PADS.get(c, XL).get(pad, "协议 " + pad),
        wallets=[],
        logo=x.get("logoUrl", ""),
        pool="发射台",
    )
    return r, snap


def combine(evidence, t):
    buckets = {}
    for r in evidence:
        if not 0 <= t - r["t"] <= 300:
            continue
        source = "量价" if r.get("launch") else "地址池" if r.get("goal") else "聪明钱"
        key = (r["c"], r["a"])
        pool = buckets.setdefault(key, {})
        if source not in pool or pool[source]["t"] < r["t"]:
            pool[source] = r
    result = []
    for pool in buckets.values():
        if len(pool) < 2:
            continue
        last = max(pool.values(), key=lambda r: r["t"])
        wallets = list(dict.fromkeys(a for r in pool.values() for a in r["wallets"]))
        result.append(
            dict(
                c=last["c"],
                a=last["a"],
                s=last["s"],
                cap=last["cap"],
                t=last["t"],
                n=len(wallets),
                wallets=wallets,
                fusion=True,
                pool="共振" + str(len(pool)),
                level=len(pool),
                kind=str(len(pool)) + " 源共振",
                evidence=[dict(kind=r["kind"], t=r["t"]) for r in pool.values()],
            )
        )
    return sorted(result, key=lambda r: (-r["level"], -r["t"]))
