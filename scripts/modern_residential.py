"""Derive the small Vilnius apartment age index from two local public downloads."""

import argparse
import csv
from collections import Counter
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile


OUTPUT = Path(__file__).resolve().parents[1] / "configs" / "vilnius-modern-residential.json"
DATALAB = "https://get.data.gov.lt/datasets/gov/datalab/ntr_gyvenamieji_pastatai/GyvenamojoPastatoAtributas/:format/csv?sav_kodas=%2213%22"
POINTS = "https://data.gov.lt/datasets/2838/distribution/16085/download/"


def source(path, endpoint, dates):
    if len(dates) != 1:
        raise ValueError(f"Expected a single release date in {path}")
    return dict(date=date.fromisoformat(next(iter(dates))).isoformat(),
                endpoint=endpoint, sha256=sha256(path.read_bytes()).hexdigest())


def derive(residential, points):
    counts, dates, candidates = Counter(), set(), {}
    with residential.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["sav_kodas"] != "13":
                raise ValueError("Use the Vilnius city extract (sav_kodas 13)")
            stamp = row["atnaujinimo_laikas"][:10]
            dates.add(stamp)
            key = row["obj_kodas"]
            counts[key] += 1
            year = int(row["statybos_pabaigos_metai"] or 0)
            floors = float(row["aukstu_skaicius"] or 0)
            if (not key or not 2010 <= year <= int(stamp[:4]) or int(row["statybos_pradzios_metai"] or 0) > year
                    or row["rekonstravimo_pradzios_metai"] or row["rekonstravimo_pabaigos_metai"]
                    or row["baigtumo_procentas"] != "100" or not 4 <= floors <= 100 or not floors.is_integer()):
                continue
            candidates[key] = (year, int(floors), int(row["obje_tipas"]))
    with ZipFile(points) as archive:
        member, = [name for name in archive.namelist() if name.endswith(".json")]
        with archive.open(member) as stream:
            geo = json.load(stream)
    if not geo["crs"]["properties"]["name"].endswith(":3346"):
        raise ValueError("Expected Vilnius building points in EPSG:3346")
    unique = Counter(f["properties"]["unikalus_nr"] for f in geo["features"])
    records, point_dates = {}, set()
    for feature in geo["features"]:
        props = feature["properties"]
        if props["sav_kodas"] != 13 or feature["geometry"]["type"] != "Point":
            raise ValueError("Expected Vilnius city building points")
        point_dates.add(props["formavimo_data"])
        key = props["unikalus_nr"]
        if key not in candidates or counts[key] != 1 or unique[key] != 1 or props["pask_tipas"] != 140:
            continue
        year, floors, kind = candidates[key]
        if props["aukstu_skaicius"] != floors or props["obje_tipas"] != kind:
            continue
        x, y = feature["geometry"]["coordinates"][:2]
        records[key] = [year, floors, round(x, 3), round(y, 3)]
    if not records:
        raise ValueError("No matching apartment records. Check the extracts and their schemas.")
    return dict(source=dict(name="Valstybės duomenų agentūra · DataLab residential buildings",
                            url="https://data.gov.lt/datasets/3916/", license="CC BY 4.0",
                            **source(residential, DATALAB, dates)),
                registry=dict(name="Registrų centras · Vilnius building points",
                              url="https://data.gov.lt/datasets/2838/", license="CC BY 4.0",
                              **source(points, POINTS, point_dates)),
                method="Unique matching object number, type and storeys. Completed apartments from 2010, "
                       "at least four storeys and no recorded reconstruction. The facade style is illustrative.",
                fields=["completion_year", "storeys", "easting_3346_m", "northing_3346_m"],
                records=dict(sorted(records.items())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--residential", type=Path, required=True, help=DATALAB.replace("%", "%%"))
    parser.add_argument("--points", type=Path, required=True, help=POINTS)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--check", action="store_true", help="Compare the existing profile without writing")
    args = parser.parse_args()
    profile = derive(args.residential, args.points)
    if args.check:
        if json.loads(args.output.read_bytes()) != profile:
            raise SystemExit("The apartment index differs from the supplied source files")
    else:
        args.output.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(profile['records'])} apartment records in {args.output}")


if __name__ == "__main__":
    main()
