"""Restore pinned inputs. Stop before analysis when a historical edition has changed."""
from rf.national import EDITIONS, download, raw_file, read_pumps
from rf.costs import pretax_price


def restore(names):
    for name in names:
        try:
            raw_file(name)
        except FileNotFoundError:
            meta = EDITIONS[name]
            download(name, meta["url"], meta["licence"], meta["extension"])
            try:
                raw_file(name)
            except FileNotFoundError as exc:
                raise ValueError(f"{name} has changed. Supply the logged historical edition.") from exc


def peaks():
    """Check original printed-date peaks independently of the holiday sensitivity."""
    prices = read_pumps(raw_file("pump_2003"), raw_file("pump_2018"))
    results = {}
    for fuel in ("petrol", "diesel"):
        values = [pretax_price(p, d.date()) for p, d in zip(prices[fuel], prices.date)]
        highest = max(values)
        results[fuel] = (prices.date.iloc[values.index(highest)].date(), round(highest, 3))
    return results


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="Also restore national cost and calendar files")
    args = parser.parse_args()
    restore(["pump_2003", "pump_2018"])
    for fuel, (day, value) in peaks().items():
        print(f"{fuel} | {day} | {value:.3f} nominal pre-tax pence/litre")
    if args.all:
        restore(EDITIONS)
        print("All pinned editions verified")
