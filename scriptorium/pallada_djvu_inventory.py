"""Source-free physical-page inventory of the two historical Pallada DjVu carriers.

Counts describe extractor output, including layout and apparatus, not a literary body.
No text or scans are persisted; this is not OCR accuracy or corpus qualification.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import quote
from urllib.request import Request, urlopen

from .perelman_djvu_identity import compute_identity, USER_AGENT, CHUNK_SIZE

PACKAGE_VERSION = "3.5.28-2ubuntu0.24.04.2"
SECURITY_REPLAY_PACKAGE_VERSION = "3.5.28-2ubuntu0.24.04.3"
MAX_PAGE_BYTES = 2 * 1024 * 1024


@dataclass(frozen=True)
class Carrier:
    volume: int
    directory: str
    byte_count: int
    sha1: str
    pages: int
    description_oldid: int

    @property
    def url(self) -> str:
        filename = f"Полное_собрание_сочинений_И._А._Гончарова._Том_{self.volume}_(1912).djvu"
        return "https://upload.wikimedia.org/wikipedia/commons/" + self.directory + "/" + quote(filename)


CARRIERS = {
    6: Carrier(6, "4/4d", 22235584, "38c63d2cd500befc72dcdfd8cb60a51fa8155acb", 406, 1118487037),
    7: Carrier(7, "3/3d", 27930547, "16b0825ee204be5244a1b7079826293815aff956", 576, 1191584908),
}


class InventoryRefused(ValueError):
    """Fixed diagnostic codes only; never include extractor or source payloads."""


def require_cli_package_version(package_version: str, *, security_replay: bool) -> None:
    expected = SECURITY_REPLAY_PACKAGE_VERSION if security_replay else PACKAGE_VERSION
    if package_version != expected:
        raise InventoryRefused("TOOL_VERSION_MISMATCH")
    if security_replay:
        for package in ("djvulibre-bin", "libdjvulibre21"):
            try:
                result = subprocess.run(["dpkg-query", "-W", "-f=${Version}", package],
                                        capture_output=True, check=False, timeout=30)
            except (OSError, subprocess.TimeoutExpired):
                raise InventoryRefused("PACKAGE_QUERY_FAILED") from None
            if result.returncode or result.stderr or result.stdout != expected.encode("ascii"):
                raise InventoryRefused("TOOL_VERSION_MISMATCH")


def verify_security_inventory(receipt: dict[str, object], volume: int) -> None:
    """Bind every field, including length-framed output bytes, to the accepted v1 digest."""
    from .pallada_djvu_scopes import PINS

    if receipt["volume"] != volume or receipt["extractor"]["version"] != SECURITY_REPLAY_PACKAGE_VERSION:
        raise InventoryRefused("SECURITY_REPLAY_IDENTITY_MISMATCH")
    projection = {**receipt, "extractor": {**receipt["extractor"], "version": PACKAGE_VERSION}}
    historical = (json.dumps(projection, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    if sha256(historical).hexdigest() != PINS[volume][2]:
        raise InventoryRefused("SECURITY_REPLAY_INVENTORY_MISMATCH")


def download(carrier: Carrier, path: Path) -> None:
    request = Request(carrier.url, headers={"User-Agent": USER_AGENT, "Accept": "image/vnd.djvu"})
    size = 0
    try:
        with urlopen(request, timeout=60) as response, path.open("xb") as handle:
            if response.geturl() != carrier.url:
                raise InventoryRefused("UNEXPECTED_DOWNLOAD_REDIRECT")
            while chunk := response.read(CHUNK_SIZE):
                size += len(chunk)
                if size > carrier.byte_count:
                    raise InventoryRefused("CARRIER_SIZE_MISMATCH")
                handle.write(chunk)
    except OSError:
        raise InventoryRefused("CARRIER_DOWNLOAD_FAILED") from None


def verify_carrier(path: Path, carrier: Carrier) -> dict[str, object]:
    if path.stat().st_size != carrier.byte_count:
        raise InventoryRefused("CARRIER_SIZE_MISMATCH")
    with path.open("rb") as handle:
        header = handle.read(16)
        if header[:8] != b"AT&TFORM" or header[12:16] != b"DJVM":
            raise InventoryRefused("CARRIER_FORMAT_MISMATCH")
        handle.seek(0)
        identity = compute_identity(iter(lambda: handle.read(CHUNK_SIZE), b""))
    if identity["byte_count"] != carrier.byte_count or identity["sha1"] != carrier.sha1:
        raise InventoryRefused("CARRIER_IDENTITY_MISMATCH")
    return identity


def run_tool(command: list[str]) -> bytes:
    try:
        result = subprocess.run(command, capture_output=True, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise InventoryRefused("TOOL_EXECUTION_FAILED") from None
    if result.returncode or result.stderr:
        raise InventoryRefused("TOOL_EXIT_OR_WARNING")
    if len(result.stdout) > MAX_PAGE_BYTES:
        raise InventoryRefused("TOOL_OUTPUT_LIMIT")
    return result.stdout


def inspect_carrier(path: Path, carrier: Carrier, *, package_version: str,
                    run=run_tool, security_replay: bool = False) -> dict[str, object]:
    if package_version != (SECURITY_REPLAY_PACKAGE_VERSION if security_replay else PACKAGE_VERSION):
        raise InventoryRefused("TOOL_VERSION_MISMATCH")
    identity = verify_carrier(path, carrier)
    raw_count = run(["djvused", str(path), "-e", "n"]).strip()
    if raw_count != str(carrier.pages).encode("ascii"):
        raise InventoryRefused("PAGE_COUNT_MISMATCH")
    rows = []
    digest = sha256()
    for page in range(1, carrier.pages + 1):
        try:
            payload = run(["djvutxt", f"--page={page}", str(path)])
            if len(payload) > MAX_PAGE_BYTES:
                raise InventoryRefused("TOOL_OUTPUT_LIMIT")
            decoded = payload.decode("utf-8", errors="strict")
        except UnicodeError:
            raise InventoryRefused(f"INVALID_UTF8:PAGE_{page}") from None
        except InventoryRefused as exc:
            raise InventoryRefused(f"{exc}:PAGE_{page}") from None
        # Length framing binds page boundaries, even when output is empty.
        digest.update(len(payload).to_bytes(8, "big"))
        digest.update(payload)
        rows.append({
            "physical_page": page,
            "utf8_bytes": len(payload),
            "codepoints": len(decoded),
            "nonwhitespace_codepoints": sum(not char.isspace() for char in decoded),
        })
    receipt = {
        "schema": "scriptorium-pallada-1912-djvu-inventory-v1",
        "candidate_id": "goncharov-frigate-pallada-1912-ru",
        "volume": carrier.volume,
        "source_url": carrier.url,
        "commons_description_oldid": carrier.description_oldid,
        "carrier": {**identity, "physical_pages": carrier.pages},
        "extractor": {"package": "djvulibre-bin", "version": package_version,
                      "mode": "physical-page djvutxt UTF-8"},
        "pages": rows,
        "pages_with_nonwhitespace_output": sum(row["nonwhitespace_codepoints"] > 0 for row in rows),
        "total_extracted_codepoints": sum(row["codepoints"] for row in rows),
        "total_extracted_nonwhitespace_codepoints": sum(row["nonwhitespace_codepoints"] for row in rows),
        "length_framed_page_output_sha256": digest.hexdigest(),
        "print_collation": "NOT_RUN",
        "reference_accuracy": "NOT_RUN",
        "body_selection": "NOT_RUN",
        "minimum_300k_from_body": "NOT_RUN",
        "edition_rights_qualification": "NOT_RUN",
        "admitted_for_calibration": False,
        "fantlab_source_edition_match": "unknown",
        "m2_parity_admissible": False,
        "source_text_included": False,
        "binary_bytes_committed": False,
    }

    if security_replay:
        verify_security_inventory(receipt, carrier.volume)
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--volume", type=int, choices=tuple(CARRIERS), required=True)
    parser.add_argument("--package-version", required=True)
    parser.add_argument("--security-replay", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    carrier = CARRIERS[args.volume]
    try:
        require_cli_package_version(args.package_version, security_replay=args.security_replay)
        with TemporaryDirectory(prefix="scriptorium-pallada-") as directory:
            path = Path(directory) / "carrier.djvu"
            download(carrier, path)
            receipt = inspect_carrier(path, carrier, package_version=args.package_version,
                                      security_replay=args.security_replay)
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(receipt, handle, ensure_ascii=False, sort_keys=True, indent=2)
            handle.write("\n")
    except InventoryRefused as exc:
        parser.exit(2, f"Inventory refused: volume {carrier.volume}: {exc}\n")
    except OSError:
        parser.exit(2, f"Inventory refused: volume {carrier.volume}: IO_FAILURE\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
