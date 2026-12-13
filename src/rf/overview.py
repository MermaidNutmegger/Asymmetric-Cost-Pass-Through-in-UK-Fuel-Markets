"""Rebuild the weekly comparison from logged national releases, without estimation."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from rf.costs import align_costs, duty, pretax_price, reference_day, vat, prior_week
from rf.national import holidays, raw_file, read_brent, read_fx, read_pumps
from rf.provenance import REPO_ROOT


def survey_date(label, days, *, roll_all=False):
    """Retain the printed date when rolling would contradict the published tax basis."""
    later = reference_day(label, days)
    def rates(day):
        return duty(day.date()), vat(day.date())
    return later if roll_all or rates(label) == rates(later) else label


def weekly(*, roll_all=False):
    """Join by reference date and require independent agreement with reported taxes."""
    data = read_pumps(raw_file("pump_2003"), raw_file("pump_2018"))
    days = holidays(raw_file("bank_holidays"), raw_file("gov_holidays"))
    data["working_day"] = [survey_date(label, days, roll_all=roll_all) for label in data.date]
    for row in data.itertuples():
        when = row.date.date()
        if not (row.duty_p == row.duty_d == duty(when)
                and row.vat_p == row.vat_d == round(100 * vat(when), 6)):
            raise ValueError(f"Published tax mismatch on {when}")
    brent = read_brent(raw_file("brent").read_text(encoding="latin1"))
    fx = read_fx(raw_file("fx"))
    for column in ("date", "working_day"):
        costs = align_costs(brent, fx, data[column])
        costs.index = data.index
        data = data.join(costs.add_prefix(column + "_"))
    prior = prior_week(brent, fx, data.working_day)
    data["prior_ppl"] = prior.trailing_ppl.to_numpy()
    for fuel in ("petrol", "diesel"):
        data[fuel + "_pretax"] = [pretax_price(p, d.date()) for p, d in zip(data[fuel], data.date)]
        data[fuel + "_survey"] = [pretax_price(p, d.date()) for p, d in zip(data[fuel], data.working_day)]
        data[fuel + "_gap"] = data[fuel + "_survey"] - data.prior_ppl
    return data


def chart(data, output):
    """Separate levels from the crude-to-retail spread so both have visible units."""
    ink, muted, grid = "#142e42", "#486274", "#dae2e5"
    fig, axes = plt.subplots(2, 1, figsize=(12, 8), sharex=True, height_ratios=[1.6, 1])
    fig.subplots_adjust(left=.08, right=.97, top=.79, bottom=.16, hspace=.31)
    start, end = data.date.iloc[0], data.date.iloc[-1]
    fig.text(.08, .945, "ASYMMETRIC COST PASS-THROUGH IN UK FUEL MARKETS", color="#00756e",
             fontsize=10, weight="bold")
    fig.text(.08, .889, "UK pre-tax petrol peaked in 2022 and diesel in 2026",
             fontsize=22, color=ink, weight="bold")
    fig.text(.08, .849, f"{start:%d %b %Y} – {end:%d %b %Y}    •    {len(data):,} weeks    •    "
             "Nominal pence per litre    •    Shading marks 2022", color=muted, fontsize=12)
    for ax, title in zip(axes, ("Pre-tax retail price and crude cost", "Pre-tax retail price less crude cost")):
        ax.set_title(title, loc="left", fontsize=12, weight="bold", color=ink, pad=10)
        ax.set_ylabel("pence/litre", color=muted)
        ax.set_xlim(start, end)
        ax.grid(axis="y", color=grid, lw=.7)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, colors=muted, pad=6)
        ax.axvspan(pd.Timestamp("2022-01-01"), pd.Timestamp("2023-01-01"), color="#f9edd6", zorder=0)
    for fuel, color in (("diesel", "#ad481b"), ("petrol", "#00756e")):
        for ax, suffix in zip(axes, ("_survey", "_gap")):
            ax.plot(data.working_day, data[fuel + suffix], label=fuel.title(), color=color, lw=1.45)
    axes[0].plot(data.working_day, data.prior_ppl, label="Brent · previous 7 days", lw=1.2, color=ink)
    axes[0].legend(loc="upper left", frameon=False, ncol=3, labelcolor=ink)
    axes[1].xaxis.set_major_locator(mdates.YearLocator(2))
    axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.text(.08, .076, "The gap covers refining, distribution and retail costs and margins. It cannot isolate retailer profit.",
             color=ink, fontsize=10)
    fig.text(.08, .041, "Sources   DESNZ weekly ULSP and ULSD  /  HMRC taxes  /  US EIA Europe Brent FOB  /  Bank of England XUDLUSS",
             fontsize=9, color=muted)
    fig.text(.08, .015, "Contains public sector information licensed under the Open Government Licence v3.0.   •   Data retrieved 12 December 2026.",
             fontsize=8, color=muted)
    fig.savefig(output, dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    data = weekly()
    data.to_parquet(REPO_ROOT / "data/processed/weekly.parquet", compression="zstd")
    chart(data, REPO_ROOT / "reports/national.png")
    for fuel in ("petrol", "diesel"):
        series = data[fuel + "_survey"]
        print(fuel, series.idxmax(), series.max(), series.iloc[-1])
    print("Final Brent", data.prior_ppl.iloc[-1])
