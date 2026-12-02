"""Compare any two editions in the pinned, source-free installed Reader snapshot."""
from __future__ import annotations

import argparse
from decimal import Decimal, localcontext
from hashlib import sha1
from importlib.resources import files
import json
from pathlib import Path

from .analyze import _write_new
from .metric_catalog import build_catalog

SCHEMA = "scriptorium-measured-pair-v1"
SNAPSHOT_BLOB = "a84986fd72ad616006b8ce179d1653e5ecf13729"
DELTA_UNITS = {
    "percent": "percentage points",
    "characters/word": "characters/word",
    "characters/sentence": "characters/sentence",
    "occurrences/1000_words": "occurrences/1000_words",
}
PROFILES = {
    "metrics": "scriptorium-metrics-v4",
    "normalization": "scriptorium-text-v1",
    "dialogue": "scriptorium-dialogue-v1",
    "vocabulary": "scriptorium-vocabulary-v1",
    "punctuation": "scriptorium-punctuation-v2",
}
BOUNDARY = "DIAGNOSTIC_ONLY; FantLab input UNKNOWN; M2 0/5"


def packaged_snapshot() -> bytes:
    return files("scriptorium").joinpath("data", "evidence-snapshot.json").read_bytes()


def _books(raw: bytes) -> dict:
    digest = sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()
    if digest != SNAPSHOT_BLOB:
        raise ValueError("installed measured snapshot digest mismatch")
    snapshot = json.loads(raw, parse_float=Decimal)
    if (snapshot["schema"] != "scriptorium-ru-reader-v2"
            or snapshot["scientific_claim"] != "DIAGNOSTIC_ONLY"
            or snapshot["fantlab_input_identity"] != "UNKNOWN"
            or snapshot["counts"]["m2_source_matched"] != 0):
        raise ValueError("unsupported snapshot evidence")
    books = {b["key"]: b for b in snapshot["books"] if b["text_status"] == "measured"}
    if len(books) != 11 or any(b["language"] != "ru" or b["profiles"] != PROFILES
                              for b in books.values()):
        raise ValueError("measured edition/profile mismatch")
    return books


def _identity(book: dict) -> dict:
    return {key: book[key] for key in (
        "key", "candidate_id", "display_title", "display_author", "family_id",
        "edition_id", "original_language", "language", "translator",
        "source_sha256", "blob_sha1", "evidence_url",
    )}


def _observation(row: dict | None) -> tuple[str, str | None]:
    if row is None:
        return "ABSENT", None
    if row["actual"] is None:
        if row["status"] not in ("not_run", "unavailable"):
            raise ValueError("invalid missing measurement")
        return row["status"].upper(), None
    v = row["actual"]
    if row["status"] != "measured" or type(v) not in (int, Decimal):
        raise ValueError("invalid measured value")
    v = Decimal(v)
    if not v.is_finite() or v < 0:
        raise ValueError("invalid measured value")
    return "MEASURED", format(v, "f")


def build_comparison(raw: bytes, left_key: str, right_key: str) -> dict:
    """Return exact decimal strings; no source text or inferred missing values."""
    books = _books(raw)
    if left_key == right_key or left_key not in books or right_key not in books:
        raise ValueError("select two different measured keys; see --list")
    left, right = books[left_key], books[right_key]
    catalog = build_catalog(language="ru")
    rows = []
    left_rows = {row["id"]: row for row in left["metrics"]}
    right_rows = {row["id"]: row for row in right["metrics"]}
    for definition in catalog["metrics"]:
        key, unit = definition["id"], definition["unit"]
        ls, lv = _observation(left_rows.get(key))
        rs, rv = _observation(right_rows.get(key))
        delta_unit = DELTA_UNITS.get(unit)
        delta = None
        if lv is not None and rv is not None and delta_unit is not None:
            with localcontext() as ctx:
                ctx.prec = 80
                delta = format(Decimal(rv) - Decimal(lv), "f")
        rows.append({
            **definition, "left_status": ls, "left_value": lv,
            "right_status": rs, "right_value": rv,
            "delta_right_minus_left": delta, "delta_unit": delta_unit,
        })
    return {
        "schema": SCHEMA, "snapshot_git_blob_sha1": SNAPSHOT_BLOB,
        "metric_contract_id": catalog["metric_contract_id"],
        "profiles": dict(PROFILES), "scientific_boundary": BOUNDARY,
        "value_encoding": "exact decimal strings from retained JSON; null means missing",
        "source_text_included": False, "left": _identity(left), "right": _identity(right),
        "rows": rows,
    }


def render_markdown(report: dict) -> str:
    lines = ["# Scriptorium — сравнение измеренных изданий", "",
             "Описательные измерения, не рейтинг качества, не эффект автора или переводчика.",
             "Исходный текст FantLab неизвестен; M2: 0/5.", "",
             "Разность = правое минус левое. Доли — в процентных пунктах. "
             "Абсолютные количества показаны без разности.", ""]
    for side, label in (("left", "Левое"), ("right", "Правое")):
        b = report[side]
        translator = b["translator"]
        name = translator["name"] if translator is not None else "оригинал"
        lines += [f"**{label}: {b['display_author']} — {b['display_title']}** ({name})",
                  f"- Издание: `{b['edition_id']}`; SHA-256: `{b['source_sha256']}`.",
                  f"- [Источник измерений]({b['evidence_url']})", ""]
    lines += [f"Снимок: `{SNAPSHOT_BLOB}`.", "",
              "| Показатель | Единица | Левое | Правое | Разность (единица) |",
              "| --- | --- | ---: | ---: | ---: |"]
    for row in report["rows"]:
        lv = row["left_value"] if row["left_value"] is not None else row["left_status"]
        rv = row["right_value"] if row["right_value"] is not None else row["right_status"]
        delta = row["delta_right_minus_left"]
        d = "—" if delta is None else f"{'+' if Decimal(delta) > 0 else ''}{delta} ({row['delta_unit']})"
        lines.append(f"| {row['label']} | {row['unit']} | {lv} | {rv} | {d} |")
    lines += ["", "ABSENT — нет записи; NOT_RUN — не выполнено; UNAVAILABLE — недоступно. "
              "Ни одно из них не является нулём."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare two installed measured Russian editions offline.")
    parser.add_argument("left", nargs="?")
    parser.add_argument("right", nargs="?")
    parser.add_argument("--list", action="store_true", help="list measured edition keys")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        raw = packaged_snapshot()
        if args.list:
            if args.left is not None or args.right is not None:
                parser.error("--list cannot be combined with edition keys")
            catalog = [_identity(b) for b in _books(raw).values()]
            rendered = (json.dumps(catalog, ensure_ascii=False, indent=2) + "\n"
                        if args.format == "json" else
                        "\n".join(f"{b['key']} — {b['display_title']} · {b['display_author']}"
                                  for b in catalog) + "\n")
        else:
            report = build_comparison(raw, args.left, args.right)
            rendered = (json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
                        if args.format == "json" else render_markdown(report))
        if args.output is None:
            print(rendered, end="")
        else:
            _write_new(args.output, rendered)
    except FileExistsError:
        parser.error("output already exists")
    except (OSError, ValueError):
        parser.error("unable to compare pinned editions; see --list and choose a new output")
    return 0
