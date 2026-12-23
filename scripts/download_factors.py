"""Build data/factors.csv from Ken French's data library:  python scripts/download_factors.py

Monthly Fama-French five factors, momentum and the one-month Treasury bill rate (RF), as decimals.
Like prices, the data is not committed.
"""
import io
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

from lowrisk.factors import parse_french

SITE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
FILES = ["F-F_Research_Data_5_Factors_2x3_CSV.zip", "F-F_Momentum_Factor_CSV.zip"]


def fetch(name):
    with zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(SITE + name).read())) as z:
        return parse_french(z.read(z.namelist()[0]).decode("latin-1"))


if __name__ == "__main__":
    factors = pd.concat([fetch(name) for name in FILES], axis=1, join="inner")
    Path("data").mkdir(exist_ok=True)
    factors.to_csv("data/factors.csv", index_label="date")
    print(f"{len(factors)} months, {factors.index[0].date()} to {factors.index[-1].date()}: {', '.join(factors)}")
