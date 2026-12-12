"""
Sažima dnevne službene cjenike (izlaz crawlera iz github.com/senko/cijene-api)
u male CSV datoteke po barkodu koje aplikacija Zdrave namirnice preuzima.

Ulaz:  DAN/<lanac>/{products.csv,prices.csv}   (format cijene-api crawlera)
Izlaz: IZLAZ/v1/00.csv ... 99.csv              (skupina = zadnje dvije znamenke barkoda)
       IZLAZ/v1/meta.json                      (datum i broj trgovina po lancu)

Redak izlaza: barcode,chain,min,median,max,stores,promo
- cijena = akcijska cijena ako postoji, inače MPC (ono što kupac plaća na blagajni)
- min/median/max = preko svih trgovina lanca, u eurima
- stores = broj trgovina s cijenom, promo = 1 ako je u barem jednoj trgovini akcija

Samo standardna biblioteka; čita retke jedan po jedan i broji iste cijene,
pa i lanac sa 6 milijuna cijena stane u malo memorije.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

SHARDS = 100
FORMAT_VERSION = "v1"

csv.field_size_limit(10_000_000)


def normalize_barcode(raw: str) -> str | None:
    """EAN bez vodećih nula; None za interne šifre lanca i neispravne vrijednosti."""
    bc = (raw or "").strip()
    if ":" in bc or not bc.isdigit() or len(bc) < 8:
        return None
    stripped = bc.lstrip("0")
    return stripped or None


def shard_of(barcode: str) -> int:
    return int(barcode[-2:]) % SHARDS


def to_cents(value: str) -> int | None:
    value = (value or "").strip().replace(",", ".")
    if not value:
        return None
    try:
        d = Decimal(value)
    except InvalidOperation:
        return None
    if d <= 0 or d > 100_000:
        return None
    return int((d * 100).quantize(Decimal("1")))


def median_of(counter: Counter) -> int:
    """Medijan iz brojača (cijena u centima -> broj trgovina); donji medijan."""
    total = sum(counter.values())
    target = (total + 1) // 2
    seen = 0
    for cents in sorted(counter):
        seen += counter[cents]
        if seen >= target:
            return cents
    raise ValueError("prazan brojač")


def summarize_chain(chain_dir: Path) -> tuple[dict[str, tuple[int, int, int, int, int]], int]:
    """Vraća {barkod: (min, median, max, trgovine, akcija)} i broj trgovina lanca."""
    product_barcode: dict[str, str] = {}
    with open(chain_dir / "products.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            bc = normalize_barcode(row.get("barcode", ""))
            if bc:
                product_barcode[row["product_id"]] = bc

    prices: dict[str, Counter] = defaultdict(Counter)
    stores_per_barcode: dict[str, set] = defaultdict(set)
    promo: set[str] = set()
    all_stores: set[str] = set()
    with open(chain_dir / "prices.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            all_stores.add(row["store_id"])
            bc = product_barcode.get(row["product_id"])
            if not bc:
                continue
            if (row.get("available") or "").strip() == "0":
                continue
            special = to_cents(row.get("special_price", ""))
            regular = to_cents(row.get("price", ""))
            cents = special if special is not None else regular
            if cents is None:
                continue
            if special is not None and (regular is None or special < regular):
                promo.add(bc)
            # Isti barkod pod dvije šifre u istoj trgovini broji se jednom (niža cijena).
            if row["store_id"] in stores_per_barcode[bc]:
                continue
            stores_per_barcode[bc].add(row["store_id"])
            prices[bc][cents] += 1

    result = {}
    for bc, counter in prices.items():
        result[bc] = (
            min(counter),
            median_of(counter),
            max(counter),
            sum(counter.values()),
            1 if bc in promo else 0,
        )
    return result, len(all_stores)


def euros(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"


def build(day_dir: Path, out_dir: Path, date: str) -> dict:
    shards: list[list[tuple]] = [[] for _ in range(SHARDS)]
    meta = {"date": date, "format": FORMAT_VERSION, "chains": {}}
    for chain_dir in sorted(p for p in day_dir.iterdir() if p.is_dir()):
        if not (chain_dir / "prices.csv").exists():
            print(f"preskačem {chain_dir.name}: nema prices.csv", file=sys.stderr)
            continue
        summary, n_stores = summarize_chain(chain_dir)
        info = {"stores": n_stores, "barcodes": len(summary)}
        day_file = chain_dir / "datum.txt"
        if day_file.exists():
            info["date"] = day_file.read_text(encoding="utf-8").strip()
        meta["chains"][chain_dir.name] = info
        for bc, (lo, med, hi, n, pr) in summary.items():
            shards[shard_of(bc)].append((bc, chain_dir.name, lo, med, hi, n, pr))

    target = out_dir / FORMAT_VERSION
    target.mkdir(parents=True, exist_ok=True)
    for i, rows in enumerate(shards):
        rows.sort(key=lambda r: (r[0], r[3], r[1]))
        with open(target / f"{i:02d}.csv", "w", newline="", encoding="utf-8") as f:
            f.write(f"# datum={date}\n")
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["barcode", "chain", "min", "median", "max", "stores", "promo"])
            for bc, chain, lo, med, hi, n, pr in rows:
                w.writerow([bc, chain, euros(lo), euros(med), euros(hi), n, pr])
    (target / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return meta


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("day_dir", type=Path, help="mapa crawlera za jedan dan, npr. out/2026-12-12")
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--date", help="datum cjenika (zadano: ime mape day_dir)")
    args = ap.parse_args(argv)
    meta = build(args.day_dir, args.out_dir, args.date or args.day_dir.name)
    if not meta["chains"]:
        print("nema nijednog lanca s podacima", file=sys.stderr)
        return 1
    print(json.dumps(meta, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
