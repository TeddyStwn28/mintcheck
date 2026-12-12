import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from app import run_check
from src.fixtures import HEALTHY, RISKY, RUG
from src.solana import holder_concentration, looks_like_mint
from src.verdict import exit_slippage_pct, judge, pool_stats


class MintValidation(unittest.TestCase):
    def test_valid(self):
        self.assertTrue(looks_like_mint(HEALTHY))
        self.assertTrue(looks_like_mint(
            "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"))  # BONK mint

    def test_invalid(self):
        for bad in ("", "hello", "0x1234", "O0Il" * 10, None, 42):
            self.assertFalse(looks_like_mint(bad))


class Math(unittest.TestCase):
    def test_slippage_thin_vs_deep(self):
        self.assertGreater(exit_slippage_pct(100, 4_500), 4.0)
        self.assertLess(exit_slippage_pct(100, 3_300_000), 0.01)
        self.assertIsNone(exit_slippage_pct(100, 0))

    def test_holder_concentration(self):
        h = holder_concentration([50, 10, 10, 5], 100)
        self.assertEqual(h["top1_pct"], 50.0)
        self.assertEqual(h["top10_pct"], 75.0)
        self.assertIsNone(holder_concentration([1], 0)["top1_pct"])


class MockVerdicts(unittest.TestCase):
    def verdict(self, mint):
        return run_check(mint, mock=True)[3]

    def test_healthy_scores_high(self):
        v = self.verdict(HEALTHY)
        self.assertGreaterEqual(v["score"], 80)
        self.assertIn("Looks OK", v["label"])

    def test_risky_scores_mid(self):
        v = self.verdict(RISKY)
        self.assertTrue(35 <= v["score"] < 80, v["score"])

    def test_rug_scores_low(self):
        v = self.verdict(RUG)
        self.assertLess(v["score"], 35)
        self.assertIn("Avoid", v["label"])

    def test_ordering(self):
        scores = [self.verdict(m)["score"] for m in (HEALTHY, RISKY, RUG)]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_every_check_has_plain_and_figure(self):
        for mint in (HEALTHY, RISKY, RUG):
            for c in self.verdict(mint)["checks"]:
                self.assertTrue(c["plain"] and c["figure"] and c["question"])


class UnknownsNeverSafe(unittest.TestCase):
    def test_rpc_down_penalised(self):
        v = judge(None, [], {"exists": None, "holders": {}})
        self.assertLess(v["score"], 55)
        statuses = [c["status"] for c in v["checks"]]
        self.assertIn("unknown", statuses)

    def test_nonexistent_mint(self):
        v = judge(None, [], {"exists": False, "holders": {}})
        self.assertIn("Not a real Solana mint", v["label"])

    def test_pool_stats_empty(self):
        s = pool_stats([])
        self.assertEqual(s["reserve_usd"], 0)
        self.assertEqual(s["pool_count"], 0)


if __name__ == "__main__":
    unittest.main()
