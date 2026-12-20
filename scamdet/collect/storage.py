"""SQLite storage for collected messages and their labels.

What is stored about a person: a code made from their Telegram id with a
secret key (the id itself is never stored), their language and the time they
agreed. Team members also store the first name shown in reports.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

LABELS = ("scam", "normal")
SCAM_TYPES = ("apk", "prize", "bank", "state", "job", "vote", "money", "other")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS contributors (
    id INTEGER PRIMARY KEY,
    user_key TEXT NOT NULL UNIQUE,
    lang TEXT NOT NULL DEFAULT 'uz',
    consent_at TEXT,
    consent_version INTEGER,
    is_team INTEGER NOT NULL DEFAULT 0,
    team_name TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY,
    text TEXT NOT NULL,
    norm_hash TEXT NOT NULL UNIQUE,
    file_ext TEXT,
    fwd_kind TEXT,
    orig_date TEXT,
    needs_review INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS submissions (
    message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    contributor_id INTEGER NOT NULL REFERENCES contributors(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    PRIMARY KEY (message_id, contributor_id)
);
CREATE TABLE IF NOT EXISTS labels (
    message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    contributor_id INTEGER NOT NULL REFERENCES contributors(id) ON DELETE CASCADE,
    label TEXT NOT NULL CHECK (label IN ('scam', 'normal')),
    scam_type TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (message_id, contributor_id)
);
CREATE TABLE IF NOT EXISTS skips (
    message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    contributor_id INTEGER NOT NULL REFERENCES contributors(id) ON DELETE CASCADE,
    PRIMARY KEY (message_id, contributor_id)
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

# Messages a team member can still label: not labelled or skipped by them,
# not set aside for review, and either disputed or with fewer than two labels.
_QUEUE = """
WITH counted AS (
    SELECT m.id, m.text,
           (SELECT COUNT(*) FROM labels l WHERE l.message_id = m.id) AS n_labels,
           (SELECT COUNT(DISTINCT l.label) FROM labels l WHERE l.message_id = m.id) AS n_kinds
    FROM messages m
    WHERE m.needs_review = 0
      AND NOT EXISTS (SELECT 1 FROM labels l
                      WHERE l.message_id = m.id AND l.contributor_id = :cid)
      AND NOT EXISTS (SELECT 1 FROM skips s
                      WHERE s.message_id = m.id AND s.contributor_id = :cid)
)
SELECT id, text, n_labels, n_kinds FROM counted
WHERE n_kinds = 2 OR n_labels < 2
ORDER BY (n_kinds = 2) DESC, n_labels DESC, id
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def resolve(scam_votes: int, normal_votes: int) -> str:
    """The label a message ends up with, from the votes it received."""
    if scam_votes > normal_votes:
        return "scam"
    if normal_votes > scam_votes:
        return "normal"
    return "disputed" if scam_votes else "unlabelled"


class Storage:
    def __init__(self, path: Path | str) -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(_SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # --- people -----------------------------------------------------------

    def find_contributor(self, user_key: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM contributors WHERE user_key = ?", (user_key,)
        ).fetchone()

    def contributor(self, user_key: str, lang: str = "uz") -> sqlite3.Row:
        """Return the person's row, creating it on first contact."""
        row = self.find_contributor(user_key)
        if row is None:
            self.conn.execute(
                "INSERT INTO contributors (user_key, lang, created_at) VALUES (?, ?, ?)",
                (user_key, lang, now_iso()),
            )
            self.conn.commit()
            row = self.find_contributor(user_key)
        return row

    def set_lang(self, cid: int, lang: str) -> None:
        self.conn.execute("UPDATE contributors SET lang = ? WHERE id = ?", (lang, cid))
        self.conn.commit()

    def give_consent(self, cid: int, version: int) -> None:
        self.conn.execute(
            "UPDATE contributors SET consent_at = ?, consent_version = ? WHERE id = ?",
            (now_iso(), version, cid),
        )
        self.conn.commit()

    def make_team(self, cid: int, name: str) -> None:
        self.conn.execute(
            "UPDATE contributors SET is_team = 1, team_name = ? WHERE id = ?", (name, cid)
        )
        self.conn.commit()

    def forget(self, cid: int) -> int:
        """Delete everything a person sent and their record. Returns messages removed."""
        before = self.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        self.conn.execute("DELETE FROM labels WHERE contributor_id = ?", (cid,))
        self.conn.execute("DELETE FROM skips WHERE contributor_id = ?", (cid,))
        self.conn.execute("DELETE FROM submissions WHERE contributor_id = ?", (cid,))
        self.conn.execute(
            "DELETE FROM messages WHERE id NOT IN (SELECT message_id FROM submissions)"
        )
        self.conn.execute("DELETE FROM contributors WHERE id = ?", (cid,))
        self.conn.commit()
        return before - self.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]

    # --- messages ---------------------------------------------------------

    def add_submission(
        self,
        cid: int,
        text: str,
        norm_hash: str,
        file_ext: str | None = None,
        fwd_kind: str | None = None,
        orig_date: str | None = None,
    ) -> tuple[int, bool]:
        """Save a message, or attach the sender to the copy we already have.

        Returns (message id, True if the text is new).
        """
        row = self.conn.execute(
            "SELECT id FROM messages WHERE norm_hash = ?", (norm_hash,)
        ).fetchone()
        is_new = row is None
        if is_new:
            cursor = self.conn.execute(
                "INSERT INTO messages (text, norm_hash, file_ext, fwd_kind, orig_date, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (text, norm_hash, file_ext, fwd_kind, orig_date, now_iso()),
            )
            mid = cursor.lastrowid
        else:
            mid = row["id"]
        self.conn.execute(
            "INSERT OR IGNORE INTO submissions (message_id, contributor_id, created_at)"
            " VALUES (?, ?, ?)",
            (mid, cid, now_iso()),
        )
        self.conn.commit()
        return mid, is_new

    def message(self, mid: int) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM messages WHERE id = ?", (mid,)).fetchone()

    def has_submission(self, mid: int, cid: int) -> bool:
        return (
            self.conn.execute(
                "SELECT 1 FROM submissions WHERE message_id = ? AND contributor_id = ?",
                (mid, cid),
            ).fetchone()
            is not None
        )

    def remove_submission(self, mid: int, cid: int) -> None:
        """Take back one message: the sender's copy and label go, others' stay."""
        self.conn.execute(
            "DELETE FROM labels WHERE message_id = ? AND contributor_id = ?", (mid, cid)
        )
        self.conn.execute(
            "DELETE FROM submissions WHERE message_id = ? AND contributor_id = ?", (mid, cid)
        )
        self.conn.execute(
            "DELETE FROM messages WHERE id = ?"
            " AND NOT EXISTS (SELECT 1 FROM submissions WHERE message_id = ?)",
            (mid, mid),
        )
        self.conn.commit()

    def submissions_count(self, cid: int, since_iso: str | None = None) -> int:
        query = "SELECT COUNT(*) FROM submissions WHERE contributor_id = ?"
        args: list = [cid]
        if since_iso:
            query += " AND created_at >= ?"
            args.append(since_iso)
        return self.conn.execute(query, args).fetchone()[0]

    # --- labels -----------------------------------------------------------

    def set_label(self, mid: int, cid: int, label: str, scam_type: str | None = None) -> None:
        if label not in LABELS:
            raise ValueError(f"unknown label: {label}")
        if label == "normal":
            scam_type = None
        elif scam_type not in SCAM_TYPES:
            raise ValueError(f"unknown scam type: {scam_type}")
        self.conn.execute(
            "INSERT INTO labels (message_id, contributor_id, label, scam_type, created_at)"
            " VALUES (?, ?, ?, ?, ?)"
            " ON CONFLICT (message_id, contributor_id)"
            " DO UPDATE SET label = excluded.label, scam_type = excluded.scam_type,"
            " created_at = excluded.created_at",
            (mid, cid, label, scam_type, now_iso()),
        )
        self.conn.commit()

    def has_label(self, mid: int, cid: int) -> bool:
        return (
            self.conn.execute(
                "SELECT 1 FROM labels WHERE message_id = ? AND contributor_id = ?", (mid, cid)
            ).fetchone()
            is not None
        )

    def next_for_labelling(self, cid: int) -> tuple[sqlite3.Row | None, int]:
        """The next message this team member should label, and how many wait."""
        rows = self.conn.execute(_QUEUE, {"cid": cid}).fetchall()
        return (rows[0] if rows else None), len(rows)

    def skip(self, mid: int, cid: int) -> None:
        self.conn.execute(
            "INSERT OR IGNORE INTO skips (message_id, contributor_id) VALUES (?, ?)", (mid, cid)
        )
        self.conn.commit()

    def flag_review(self, mid: int) -> None:
        """Set a message aside (it holds personal data). It is left out of exports."""
        self.conn.execute("UPDATE messages SET needs_review = 1 WHERE id = ?", (mid,))
        self.conn.commit()

    # --- numbers ----------------------------------------------------------

    def _votes(self) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT m.id, m.needs_review, m.created_at,"
            " COALESCE(SUM(l.label = 'scam'), 0) AS scam_votes,"
            " COALESCE(SUM(l.label = 'normal'), 0) AS normal_votes"
            " FROM messages m LEFT JOIN labels l ON l.message_id = m.id"
            " GROUP BY m.id ORDER BY m.id"
        ).fetchall()

    def stats(self, since_iso: str) -> dict:
        """Counts for the report. ``since_iso`` is the start of today (UTC)."""
        out = dict.fromkeys(
            ("total", "today", "scam", "normal", "unlabelled", "disputed",
             "double", "agreed", "review"), 0,
        )
        for row in self._votes():
            out["total"] += 1
            out["today"] += row["created_at"] >= since_iso
            if row["needs_review"]:
                out["review"] += 1
                continue
            scam, normal = row["scam_votes"], row["normal_votes"]
            out[resolve(scam, normal)] += 1
            if scam + normal >= 2:
                out["double"] += 1
                out["agreed"] += scam == 0 or normal == 0
        out["team"] = [
            dict(row)
            for row in self.conn.execute(
                "SELECT c.team_name AS name,"
                " (SELECT COUNT(*) FROM submissions s WHERE s.contributor_id = c.id) AS sent,"
                " (SELECT COUNT(*) FROM labels l WHERE l.contributor_id = c.id) AS labelled"
                " FROM contributors c WHERE c.is_team = 1 ORDER BY c.team_name"
            )
        ]
        return out

    def export_rows(self) -> tuple[list[dict], list[dict]]:
        """Messages and single labels, ready for CSV. Flagged messages are left out."""
        people: dict[int, str] = {}
        labels: list[dict] = []
        by_message: dict[int, list[sqlite3.Row]] = {}
        for row in self.conn.execute(
            "SELECT l.* FROM labels l JOIN messages m ON m.id = l.message_id"
            " WHERE m.needs_review = 0 ORDER BY l.created_at, l.contributor_id"
        ):
            person = people.setdefault(row["contributor_id"], f"L{len(people) + 1}")
            by_message.setdefault(row["message_id"], []).append(row)
            labels.append({
                "message_id": row["message_id"], "labeller": person,
                "label": row["label"], "scam_type": row["scam_type"] or "",
            })
        messages: list[dict] = []
        for row in self.conn.execute(
            "SELECT m.*, (SELECT COUNT(*) FROM submissions s WHERE s.message_id = m.id)"
            " AS n_senders FROM messages m WHERE m.needs_review = 0 ORDER BY m.id"
        ):
            given = by_message.get(row["id"], [])
            scam = sum(l["label"] == "scam" for l in given)
            types = [l["scam_type"] for l in given if l["scam_type"]]
            label = resolve(scam, len(given) - scam)
            messages.append({
                "id": row["id"], "text": row["text"], "label": label,
                "scam_type": max(set(types), key=types.count) if types and label == "scam" else "",
                "n_labels": len(given), "labels": "|".join(l["label"] for l in given),
                "n_senders": row["n_senders"], "file_ext": row["file_ext"] or "",
                "fwd_kind": row["fwd_kind"] or "", "orig_date": row["orig_date"] or "",
                "collected": row["created_at"][:10],
            })
        return messages, labels

    # --- settings ---------------------------------------------------------

    def get_setting(self, key: str) -> str | None:
        row = self.conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None

    def set_setting(self, key: str, value: str) -> None:
        self.conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?)"
            " ON CONFLICT (key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        self.conn.commit()
