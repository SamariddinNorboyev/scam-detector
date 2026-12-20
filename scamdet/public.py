"""Prepare the two public message sets for experiments 7 and 8:  python -m scamdet.public

Both sets were made by other people. They are reused, and docs/DISCLOSURE.md
says so. They are used for training in two experiments only and are never part
of the check set or the test set.

    python -m scamdet.public --download    fetch the files from Hugging Face, then convert
    python -m scamdet.public               convert files already in data/public/raw/

Converted files are data/public/<name>.csv with the columns text and label
(scam or normal). The texts are masked like the collected messages, repeats
are dropped, and of a link only the fact that it was there is kept (see
generic_links).

What was found in the files on 11 Dec 2026:

* uzbek_spam: 2,000 rows written by a language model. Its "spam" is wider than
  our "scam": it includes plain adverts and channel invitations, which our
  labelling rules call normal.
* uz_ru_phishing: 100,000 rows that are a few templates repeated. Every
  phishing row has a link and no legitimate row has one.

In both sets only the scam class carries links, so a model trained on them
alone learns "a link means scam". That is what experiment 7 measures.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import ssl
import urllib.request
from collections import Counter
from pathlib import Path

from .data import PUBLIC_DIR
from .masking import mask_text
from .text import clean

URL = "https://huggingface.co/datasets/{repo}/resolve/main/{file}"
MAX_DOWNLOAD = 300 * 1024 * 1024  # stop a download that is larger than this

SOURCES = {
    "uzbek_spam": {
        "repo": "sukhrobnurali/uzbek_spam_dataset", "licence": "MIT",
        "files": ("train.jsonl", "test.jsonl"),
    },
    "uz_ru_phishing": {
        "repo": "Bektemir96az96/Uzbek_and_Russian_Phishing_dataset", "licence": "Apache-2.0",
        "files": ("phishing_legitimate_dataset.csv",),
    },
}


_LINK_WORD_RE = re.compile(r"\[link\]", re.IGNORECASE)
_SITE_RE = re.compile(r"<URL:(?!(?:t\.me(?:/[+@])?|tg)>)[^<>\s/]*(/\*\.[a-z0-9]+)?>")


def generic_links(masked_text: str) -> str:
    """Keep that a link was there and drop the made-up site.

    Both sets were generated, and so were their links: one writes "[link]" or
    example.com, the other uses random site names with random endings. In real
    messages the ending of a site is a useful sign, so the made-up ones are
    removed here instead of being learnt. Telegram links stay as they are.

    >>> generic_links("Bosing: [link] yoki <URL:example.com>, kanal: <URL:t.me/@>")
    'Bosing: <URL> yoki <URL>, kanal: <URL:t.me/@>'
    >>> generic_links("<URL:rao.biz/*.apk>")
    '<URL:/*.apk>'
    """
    text = _LINK_WORD_RE.sub("<URL>", masked_text)
    return _SITE_RE.sub(lambda match: f"<URL:{match.group(1)}>" if match.group(1) else "<URL>", text)


def _https_context() -> ssl.SSLContext:
    """The certificates used to check the site we download from.

    Python from python.org on macOS comes without a certificate list, so the
    one installed together with aiogram (certifi) is used when it is there.
    The check itself is never switched off.
    """
    try:
        import certifi
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())


def download(raw: Path) -> None:
    context = _https_context()
    for name, source in SOURCES.items():
        for file in source["files"]:
            target = raw / name / file
            if target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            request = urllib.request.Request(
                URL.format(repo=source["repo"], file=file), headers={"User-Agent": "python-urllib"}
            )
            print(f"Downloading {source['repo']} / {file} ...")
            with urllib.request.urlopen(request, timeout=60, context=context) as response:
                data = response.read(MAX_DOWNLOAD + 1)
            if len(data) > MAX_DOWNLOAD:
                raise SystemExit(f"{file} is larger than expected. Nothing was saved.")
            target.write_bytes(data)


def read_spam_jsonl(path: Path) -> list[tuple[str, str]]:
    """Lines like {"text": "...", "label": "spam"} or "normal"."""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            rows.append((str(row.get("text", "")), "scam" if row.get("label") == "spam" else "normal"))
    return rows


def read_phishing_csv(path: Path, phishing_label: str = "0") -> list[tuple[str, str]]:
    """Columns text and label, where the label is a number.

    The dataset page does not say which number is which. In the file of
    11 Dec 2026 all 50,000 rows with 0 are phishing texts with a link and all
    50,000 rows with 1 are order and reminder texts without one, so 0 is
    phishing. If the file ever changes, ``--phishing-label 1`` swaps them.
    """
    with path.open(newline="", encoding="utf-8") as handle:
        return [
            (row.get("text") or "", "scam" if str(row.get("label")).strip() == phishing_label else "normal")
            for row in csv.DictReader(handle)
        ]


def convert(raw: Path, out: Path, phishing_label: str = "0") -> dict[str, Counter]:
    """Write one masked CSV per public set, each different message once.

    Returns the label counts of what was written.
    """
    found = {}
    for name, source in SOURCES.items():
        rows = []
        for file in source["files"]:
            path = raw / name / file
            if not path.exists():
                continue
            rows += read_spam_jsonl(path) if file.endswith(".jsonl") else read_phishing_csv(path, phishing_label)
        seen, different = set(), []
        for text, label in rows:
            if not text.strip():
                continue
            text = generic_links(mask_text(text))
            key = clean(text)
            if key not in seen:
                seen.add(key)
                different.append((text, label))
        if not different:
            continue
        out.mkdir(parents=True, exist_ok=True)
        with (out / f"{name}.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["text", "label"])
            writer.writerows(different)
        found[name] = Counter(label for _, label in different)
        links = Counter(label for text, label in different if "<URL" in text)
        print(f"{name}: {len(rows)} rows, {len(different)} different after cleaning, {dict(found[name])}"
              f"  (licence {source['licence']}, {source['repo']})")
        print(f"   with a link: {links['scam']} of the scam ones, {links['normal']} of the normal ones")
        if links["normal"] > links["scam"]:
            print("   The normal ones carry more links than the scam ones. Are the labels swapped?")
        for label in ("scam", "normal"):
            for text, _ in [row for row in different if row[1] == label][:2]:
                print(f"   {label:6} | {text[:110]}")
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare the public message sets.")
    parser.add_argument("--download", action="store_true", help="fetch the files from Hugging Face first")
    parser.add_argument("--phishing-label", default="0", choices=("0", "1"),
                        help="which number means phishing in the second set (default 0)")
    args = parser.parse_args()
    raw = PUBLIC_DIR / "raw"
    if args.download:
        download(raw)
    if not convert(raw, PUBLIC_DIR, args.phishing_label):
        print(f"No files found in {raw}. Run:  python -m scamdet.public --download")
    else:
        print("Check the examples above: are the ones marked scam really scam?")


if __name__ == "__main__":
    main()
