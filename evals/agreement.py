"""Compares your own labels with the judge's: python -m evals.agreement

First open labels.csv in the newest results folder and write yes or no beside each claim.
"""

import csv
import json
import sys

from evals.run import RESULTS


def main() -> None:
    """Print how often the judge agrees with you, and list every disagreement."""
    folders = [f for f in sorted(RESULTS.iterdir()) if (f / "labels.csv").exists() and not f.name.endswith("_fake")]
    if not folders:
        sys.exit("No results yet. Run python -m evals.run first.")
    folder = folders[-1]
    judge = {int(k): v for k, v in json.loads((folder / "judge_labels.json").read_text()).items()}
    with (folder / "labels.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = [(int(r[0]), r[1], r[3].strip().lower()) for r in list(csv.reader(file))[1:]]
    labelled = [(n, claim, label in {"yes", "y"}) for n, claim, label in rows if label in {"yes", "y", "no", "n"}]
    if len(labelled) < 10:
        sys.exit(f"You have labelled {len(labelled)} claims. The brief asks for at least 10. The file is {folder / 'labels.csv'}")
    different = [(claim, mine) for n, claim, mine in labelled if judge[n] != mine]
    share = 100 * (len(labelled) - len(different)) / len(labelled)
    print(f"The judge agrees with you on {len(labelled) - len(different)} of {len(labelled)} claims ({share:.0f}%). Copy this into EVAL.md.")
    for claim, mine in different:
        print(f"- You said {'supported' if mine else 'not supported'}: {claim}")


if __name__ == "__main__":
    main()
