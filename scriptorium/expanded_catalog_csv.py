"""Versioned branch Reader CSV; retain the historical catalogue byte-for-byte."""
import csv
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path

from .reader_snapshot import EVIDENCE_URL, RECEIPT_SHA256

LEGACY_SHA256 = "30871bc47416beaa5b9ce9d1a3920b34ed670942b8345029ad68120b562d341f"
UNITS = {"percent": "%", "characters/sentence": "символов / предложение",
         "characters/word": "символов / слово", "characters": "символы с пробелами",
         "words": "слова", "sentences": "предложения",
         "occurrences/1000_words": "на 1000 слов",
         "unique_dictionary_words/window": "уникальные словарные формы на окно"}


def expand_catalog_csv(legacy: bytes, receipt: bytes) -> bytes:
    if sha256(legacy).hexdigest() != LEGACY_SHA256 or sha256(receipt).hexdigest() != RECEIPT_SHA256:
        raise ValueError("expanded catalogue input digest mismatch")
    text = legacy.decode("utf-8-sig")
    lines = text.splitlines(keepends=True)
    header, *rows = list(csv.reader(io.StringIO(text, newline="")))
    if len(rows) != 298 or len(lines) != 299:
        raise ValueError("unexpected historical catalogue shape")
    old = [dict(zip(header, row, strict=True)) for row in rows if row[4] == "beketova"]
    doc = json.loads(receipt, parse_float=Decimal)
    metrics = doc["metrics"]
    template = old[0]
    if (len(old) != 11 or len(metrics) != 29 or len({m["metric_id"] for m in metrics}) != 29
            or template["candidate_id"] != doc["candidate_id"]
            or template["source_sha256"] != doc["body_identity"]["raw_sha256"]
            or doc["source_revision"]["revision_id"] != 5304880):
        raise ValueError("Beketova catalogue identity mismatch")
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, header, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    known = {r["metric_id"]: r for r in old}
    for metric in metrics:
        mid, value = metric["metric_id"], metric["value"]
        unit = UNITS[metric["unit"]]
        status = metric["measurement_status"].lower()
        kind = "extension" if metric["compatibility_status"] == "extension" else "candidate"
        if status not in {"measured", "not_run"} or (value is None) != (status == "not_run"):
            raise ValueError("inconsistent observation status")
        if mid in known and (Decimal(known[mid]["actual"]) != value or known[mid]["unit"] != unit):
            raise ValueError("legacy observation drift")
        writer.writerow(dict(template, source_revision_id="5304880", source_evidence_url=EVIDENCE_URL,
                             metric_id=mid, unit=unit, actual="" if value is None else str(value),
                             actual_status=status, metric_kind=kind, fantlab_reference_display="",
                             reference_status="NOT_APPLICABLE" if kind == "extension" else "UNKNOWN",
                             comparison_class="EXTENSION_ONLY" if kind == "extension" else "DIAGNOSTIC_UNMATCHED_SOURCE"))
    indices = [i for i, row in enumerate(rows, 1) if row[4] == "beketova"]
    if indices != list(range(indices[0], indices[0] + 11)):
        raise ValueError("noncontiguous historical Beketova rows")
    result = ("\ufeff" + "".join(lines[:indices[0]]) + out.getvalue() + "".join(lines[indices[-1]+1:])).encode("utf-8")
    expanded = list(csv.DictReader(io.StringIO(result.decode("utf-8-sig"), newline="")))
    if len(expanded) != 316 or sum(r["actual_status"] == "measured" for r in expanded) != 262:
        raise ValueError("expanded catalogue coverage mismatch")
    return result


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    assets = root / "assets"
    result = expand_catalog_csv((assets / "scriptorium-ru-measured-metrics.csv").read_bytes(),
                                (assets / "beketova-complete-diagnostic.json").read_bytes())
    if result != (assets / "scriptorium-ru-expanded-metrics.csv").read_bytes():
        raise SystemExit("expanded catalogue CSV differs from exact replay")


if __name__ == "__main__":
    main()
