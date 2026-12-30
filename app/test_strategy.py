import unittest
import strategy as s


class Rules(unittest.TestCase):
    def test_delta(self):
        x = dict(
            createdTimestamp="1000000",
            market=dict(buyTxCount1h="4", sellTxCount1h="2", volumeUsd1h="100"),
            protocolId="135086",
            symbol="Alpha",
            tags=dict(
                top10HoldingsPercent=34, bundlersPercent=10, devHoldingsPercent=6
            ),
            social=dict(x="https://x.com/example/status/1234567"),
        )
        q = dict(marketCap="10000", liquidity="3000", price=1.05)
        old = dict(born=1000, t=1010, price=1, dv=35, line=[1], vals=[2, 1, 60])

        def run(c="56", t=1035, tax="0", first=True, text="Alpha"):
            return s.evaluate(
                c,
                "a",
                x,
                q,
                t,
                old,
                first,
                dict(risk="1"),
                dict(is_honeypot="0", buy_tax=tax, sell_tax="0"),
                text,
            )[0]

        for c in ("56", "8453", "196"):
            self.assertEqual(run(c)["kind"], "量价信号")
        self.assertEqual(run(tax="")["kind"], "量价待核")
        self.assertEqual(run(text="")["kind"], "量价待核")
        self.assertNotEqual(run(first=False)["kind"], "量价信号")
        self.assertIsNone(run(t=1100)["delta"])
        old["dv"] = 40
        self.assertNotEqual(run("8453")["kind"], "量价信号")
        q["price"] = 1.2
        self.assertEqual(run(tax="0.03")["kind"], "风险异动")
        old["vals"][0] = 5
        self.assertIsNone(run()["delta"])
        q["liquidity"] = 2999
        self.assertIsNone(run())

    def test_smart(self):
        r = dict(cap=150000, born=1, t=86401, n=2, sold="60", usd=300)
        self.assertFalse(s.smart(r, s.DEFAULT))
        for k, v in dict(cap=150001, born=0, n=1, sold="61", usd=299, t=86402).items():
            self.assertTrue(s.smart({**r, k: v}, s.DEFAULT))

    def test_fusion(self):
        r = dict(a="a", c="56", cap=100, s="A", t=110, kind="聪明钱", wallets=["a"])
        group = dict(r, goal=2, kind="早鸟组")
        pad = dict(r, launch=True, kind="量价信号", wallets=[])
        self.assertFalse(s.combine([r, r, dict(group, c="196"), dict(pad, a="z")], 410))
        self.assertFalse(s.combine([group, dict(group, kind="同题材快打组")], 410))
        self.assertEqual(s.combine([r, group, pad], 410)[0]["level"], 3)
        self.assertFalse(s.combine([r, group, pad], 411))


if __name__ == "__main__":
    unittest.main()
