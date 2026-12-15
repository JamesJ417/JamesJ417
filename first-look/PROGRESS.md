# First Look: likely-to-sell model for Alachua County

Status as of 15 December 2026. Data is current through deeds dated 10 December 2026.

## The short version

- Every one of the 78,458 homes in the county (single-family, condo, mobile home) now has a score from 0 to 100 and an estimated chance of selling in the next 12 months.
- **Backtest on last year.** Scoring every home on 1 January 2025 using only what was on record that day, then checking what sold during 2025:

  | Slice of the list | Homes | Sold in 2025 | Hit rate | vs. average home | Share of all 2025 sales |
  |---|---|---|---|---|---|
  | All homes | 76,589 | 3,075 | 4.0% | 1.0× | 100% |
  | Top 1% | 765 | 126 | 16.5% | 4.1× | 4% |
  | Top 5% | 3,829 | 426 | 11.1% | 2.8× | 14% |
  | Top 10% | 7,658 | 671 | 8.8% | 2.2× | 22% |
  | Top 20% | 15,317 | 1,166 | 7.6% | 1.9× | 38% |
  | Top half | 38,294 | 2,233 | 5.8% | 1.5× | 73% |
  | Bottom 10% | 7,659 | 106 | 1.4% | 0.3× | 3% |

- **The strongest signals are life and title events, not renovations.** A death certificate recorded on the parcel, a court order, foreclosure paperwork, an owner whose mail has moved out of state, and a dropped homestead exemption each multiply the odds by roughly 2 to 4.
- **Roof permits are the one permit that reliably helps**, and mostly for about six months.
- **Most other permits mean the owner is staying.** Pools, solar, additions, sheds, generators and kitchens all come with a lower-than-average chance of selling.
- **Long ownership lowers the odds here.** Owners of 20+ years sell at about 0.6× the average rate. Turnover peaks at 2 to 5 years of ownership.
- This is a ranking tool, not a crystal ball. Even in the top 1%, five homes in six did not sell within the year.

## What was built

| Step | What it does | Script |
|---|---|---|
| 1 | Downloads the public files | `src/fetch.py` |
| 2 | Cleans them into tables | `src/prep.py` |
| 3 | Builds one row per home per year (2016 to today) with everything on record before that date, and whether it sold in the following 12 months | `src/panel.py` |
| 4 | Measures each signal: how much it raises the odds and how far ahead | `src/analyze.py` |
| 5 | Trains the score, backtests it, scores every home today | `src/model.py` |

`./run_all.sh` rebuilds everything in about 15 minutes. The appraiser's file is refreshed nightly, so the scores can be refreshed as often as wanted.

"Sold" means an arm's-length sale of an improved home for $10,000 or more, as qualified by the Property Appraiser. That is the stand-in for "was listed", since there is no MLS data. Family transfers, $100 deeds, bank deeds and corrective deeds do not count as sales.

## Data used, and what could not be had

| Source | What it gave | Coverage |
|---|---|---|
| Alachua County Property Appraiser, public CAMA download | Every deed with date, price, type and qualification; permits from **every** jurisdiction (county, Gainesville, the smaller cities); yearly values and homestead status; building details; current owner mailing address | Deeds: all years. Permits: 2010 to Dec 2026 (200,003). Values and homestead: 2013 to 2026 |
| Florida DOR, 2026 final roll (NAL) and sales file (SDF) | Owner mailing address as of early October 2026, property address, cross-check on sales | 2026 only (see below) |
| City of Gainesville open data, Building Permits | Finer permit types than the appraiser keeps: electrical, plumbing, gas, driveway aprons | 2011 to Feb 2023 (the dataset has not been updated since) |
| Florida DOR yearly parcel maps | Lot-boundary changes, used as the survey signal | 2016 to 2026 |

Three things came out differently from the plan:

1. **DOR posts only the current year's roll and sales file.** Earlier years (rolls back to 2002, sales files back to 2009) are free but released only on request, because of confidentiality rules on older rolls. The appraiser's file filled the gap for sales, values and homestead history. I checked the two against each other: 2025 qualified sales match 98 to 100%. What the appraiser's file does not have is each past year's owner mailing address, so the out-of-state and absentee-address signals could only be tested on a ten-week window (details below). **To fix this, email PTOTechnology@floridarevenue.com asking for Alachua County (county 11) final NAL files for 2015 to 2025.** Drop them in `data/raw/dor/extracted` and the pipeline will have a real multi-year test.
2. **The Clerk's probate case search is behind a CAPTCHA sign-in**, so I did not automate it. Probate and death signals instead come from what the Clerk records against each parcel, which the appraiser publishes: death certificates, court orders, executor deeds and wills. Death certificates are only recorded consistently from 2021 on, so that signal is measured on 2023 to 2025.
3. **The County's own permit search is login-gated**, and not needed: the appraiser's permit table already includes unincorporated-county permits.

Never used, by design: race, religion, national origin, sex, age, disability, marital or family status, veteran status, or stand-ins for them. Concretely, the senior, widow/widower, disability, blind and veteran exemption codes are dropped when the data is loaded; census block is never read; nothing is inferred from anyone's name; and the score uses no neighbourhood, ZIP or city. I tested what neighbourhood turnover would add and it added nothing measurable, so leaving it out costs nothing.

## Which signals predicted a sale

Each row compares homes with the signal on 1 January to all homes, pooled over 2016 to 2025. "Sold next 12 mo" is the share that sold in the following year. The average home sold 5.2% of the time over this period (4.1% in 2023 to 2025).

### Strongest

| Signal | Homes per year | Sold next 12 mo | vs. average | Plausible range |
|---|---|---|---|---|
| Death certificate recorded in past 12 months | 207 | 15.3% | **3.8×** | 3.1 to 4.5 |
| Court order recorded in past 12 months | 142 | 19.4% | **3.7×** | 3.3 to 4.1 |
| Foreclosure paperwork in past 12 months | 438 | 15.8% | **3.0×** | 2.8 to 3.2 |
| Roof permit in past 12 months, home not owner-occupied | 927 | 11.1% | **2.1×** | 2.0 to 2.2 |
| Death certificate 12 to 24 months ago | 131 | 8.2% | 2.0× | 1.4 to 2.8 |
| Remodel permit in past 12 months, not owner-occupied | 452 | 9.4% | 1.8× | 1.6 to 2.0 |
| Homestead exemption dropped in the last year | 1,814 | 9.3% | 1.8× | 1.7 to 1.9 |
| Condo | 7,188 | 8.7% | 1.7× | 1.6 to 1.7 |
| Not owner-occupied and owned 5+ years | 12,860 | 8.2% | 1.6× | 1.5 to 1.6 |
| Owned 2 to 5 years | 11,656 | 7.6% | 1.4× | 1.4 to 1.5 |
| Not owner-occupied (no homestead) | 23,975 | 7.4% | 1.4× | 1.4 to 1.4 |
| Roof permit in past 12 months (any home) | 3,282 | 6.7% | 1.3× | 1.2 to 1.3 |

A "court order" is an order recorded against the parcel. The appraiser's file does not say what kind; in Florida these are typically probate orders (summary administration, determination of homestead), with some divorce and guardianship orders. That is my reading, not something the data states.

With the other signals held constant, the picture holds: death certificate in the past year 4.9× the odds, court order 3.7×, foreclosure paperwork 3.2×, roof permit in the past year 1.6×, homestead dropped 1.5×, not owner-occupied 1.45×.

### Owner mailing address (provisional: ten weeks of evidence)

Owner addresses as of early October 2026, checked against sales from 7 October to 10 December 2026 (350 sales):

| Signal | Homes | vs. average | Plausible range |
|---|---|---|---|
| On the roll as owner-occupied, but mail now goes **out of state** | 387 | **11.6×** | 7.6 to 17.8 |
| Any out-of-state mailing address | 3,240 | 3.2× | 2.3 to 4.3 |
| Not owner-occupied, out-of-state mailing address | 2,853 | 2.0× | 1.4 to 3.0 |
| On the roll as owner-occupied, but mail goes elsewhere in Florida | 5,084 | 1.5× | 1.1 to 2.1 |
| Not owner-occupied, in-state mailing address elsewhere | 14,477 | 1.4× | 1.1 to 1.7 |
| Owner is a company (LLC, Inc, LP) | 4,592 | 1.1× | 0.7 to 1.7 |

The first row is the single strongest thing found: a homesteaded owner who has already changed their mailing address to another state has moved, and the house follows. It is also the thinnest evidence (21 sales), and it measures the next ten weeks rather than the next year, so the score applies it at a heavily discounted 2.5× rather than 11.6×. It needs the prior-year DOR rolls to confirm.

### Permits: what helps, what doesn't, what points the other way

| Permit in past 12 months | Homes per year | vs. average |
|---|---|---|
| Foundation repair | 73 | 1.6× |
| Roof | 3,282 | 1.3× |
| HVAC | 2,245 | 1.1× |
| Re-pipe | 274 | 1.1× (not clearly different from average) |
| Remodel / alteration | 1,948 | 1.0× |
| Windows and doors | 1,039 | 1.0× |
| Bathroom work | 216 | 0.9× |
| Kitchen work | 113 | 0.8× |
| Addition, porch or garage | 123 | 0.6× |
| Pool | 187 | 0.5× |
| Solar | 221 | 0.4× |
| Shed or accessory building | 146 | 0.35× |

- **Who pulls the permit matters more than which permit.** A roof permit on a home that is not owner-occupied is 2.1×. The same permit by an owner-occupant of 10+ years is 0.8×: they are fixing the roof to stay.
- **Kitchens and baths did not predict sales.** Only about 100 to 200 homes a year have a permit that mentions one (most kitchen and bath work is done without a dedicated permit), and those owners sold slightly less often than average.
- **Driveways: not enough data to say.** There are 179 driveway or slab permits countywide and 115 Gainesville driveway-apron permits in the whole record.
- Gainesville's finer permit types (2012 to 2022) agree: roof 1.25×; plumbing, electrical and HVAC about 1.0×; windows and doors 0.8×; gas 0.75×; solar 0.5×; generators 0.2×.

### Surveys

Private boundary surveys are not public records in Florida, so they cannot be tracked directly. What is public is the result: DOR publishes the county's parcel map every year, and a lot whose mapped area changed by more than 3% was re-surveyed, split, combined or re-platted. About 320 to 700 parcels a year change, roughly 190 of them homes.

| Signal | Homes per year | vs. average | Plausible range |
|---|---|---|---|
| Boundary changed in the past year | 184 | 1.2× | 1.0 to 1.5 |
| Boundary changed 1 to 2 years ago, not owner-occupied | 97 | 1.4× | 1.1 to 1.8 |
| Boundary changed 1 to 2 years ago | 193 | 1.1× | 0.9 to 1.4 |
| Boundary changed 2 to 3 years ago | 181 | 0.8× | 0.6 to 1.0 |

A real but small signal, and the map comes out once a year, so it is always months old. It is in the score with little weight. Two other survey traces exist that I did not use: the Clerk's index of recorded plats and maps (on a county website this session was not given access to, and searchable only by name or book and page), and permit notes, where "survey" shows up almost only on new-construction elevation checks.

### Ownership length

| Owned | Share of homes | Sold next 12 mo | vs. average |
|---|---|---|---|
| Under 2 years | 13% | 5.6% | 1.1× |
| 2 to 5 years | 16% | 7.6% | 1.4× |
| 5 to 10 years | 16% | 6.4% | 1.2× |
| 10 to 20 years | 24% | 5.8% | 1.1× |
| 20 to 30 years | 14% | 3.2% | 0.6× |
| 30+ years | 8% | 2.9% | 0.6× |
| No sale on record | 10% | 2.4% | 0.5× |

Long-time owners are not about to sell just because they have been there a long time. They become strong leads when a life event shows up: among long-time owners, a death certificate, court order, dropped homestead or mail going elsewhere is what moves them to the top of the list.

## How far ahead each signal fires

Chance of a sale in each window after the event, compared with an ordinary home over the same window. The first month is shown separately because a sale that closes within a month of a permit was almost certainly already under contract.

| Event | 0 to 1 mo | 1 to 3 mo | 3 to 6 mo | 6 to 12 mo | 12 to 24 mo | 24 to 36 mo | Sold within 3 years |
|---|---|---|---|---|---|---|---|
| Ordinary home | 1.0× | 1.0× | 1.0× | 1.0× | 1.0× | 1.0× | 15% |
| Court order recorded | 24× | 12× | 5.7× | 3.1× | 1.5× | 0.7× | 47% |
| Foreclosure paperwork | 2.4× | 3.3× | 4.0× | 3.8× | 2.0× | 1.3× | 34% |
| Death certificate recorded | 3.2× | 4.0× | 4.0× | 3.3× | 1.8× | 1.7× | 27% |
| Foundation repair permit | 4.6× | 3.1× | 3.0× | 2.0× | 1.0× | 0.6× | 24% |
| Roof permit | 6.0× | 3.2× | 2.0× | 1.4× | 0.9× | 0.8× | 20% |
| Re-pipe permit | 10× | 3.0× | 1.8× | 1.1× | 0.9× | 1.0× | 21% |
| Plumbing permit | 7.9× | 3.0× | 1.8× | 1.2× | 0.7× | 0.9× | 20% |
| HVAC permit | 2.9× | 2.0× | 1.3× | 1.1× | 1.0× | 1.0× | 18% |
| Remodel permit | 2.7× | 1.6× | 1.4× | 1.1× | 0.9× | 0.9× | 16% |
| Nominal ($0 to $100) deed | 4.4× | 1.5× | 1.3× | 1.3× | 1.1× | 1.1× | 19% |
| Windows and doors permit | 0.9× | 1.2× | 1.3× | 1.1× | 0.9× | 0.9× | 15% |
| Kitchen work | 0.0× | 0.8× | 0.9× | 1.2× | 0.7× | 0.6× | 11% |
| Pool permit | 3.4× | 0.7× | 0.2× | 0.4× | 0.5× | 0.9× | 10% |
| Solar permit | 0.2× | 0.2× | 0.1× | 0.3× | 0.5× | 0.5× | 6% |

Typical lead times, looking back from each sale:

| Event | Median time before the sale | Middle half of cases |
|---|---|---|
| Court order | 5 months | 2 to 14 months |
| Re-pipe or plumbing permit | 8 months | 2 to 22 months |
| Foundation repair | 8 months | 4 to 18 months |
| Roof permit | 9 months | 3 to 21 months |
| Death certificate | 10 months | 5 to 19 months |
| Foreclosure paperwork | 11 months | 6 to 22 months |
| Remodel permit | 14 months | 5 to 24 months |
| HVAC permit | 15 months | 6 to 25 months |

What this means in practice:

- **Repair permits are a short fuse.** Roof, plumbing, re-pipe and HVAC lift is concentrated in the first three to six months, and a good part of it is inspection repairs done while the home is already under contract. A quarter of roof permits that precede a sale were pulled within three months of closing. After a year a roof permit means slightly *less* chance of selling than average. To use permits, the list has to be refreshed monthly and acted on quickly.
- **Death and foreclosure are a long fuse.** The lift is still 3 to 4× six to twelve months out and nearly 2× in the second year. These give time to build a relationship.
- **Homestead drops** are recorded once a year, so they cannot be timed by month: 9.3% of those homes sell during the following year.
- 31% of all homes that sold had some renovation permit in the three years before the sale (18% had a roof permit), so permits are common before a sale. They are just nearly as common on homes that do not sell.

## How good is the score

The score combines about 135 facts per home (ownership length and price history, occupancy history, title events, permits by type and age, value and size).

**Last year (2025), the headline test:** see the table at the top. Top tenth 8.8% against bottom tenth 1.4%, a six-fold spread.

Three honest qualifiers:

1. **Some of those sales were already on the market on scoring day.** Leaving out every sale that closed in the first 90 days of 2025, the top 1% still sold at 10.8% against 3.2% for all homes (3.4×) and the top 10% at 2.1×. So most of the ranking power is genuine early warning.
2. **A second, independent year agrees.** Scoring on 1 January 2026 and checking sales through 10 December 2026: top 1% sold at 21.5% (5.8×), top 10% at 9.4% (2.5×), and the top 20% caught 41% of sales.
3. **The mailing-address signals were not part of either backtest** because past addresses are not available. They are added to today's scores at a discount, so today's list has not been fully tested in its exact form.

Against simple rules of thumb on the same 2025 test:

| Approach | Top 10% vs. average | Share of sales caught by top 20% |
|---|---|---|
| "Recent permit" list | 1.2× | 22% |
| "Absentee owner" list | 1.4× | 27% |
| "Owned 2 to 5 years" list | 1.5× | 30% |
| **First Look score** | **2.2×** | **38%** |

Where the power comes from: mostly ownership length, price paid against current value, and occupancy history, which separate the broad middle of the list. Title events (death, court order, foreclosure) are rare but decide who is in the top 1 to 5%; removing them drops the top-5% lift from 2.8× to 2.5×. Removing all permits, or the survey signal, changes the yearly backtest by less than run-to-run noise. Permits matter for the few hundred homes that have a fresh one, not for the ranking as a whole.

## Today's scores

`output/scores_current.csv` has one row per home: parcel, address, type, score (0 to 100), estimated chance of selling in the next 12 months, how many times the average that is, and up to three plain-English reasons.

| Tier | Homes | Average chance | Expected sales in 12 months |
|---|---|---|---|
| Top 1% | 746 | 18.7% | about 140 |
| 95 to 99 | 3,138 | 10.1% | about 320 |
| 90 to 95 | 3,923 | 7.8% | about 300 |
| 80 to 90 | 7,846 | 6.4% | about 500 |
| 50 to 80 | 23,537 | 4.5% | about 1,060 |
| Bottom half | 39,229 | 2.0% | about 800 |

The top 1% is 71% single-family, 24% condo, 5% mobile home (condos are 9% of all homes). The most common reasons there: not owner-occupied, recent deed activity, owned 1 to 8 years, death certificate recorded, out-of-state owner, foreclosure paperwork, homestead dropped.

**The per-home score file is deliberately not in the git repository**, because the repository is public and the file pairs addresses with things like "death certificate recorded". It is rebuilt by `./run_all.sh`.

## Caveats

- Sales stand in for listings. Homes that listed and did not sell look like non-events, and off-market sales look like listings.
- The 2023 to 2026 market is slow (about 4% of homes sell a year, against 5.7 to 6.8% in 2018 to 2021). The estimated chances are anchored to the most recent 12 months and will read low if the market speeds up. The ranking is less affected.
- Death-certificate evidence covers only three years, and the owner-address evidence ten weeks.
- A home just bought out of foreclosure or well under appraised value scores high as a likely investor resale. Those may not be the owner-occupant leads wanted; the "bought within the past year" reason makes them easy to filter.
- Scores were built from annual snapshots. Short-fuse signals would be captured better by monthly snapshots.

## Suggested next steps

1. Request the 2015 to 2025 DOR rolls (free, by email) to properly test and weight the mailing-address signals. This is the biggest likely improvement.
2. Refresh monthly, and move the model to monthly snapshots with a 3 to 6 month horizon so fresh roof, plumbing and foundation permits count at full strength.
3. Ask the Clerk for a bulk probate case index by public records request, to see probate filings before any instrument is recorded against the parcel.
4. If MLS data ever becomes available, re-run the backtest against listings instead of sales.

## Output files

| File | Contents |
|---|---|
| `output/signal_lifts.csv` | Every signal tested, with counts, sale rates, lift and range |
| `output/adjusted_odds.csv` | Signals with the others held constant |
| `output/lead_time_windows.csv` | Sale chance by window after each event |
| `output/lead_time_sellers.csv` | Looking back from each sale |
| `output/owner_address_test.csv`, `owner_address_addon.csv` | Mailing-address test and the discounted multipliers used |
| `output/backtest_2025*.csv`, `backtest_2026_ytd.csv` | Backtest tables |
| `output/feature_importance.csv`, `score_tiers_current.csv`, `model_summary.json` | Model details |
| `output/scores_current.csv` | Today's score for every home (not in git) |
