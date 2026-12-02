"""Check a running development UI and its API proxy against the generated fixture."""
import argparse
import json
from urllib.request import urlopen

from generate_synthetic_pedigree import fixture


def check(base):
    with urlopen(f"{base}/", timeout=10) as response:
        html = response.read().decode()
        if 'id="root"' not in html:
            raise SystemExit("The development web shell did not load")
    for route in ("/api/readyz", "/api/v1/demo/pedigree"):
        with urlopen(base + route, timeout=10) as response:
            data = json.load(response)
        if route.endswith("/pedigree") and data != fixture():
            raise SystemExit("The API returned an unexpected pedigree")
    people = len(data["persons"])
    relationships = len(data["relationships"])
    print(f"Development UI and API ready: {people} synthetic people, {relationships} relationships")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:5173")
    check(parser.parse_args().base.rstrip("/"))
