"""List which data files from SPEC.md section 3 are present or missing.

Only lists file names. Never opens the TIFF stacks. Always exits 0.
Run from anywhere: python scripts/check_data.py
"""

from pathlib import Path
import sys

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data"

# (taxon, dlc_id, media_id) from SPEC.md section 2
SPECIMENS = [
    ("GMOH", "3185", "000016940"),
    ("HGG", "1353", "000035407"),
    ("LCAT", "6848", "000020293"),
    ("MMUR", "7019", "000020937"),
    ("LTAR", "1902", "000039783"),
]

DLC_PATTERNS = [
    "DataRecord_3_DLC_Weight_File_05Feb2019.csv",
    "DataRecord_2_DLC_Animal_List_05Feb2019.csv",
    "README_for_DataRecord_2*.docx",
    "README_for_DataRecord_3*.docx",
]

TIFF_SUFFIXES = {".tif", ".tiff"}

counts = {"PRESENT": 0, "MISSING": 0}


def report(present, label, detail=""):
    status = "PRESENT" if present else "MISSING"
    counts[status] += 1
    print(f"{status:8s} {label}{('  [' + detail + ']') if detail else ''}")


def rel(path):
    return str(path.relative_to(REPO))


def glob_names(folder, pattern):
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.glob(pattern) if not p.name.startswith("."))


def count_tiffs(folder):
    """Count TIFF files recursively by name only."""
    return sum(
        1
        for p in folder.rglob("*")
        if p.suffix.lower() in TIFF_SUFFIXES and not p.name.startswith(".")
    )


def main():
    print(f"Data check for {DATA}")

    print("\n3a. DLC records (data/dlc/)")
    dlc = DATA / "dlc"
    for pattern in DLC_PATTERNS:
        hits = glob_names(dlc, pattern)
        if hits:
            report(True, rel(hits[0]))
        else:
            report(False, f"data/dlc/{pattern}")

    print("\n3b. Scans (data/scans/<TAXON>_<DLCID>/)")
    for taxon, dlc_id, media_id in SPECIMENS:
        name = f"{taxon}_{dlc_id}"
        folder = DATA / "scans" / name
        base = f"data/scans/{name}"
        report(folder.is_dir(), f"{base}/")

        manifests = glob_names(folder, "media-manifest-*.csv")
        if manifests:
            report(True, rel(manifests[0]), f"{len(manifests)} manifest csv")
        else:
            report(False, f"{base}/media-manifest-*.csv")

        pdfs = glob_names(folder, "*.pdf")
        if pdfs:
            report(True, rel(pdfs[0]), "usage agreement")
        else:
            report(False, f"{base}/<usage agreement>.pdf")

        media = [p for p in glob_names(folder, f"Media {media_id}*") if p.is_dir()]
        n_tiff = count_tiffs(folder) if folder.is_dir() else 0
        media_label = rel(media[0]) + "/" if media else f"{base}/Media {media_id} - .../"
        report(bool(media) and n_tiff > 0, media_label, f"TIFF count = {n_tiff}")

    print("\n3c. Landmarks (data/landmarks/)")
    for taxon, dlc_id, _ in SPECIMENS:
        for rnd in ("r1", "r2"):
            path = DATA / "landmarks" / f"{taxon}_{dlc_id}_{rnd}.mrk.json"
            report(path.is_file(), rel(path))

    total = counts["PRESENT"] + counts["MISSING"]
    print(f"\nSUMMARY: {counts['PRESENT']} present, {counts['MISSING']} missing, {total} checked")
    return 0


if __name__ == "__main__":
    main()
    sys.exit(0)
