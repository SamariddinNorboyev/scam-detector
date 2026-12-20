"""Read what an Android app file (.apk) asks permission for. A rule, not the model.

Most money lost to fraud in Uzbekistan in 2026 was lost through app files sent
in Telegram, so the bot looks inside such a file instead of only naming it.

An .apk is a zip archive. The permissions are listed in AndroidManifest.xml
inside it. That file is stored in a binary form whose texts are either UTF-8 or
UTF-16, each followed by a zero, so a known permission name can be searched for
directly.

The file is only read in memory. It is never run and never saved.
"""

from __future__ import annotations

import io
import zipfile
import zlib

MAX_APK_BYTES = 20 * 1024 * 1024  # Telegram lets a bot download files up to 20 MB
MAX_MANIFEST_BYTES = 4 * 1024 * 1024

# what a permission lets the app do -> the Android permission names
KINDS = {
    "sms_read": ("READ_SMS", "RECEIVE_SMS", "RECEIVE_MMS"),
    "sms_send": ("SEND_SMS",),
    "screen": ("BIND_ACCESSIBILITY_SERVICE",),
    "notifications": ("BIND_NOTIFICATION_LISTENER_SERVICE",),
    "overlay": ("SYSTEM_ALERT_WINDOW",),
    "install": ("REQUEST_INSTALL_PACKAGES",),
    "contacts": ("READ_CONTACTS",),
    "calls": ("CALL_PHONE", "READ_CALL_LOG", "ANSWER_PHONE_CALLS", "PROCESS_OUTGOING_CALLS"),
    "admin": ("BIND_DEVICE_ADMIN",),
}


def read_manifest(data: bytes) -> bytes | None:
    """The raw AndroidManifest.xml from an .apk, or None if it cannot be read."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            info = archive.getinfo("AndroidManifest.xml")
            if info.file_size > MAX_MANIFEST_BYTES:
                return None
            with archive.open(info) as manifest:
                return manifest.read(MAX_MANIFEST_BYTES)
    except (zipfile.BadZipFile, KeyError, RuntimeError, NotImplementedError,
            zlib.error, OSError, EOFError):
        return None


def asks_for(manifest: bytes, name: str) -> bool:
    """Is ``android.permission.<name>`` one of the texts in the manifest?"""
    full = "android.permission." + name
    as_utf8, as_utf16 = full.encode(), full.encode("utf-16-le")
    return (
        as_utf8 + b"\x00" in manifest  # binary manifest, UTF-8 texts
        or as_utf16 + b"\x00\x00" in manifest  # binary manifest, UTF-16 texts
        or as_utf8 + b'"' in manifest  # a manifest kept as plain text
    )


def risky_kinds(data: bytes) -> list[str] | None:
    """What the app asks for, as keys of KINDS. None if the file cannot be read.

    An empty list means that none of the listed permissions was found. It does
    not mean that the app is safe.
    """
    manifest = read_manifest(data)
    if manifest is None:
        return None
    return [kind for kind, names in KINDS.items() if any(asks_for(manifest, n) for n in names)]
