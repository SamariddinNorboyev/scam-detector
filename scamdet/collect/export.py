"""Write the collected data to CSV files:  python -m scamdet.collect.export

data/raw/messages.csv  one row per unique message, with its final label
data/raw/labels.csv    one row per label, to measure agreement between people

Messages set aside for review (personal data) are left out.
"""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

from ..config import ROOT, load_config
from .storage import Storage

OUT_DIR = ROOT / "data" / "raw"


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def export(db: Storage, out_dir: Path = OUT_DIR) -> Counter:
    messages, labels = db.export_rows()
    write_csv(
        out_dir / "messages.csv", messages,
        ["id", "text", "label", "scam_type", "n_labels", "labels", "n_senders",
         "file_ext", "fwd_kind", "orig_date", "collected"],
    )
    write_csv(out_dir / "labels.csv", labels, ["message_id", "labeller", "label", "scam_type"])
    return Counter(row["label"] for row in messages)


def main() -> None:
    db = Storage(load_config().db_path)
    counts = export(db)
    print(f"Wrote {sum(counts.values())} messages to {OUT_DIR}")
    for label in ("scam", "normal", "disputed", "unlabelled"):
        print(f"  {label}: {counts[label]}")


if __name__ == "__main__":
    main()
