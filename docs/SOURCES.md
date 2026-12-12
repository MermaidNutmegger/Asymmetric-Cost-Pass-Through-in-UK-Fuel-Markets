# Data sources

## Source register

| Source | Series | Licence / terms | Status |
|---|---|---|---|
| DESNZ, Weekly road fuel prices | Two CSVs: 2003 to 2017, and 2018 onwards | OGL v3.0, no separate notice in either CSV | Retrieved |
| Bank of England Database | XUDLUSS: spot exchange rate, US$ into sterling (US$ per Â£1), daily | Bank of England Database terms, exceptions below | Retrieved |
| US EIA | RBRTE: Europe Brent spot price FOB, US$ per barrel, daily | EIA reuse policy, see below | Retrieved |
| Fuel Finder | Station-level prices CSV | OGL v3.0 subject to exclusions, see below | Private snapshots |

## Fuel Finder (checked 12 December 2026)

[DESNZ access guidance](https://www.gov.uk/guidance/access-the-latest-fuel-prices-and-forecourt-data-via-api-or-email) describes current data twice daily. The [public download](https://www.developer.fuel-finder.service.gov.uk/fuel-finder/access-latest-fuelprices) displays the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) unless stated otherwise. Covered information can be copied, adapted, published and redistributed with attribution. Personal data and third-party rights are excluded. No separate CSV restriction was displayed on the public download path. No assessment of authenticated API terms is implied.

Contains public sector information licensed under the Open Government Licence v3.0. Source — DESNZ Fuel Finder.

The [CSV guide](https://www.developer.fuel-finder.service.gov.uk/fuel-finder/info-recipient/csv-guide) includes telephone numbers. Private storage only. Derived data exclude the phone field. The first raw header below is the source for src/rf/fuel_header.txt. It uses nested location, opening time and amenity names that differ from the guide. Preserve raw fuel price text until units are checked.

The [public API specification](https://www.developer.fuel-finder.service.gov.uk/fuel-finder/apis-ifr) describes incremental updates. Full retrospective availability and retention are [unverified]. The [independent archive](https://github.com/matthewgall/fuelfinder-archive/commits/main/data.csv) has a [file history](https://api.github.com/repos/matthewgall/fuelfinder-archive/commits?path=data.csv&per_page=1) extending to 16 February 2026 as checked today. Its workflow records changed files only. Commit time is not a price timestamp. No backfill was imported. Check continuity, licences, schema and overlap before combining sources.

## National inputs (checked 12 December 2026)

- [DESNZ weekly prices](https://www.gov.uk/government/statistics/weekly-road-fuel-prices) report UK ULSP and ULSD in pence/litre, with separate duty and VAT fields. [E10 guidance](https://www.gov.uk/guidance/e10-petrol-explained) describes the standard grade changes in Great Britain and Northern Ireland at different dates. The precise post-switch survey blend is [unverified]. Retain the official ULSP label. See [2013 collection article](https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/170736/energy_trends_march_2013.PDF#page=64) and [price methodology](https://assets.publishing.service.gov.uk/media/5a81738940f0b62302697609/petrol_price_methodology.pdf). A delay on a holiday does not independently establish which day's price was reported.
- [EIA RBRTE](https://www.eia.gov/dnav/pet/hist/rbrted.htm) reports Europe Brent spot FOB in US dollars/barrel by weekday. [EIA reuse policy](https://www.eia.gov/about/copyrights_reuse.php) distinguishes US government material from protected third-party content. Keep originals private.
- [Bank of England sterling rates](https://www.bankofengland.co.uk/boeapps/database/Rates.asp?Travel=NIxAZx&into=GBP) identify XUDLUSS, USD per GBP. Checked 10 Dec 2026 against the CSV (1.2932). [Database terms](https://www.bankofengland.co.uk/legal) generally permit OGL reuse but exclude selected exchange-rate series. XUDLUSS redistribution status is [unverified]. No raw republication.
- [Birmingham City Council calendar](https://cityobservatory.birmingham.gov.uk/api/explore/v2.1/catalog/datasets/uk-bank-holidays) and [GOV.UK England and Wales calendar](https://www.gov.uk/bank-holidays.json), OGL v3.0. Use the latter for all years it covers. The council list alone incorrectly includes 30 May 2022 and omits 2–3 June and 19 September 2022 and 8 May 2023. The combined calendar matches weekday gaps in XUDLUSS throughout the pump sample.

## Conversion and tax references (checked 12 December 2026)

- [EIA barrel](https://www.eia.gov/dnav/pet/TblDefs/pet_stoc_gp_tbldef2.asp) × [US gallon in litres](https://ntrs.nasa.gov/api/citations/19800014826/downloads/19800014826.pdf#page=284) gives 42 × 3.785411784, rounded to 158.987 litres/barrel as specified. [Royal Mint](https://production.royalmint.com/collect/decimalisation/the-story-of-decimalisation/) for 100 pence per pound.
- Every DUTY row in rf.costs uses [HMRC historical tables](https://www.gov.uk/government/statistics/hydrocarbon-oils-bulletin/historical-hydrocarbon-oils-duty-rates--2). Use the ultra-low sulphur columns through March 2008, then unleaded petrol and diesel. The 2003 starting value carries forward the 2002 rate. [Treasury 2011 cut timing](https://www.gov.uk/government/publications/budget-2021-overview-of-tax-legislation-and-rates-ootlar/annex-a-rates-and-allowances) and [HMRC 2022 cut timing](https://www.gov.uk/government/publications/changes-to-fuel-duty-rates/fuel-duty-rates-2022-23) establish the 18:00 UK boundaries. Earlier rows are daily rates only.
- [February proposals](https://www.gov.uk/government/publications/fuel-duty-rates-for-2026-to-2027/fuel-duty-rates-2026-to-2027) were superseded by the [May amendment](https://www.gov.uk/government/publications/amended-fuel-duty-rates-for-2026-to-2027/amended-fuel-duty-rates-2026-to-2027), then [Budget 2026](https://www.gov.uk/government/publications/budget-2026-document/budget-2026-html), [legislation overview §2.18](https://www.gov.uk/government/publications/budget-2026-overview-of-tax-legislation-and-rates-ootlar/budget-2026-overview-of-tax-legislation-and-rates-ootlar) and [latest rates](https://www.gov.uk/government/publications/fuel-duty-extension-to-the-cut-in-rates-to-july-2027/extension-to-the-cut-in-fuel-duty-rates-to-july-2027). No proposed 2026 main-rate increase entered the observed series.
- [HMRC VATTOS7410](https://www.gov.uk/hmrc-internal-manuals/vat-time-of-supply/vattos7410) and [GOV.UK rates](https://www.gov.uk/vat-rates) supply VAT changes. DESNZ historical columns confirm the starting rate. The [CMA review](https://www.gov.uk/government/publications/road-fuel-review/road-fuel-review) explains why the VAT base includes duty. UK government material under OGL v3.0 where indicated. Other conversion references are consulted for facts only.

## Refined costs and diagnostics (checked 12 December 2026)

The [European Commission bulletin](https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en) gives consumer prices. [Argus](https://www.argusmedia.com/en/solutions/products/argus-european-products) covers the appropriate region and grades, but I could not verify a freely downloadable daily history covering this sample. A [Platts sample report](https://www.spglobal.com/content/dam/spglobal/ci/en/documents/platts/en/productsservices/market-reports/European-Marketscan-030818.pdf) is insufficient for a panel.

Use EIA daily New York Harbor [conventional regular gasoline FOB](https://www.eia.gov/dnav/pet/hist/EER_EPMRU_PF4_Y35NY_DPGD.htm) and [ultra-low sulphur No. 2 diesel](https://www.eia.gov/dnav/pet/hist/EER_EPD2DXL0_PF4_Y35NY_DPGD.htm), USD per US gallon. Same EIA reuse policy as Brent. These benchmarks reflect US specifications, blending, transport and local supply shocks. Neither observes UK acquisition costs. A US close can occur after the UK survey, so comparisons at equal dates are descriptive. Test a prior-day cutoff and avoid causal timing claims.

Methods checked against statsmodels 0.15 [ADF](https://www.statsmodels.org/stable/generated/statsmodels.tsa.stattools.adfuller.html), [KPSS](https://www.statsmodels.org/stable/generated/statsmodels.tsa.stattools.kpss.html), [Engle–Granger](https://www.statsmodels.org/stable/generated/statsmodels.tsa.stattools.coint.html) and [Stock and Watson (1993)](https://www.princeton.edu/~mwatson/papers/Stock_Watson_Ecta_1993.pdf).

## Provenance log

One row per raw file, appended by `rf.provenance.record_source()` when a download script saves it. Do not edit rows by hand.

| File | URL | Licence | Retrieved (UTC) | SHA-256 | Notes |
|---|---|---|---|---|---|
| data/raw/fuel_finder_20261212T095927Z.csv | https://www.developer.fuel-finder.service.gov.uk/fuel-finder/access-latest-fuelprices | OGL v3.0 (subject to exclusions) | 2026-12-12T09:59:27Z | 1af9386854466aa55902072fe1f550d5ad3ddd836914f693896aa0fac334e7b2 | Public CSV via download link. Portal showed 11 Dec 2026 16:00 UK. Private storage. |
| data/raw/fuel_finder_20261212T100303Z.csv | https://www.developer.fuel-finder.service.gov.uk/fuel-finder/access-latest-fuelprices | OGL v3.0 (subject to exclusions) | 2026-12-12T10:03:03Z | 21df42793374fad53097c9b3bcb483227d039b1f0246c64e9ff39561df70611f | Private CSV. Portal update 2026-12-12T10:00:00+00:00 |
| data/raw/pump_2003_20261212T100726Z.csv | https://assets.publishing.service.gov.uk/media/68a3326b32d2c63f869343a3/weekly_road_fuel_prices_2003_to_2017.csv | DESNZ OGL v3.0 | 2026-12-12T10:07:26Z | 602a06e8a1b557f42fe93e013e88d3c06075fe376dbcd944b40e0493401247f9 | Log recovered from file time after encoding error. Bytes rechecked against source. |
| data/raw/pump_2018_20261212T100752Z.csv | https://assets.publishing.service.gov.uk/media/6b16ce7ab9dd7b976712405d/CSV__2018_-__.csv | DESNZ OGL v3.0 | 2026-12-12T10:07:52Z | 603428009799aa8461651d47d75f133ecdd1657d78d0ed9ffa417ce4315f6423 |  |
| data/raw/brent_20261212T100752Z.html | https://www.eia.gov/dnav/pet/hist/rbrted.htm | EIA reuse terms, see above | 2026-12-12T10:07:52Z | ce12b075db48e6d0d0cdc5d2a617cdc4e4055ce9c50294164ea19dcd01c01b17 |  |
| data/raw/fx_20261212T100828Z.csv | https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Dec/2002&Dateto=now&SeriesCodes=XUDLUSS&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N | Bank of England Database terms, private analysis | 2026-12-12T10:08:28Z | e4ffe2056e0b09fa946e4975a3dc9d7f9d5afbcf94815f1a6160055771639694 |  |
| data/raw/bank_holidays_20261212T100959Z.csv | https://cityobservatory.birmingham.gov.uk/api/explore/v2.1/catalog/datasets/uk-bank-holidays/exports/csv | Birmingham City Council OGL v3.0 | 2026-12-12T10:09:59Z | 9f8fdce9d7dbfe583d5da7b14f17ae641cfd51500887f12b64cf534dd470a7d2 |  |
| data/raw/gov_holidays_20261212T100959Z.json | https://www.gov.uk/bank-holidays.json | GOV.UK OGL v3.0 | 2026-12-12T10:09:59Z | d699abfad684b428392302cd9f3fd32f3550ff11ede9e6870954e5ea9046dd2c |  |
| data/raw/gasoline_20261212T101517Z.html | https://www.eia.gov/dnav/pet/hist/EER_EPMRU_PF4_Y35NY_DPGD.htm | EIA reuse terms, private analysis | 2026-12-12T10:15:17Z | 5a68a3db883b3d6333d447f725ea0d37e2c3296b937e86ca07be1b37221d68ad |  |
| data/raw/ulsd_20261212T101517Z.html | https://www.eia.gov/dnav/pet/hist/EER_EPD2DXL0_PF4_Y35NY_DPGD.htm | EIA reuse terms, private analysis | 2026-12-12T10:15:17Z | e0748909429c280320dcceb6323ec226f1553cf64997ae1fa15adf3a1a4155c5 |  |
