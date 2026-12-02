"""Recreate markers.tsv from UCSC's hg19 cytoband and dbSNP build 151 annotations.

Only needed for a source refresh. Normal fixture generation reads the frozen TSV.
Usage: python3 panel_source.py > /tmp/wallachia-markers.tsv
"""
import csv
import json
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

API = "https://api.genome.ucsc.edu/getData/track"
AUTOSOMES = range(1, 23)
SITES_PER_WINDOW = 28
TRACK_DATES = {"cytoBand": "2009-06-12T09:28:09", "snp151Common": "2018-04-15T22:03:25"}


def fetch(track, **region):
    url = API + "?" + urlencode({"genome": "hg19", "track": track, **region})
    for attempt in range(3):
        try:
            with urlopen(url, timeout=35) as response:
                result = json.load(response)
            break
        except (HTTPError, URLError, TimeoutError) as error:
            if attempt == 2 or isinstance(error, HTTPError) and error.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(2 ** (attempt + 1))
    if result["dataTime"] != TRACK_DATES[track]:
        raise ValueError(f"{track} source revision changed; review before refreshing")
    return result[track]


def centers(bands):
    # Space windows across conventionally stained chromosome bands, avoiding
    # centromeres, stalks and large heterochromatic regions.
    intervals = sorted((b["chromStart"], b["chromEnd"]) for b in bands
                       if b["gieStain"].startswith(("gpos", "gneg")))
    total = sum(end - start for start, end in intervals)
    for eighth in (1, 3, 5, 7):
        offset = eighth * total // 8
        for start, end in intervals:
            if offset < end - start:
                yield start + offset
                break
            offset -= end - start


def select_sites(records):
    sites = {}
    for row in records:
        bases = row["observed"].split("/")
        ref = row["refUCSC"]
        if (row["class"] == "single" and row["strand"] == "+" and not row["exceptions"]
                and row["chromStart"] + 1 == row["chromEnd"]
                and re.fullmatch(r"rs[0-9]+", row["name"]) and ref == row["refNCBI"]
                and len(bases) == len(set(bases)) == 2 and set(bases) <= set("ACGT") and ref in bases):
            pos = row["chromEnd"]  # UCSC is 0-based, half-open; the final base is 1-based here.
            sites.setdefault(pos, []).append((row["name"], pos, ref, next(b for b in bases if b != ref)))
    unique = [items[0] for _, items in sorted(sites.items()) if len(items) == 1]
    if len(unique) < SITES_PER_WINDOW:
        return []
    return [unique[i * (len(unique) - 1) // (SITES_PER_WINDOW - 1)] for i in range(SITES_PER_WINDOW)]


def main():
    bands = fetch("cytoBand")
    rows = []
    for chromosome in AUTOSOMES:
        chrom = f"chr{chromosome}"
        for center in centers(bands[chrom]):
            for radius in (60000, 250000, 1000000):
                variants = fetch("snp151Common", chrom=chrom, start=center-radius, end=center+radius)
                selected = select_sites(variants)
                if selected:
                    rows.extend((rsid, chromosome, pos, ref, alt) for rsid, pos, ref, alt in selected)
                    break
            else:
                raise ValueError(f"Too few eligible sites near {chrom}:{center}")
    if len(rows) != 2464 or len({r[0] for r in rows}) != len(rows):
        raise ValueError("Unexpected marker count or duplicate rsID")
    out = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    out.writerow(("rsid", "chromosome", "position", "ref", "alt"))
    out.writerows(rows)


if __name__ == "__main__":
    main()
