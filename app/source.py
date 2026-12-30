import json, hmac, hashlib, base64, os, datetime, time, urllib.request

CHAINS = {"56": "BSC", "8453": "Base", "196": "X Layer"}


def auth(payload):
    return base64.b64encode(
        hmac.new(
            os.environ["OKX_SECRET_KEY"].encode(), payload.encode(), hashlib.sha256
        ).digest()
    ).decode()


def signals(c):
    path = "/api/v6/dex/market/signal/list"
    body = json.dumps(
        [dict(chainIndex=c, walletType="1,2,3", limit="50")], separators=(",", ":")
    )
    return request(path, body)


def buys(c, wallets):
    return request(
        "/api/v6/dex/market/address-tracker/trades?trackerType=3&walletAddress="
        + ",".join(wallets)
        + "&tradeType=1&chainIndex="
        + c
    )


import threading

_gate = threading.Lock()
_last = 0.0


def request(path, body=""):
    global _last
    with _gate:
        time.sleep(max(0, 1.08 - (time.monotonic() - _last)))
        _last = time.monotonic()
    t = (
        datetime.datetime.now(datetime.timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )
    req = urllib.request.Request(
        "https://web3.okx.com" + path,
        body.encode() if body else None,
        {
            "OK-ACCESS-KEY": os.environ["OKX_API_KEY"],
            "OK-ACCESS-SIGN": auth(t + ("POST" if body else "GET") + path + body),
            "OK-ACCESS-TIMESTAMP": t,
            "OK-ACCESS-PASSPHRASE": os.environ["OKX_PASSPHRASE"],
            "User-Agent": "Mozilla/5.0",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=12) as f:
        j = json.load(f)
    if str(j.get("code")) != "0":
        raise ValueError(str(j.get("code")))
    return j["data"]
