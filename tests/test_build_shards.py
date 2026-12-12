import csv
import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_shards as bs  # noqa: E402

FIXTURE = ROOT / "tests" / "fixture" / "2026-12-12"


def read_shard(path: Path):
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "# datum=2026-12-12", lines[0]
    return list(csv.DictReader(lines[1:]))


class BuildShardsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.meta = bs.build(FIXTURE, self.tmp, "2026-12-12")

    def test_meta(self):
        meta = json.loads((self.tmp / "v1" / "meta.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["date"], "2026-12-12")
        self.assertEqual(meta["chains"]["konzum"], {"stores": 3, "barcodes": 2})
        self.assertEqual(meta["chains"]["lidl"], {"stores": 2, "barcodes": 1, "date": "2026-12-11"})

    def test_all_shards_written(self):
        self.assertEqual(len(list((self.tmp / "v1").glob("*.csv"))), 100)

    def test_milk_per_chain(self):
        rows = read_shard(self.tmp / "v1" / "32.csv")
        milk = {r["chain"]: r for r in rows if r["barcode"] == "3850104229432"}
        # Leading zeros stripped, special price counts as current price.
        self.assertEqual(milk["konzum"], {"barcode": "3850104229432", "chain": "konzum", "min": "1.29",
                                          "median": "1.49", "max": "1.49", "stores": "3", "promo": "1"})
        self.assertEqual(milk["lidl"]["median"], "1.39")
        self.assertEqual(milk["lidl"]["promo"], "0")
        # Sorted cheapest first.
        self.assertEqual([r["chain"] for r in rows if r["barcode"] == "3850104229432"], ["lidl", "konzum"])

    def test_unavailable_and_duplicate_codes(self):
        rows = read_shard(self.tmp / "v1" / "03.csv")
        nutella = [r for r in rows if r["barcode"] == "3017620422003"]
        self.assertEqual(len(nutella), 1)
        # S2 unavailable is skipped; S1 has two codes, the first one seen counts once.
        self.assertEqual(nutella[0]["stores"], "1")

    def test_internal_codes_skipped(self):
        for f in (self.tmp / "v1").glob("*.csv"):
            self.assertNotIn("konzum:k3", f.read_text(encoding="utf-8"))

    def test_helpers(self):
        self.assertEqual(bs.median_of(Counter({100: 1, 200: 1, 300: 1})), 200)
        self.assertEqual(bs.median_of(Counter({100: 2, 200: 2})), 100)
        self.assertEqual(bs.to_cents("1,49"), 149)
        self.assertIsNone(bs.to_cents("0"))
        self.assertIsNone(bs.normalize_barcode("1234"))
        self.assertEqual(bs.euros(5), "0.05")


if __name__ == "__main__":
    unittest.main()
