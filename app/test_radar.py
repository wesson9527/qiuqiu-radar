import radar as r, tempfile
from pathlib import Path
from unittest.mock import patch


def test():
    with tempfile.TemporaryDirectory() as d:
        r.file = Path(d) / "state.json"
        wallets = ["0x" + str(i) * 40 for i in range(1, 5)]
        r.configure(
            dict(
                version=r.state["watch"]["version"],
                lines="\n".join(wallets[:3]),
                seconds=120,
                count=3,
            )
        )
        cfg = r.state["watch"]
        ts = cfg["since"] + 130

        def row(i, tx, age=0, c="196", buy="1", a=wallets[3]):
            return dict(
                walletAddress=wallets[i],
                chainIndex=c,
                tradeType=buy,
                tokenContractAddress=a,
                tradeTime=(ts - age) * 1000,
                txHash=tx,
            )

        rows = [
            row(0, "a"),
            row(0, "a"),
            row(0, "b"),
            row(1, "c"),
            row(2, "d", 121),
            row(2, "e", c="56"),
            row(2, "f", buy="2"),
            row(2, "g", a=wallets[1]),
            row(3, "h"),
        ]
        with (
            patch.object(r, "now", return_value=ts),
            patch.object(r, "buys", return_value={"trades": rows}),
            patch.dict(r.os.environ, PUSH="1"),
        ):
            r.scan("196", cfg)
            assert not r.state["events"] and len(r.state["trades"]) == 5
            rows.append(row(2, "i", 119))
            r.scan("196", cfg)
            r.scan("196", cfg)
            assert len(r.state["events"]) == 1 and r.state["events"][0]["n"] == 3


if __name__ == "__main__":
    test()
    print("OK")


def test_separate_groups():
    wallets = ["0x" + str(i) * 40 for i in (1, 2, 3, 4, 5)]
    cfg = {
        "pools": {
            "早鸟组": dict(wallets=wallets[:2], count=2, seconds=120, since=0),
            "同题材快打组": dict(wallets=wallets[2:], count=3, seconds=300, since=0),
        }
    }
    trades = [
        dict(w=a, c="56", a="0x" + "f" * 40, s="demo", cap=10000, t=ts)
        for a, ts in zip(wallets, [301, 180, 301, 150, 1])
    ]
    results = {g["pool"]: g["n"] for g in r.group(trades, cfg, 301)}
    assert results == {"早鸟组": 1, "同题材快打组": 3}


if __name__ == "__main__":
    test_separate_groups()
