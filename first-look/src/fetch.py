"""Download the public source files. No logins, no paid data, no CAPTCHA-gated pages.

Sources
  1. Alachua County Property Appraiser nightly CAMA export (linked from acpafl.org
     "Download CAMA Data"): parcels, owners, full sales/deed history, permits from
     every jurisdiction in the county, yearly values and exemptions.
  2. Florida DOR Property Tax Oversight data portal: current-year NAL (roll) and
     SDF (sales) files for county 11 (Alachua). DOR posts only the current year;
     prior years are released on request to PTOTechnology@floridarevenue.com.
     Drop any prior-year NAL/SDF csv into data/raw/dor/extracted and re-run.
  3. City of Gainesville open data (Socrata) "Building Permits" p798-x3nx,
     public-domain licence, robots.txt crawl-delay 1s (we wait 2s between calls).

  4. Florida DOR yearly parcel maps for Alachua ("Map Data" folder, same portal; unlike
     the rolls, every year since 2005 is posted). Used to spot lot-boundary changes as a
     stand-in for surveys, which are private documents and not themselves public record.

Not fetched: Alachua Clerk of Court online court records (probate case search).
That site requires a CAPTCHA sign-in, so it is not automated here. Probate and
death signals instead come from the instruments the Clerk records against each
parcel (death certificates, court orders, executor deeds), which the appraiser
publishes in the sales/transfer file.
"""
import sys
import time
import urllib.request
import zipfile

from common import RAW

UA = "Mozilla/5.0 (compatible; first-look-research/0.1)"
PAUSE = 2.0


def get(url: str, dest, timeout=900, tries=3):
    dest.parent.mkdir(parents=True, exist_ok=True)
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r, open(dest, "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            print(f"ok  {dest.name}  {dest.stat().st_size:,} bytes")
            time.sleep(PAUSE)
            return
        except Exception as e:  # noqa: BLE001
            print(f"retry {i + 1} {url}: {e}", file=sys.stderr)
            time.sleep(15 * (i + 1))
    raise SystemExit(f"failed: {url}")


def unzip(path, into):
    into.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path) as z:
        z.extractall(into)


def main(year="2026"):
    get("https://s3.amazonaws.com/acpa.cama/ACPA_CAMAData.zip", RAW / "acpa" / "ACPA_CAMAData.zip")
    unzip(RAW / "acpa" / "ACPA_CAMAData.zip", RAW / "acpa" / "extracted")

    base = ("https://floridarevenue.com/property/dataportal/Documents/PTO%20Data%20Portal/"
            "Tax%20Roll%20Data%20Files")
    for kind in ("NAL", "SDF"):
        z = RAW / "dor" / f"{kind}{year}.zip"
        get(f"{base}/{kind}/{year}F/Alachua%2011%20Final%20{kind}%20{year}.zip", z)
        unzip(z, RAW / "dor" / "extracted")

    cols = "permit,classification,parcel,submit,issue,address,type,subtype"
    for off in (0, 50000, 100000):
        get("https://data.cityofgainesville.org/resource/p798-x3nx.csv"
            f"?$select={cols}&$order=permit&$limit=50000&$offset={off}",
            RAW / "gainesville" / f"permits_{off}.csv", timeout=300)


    maps = "https://floridarevenue.com/property/dataportal/Documents/PTO%20Data%20Portal/Map%20Data"
    for y in range(2016, int(year) + 1):
        name = (f"{y}F%20PIN/alachua_{y}pin.zip" if y >= 2024 else f"alachua_{y}pin.zip" if y >= 2018 else "Alachua_pin.zip")
        z = RAW / "dor_maps" / f"pin_{y}.zip"
        if not z.exists():
            get(f"{maps}/{y}F/{name}", z)
        unzip(z, RAW / "dor_maps" / f"x{y}")


if __name__ == "__main__":
    main(*sys.argv[1:])
