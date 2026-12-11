"""Compare a security-updated DjVuLibre replay to immutable historical receipts."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import subprocess

from . import perelman_djvu_page_map as page_map
from . import perelman_djvu_text_layer as hidden_text

LANES = {"hidden-text": (hidden_text.probe_remote, hidden_text.validate_diagnostic),
         "page-map": (page_map.probe_remote, page_map.validate_page_map)}


def verify_replay(lane: str, historical: dict, observed: dict) -> None:
    """Require exact receipt equivalence except the independently checked package pin."""
    _, validate = LANES[lane]
    validate(historical)
    validate(observed, security_replay=True)
    projection = deepcopy(observed)
    projection["extractor"]["package_version"] = hidden_text.EXPECTED_PACKAGE_VERSION
    if json.dumps(projection, sort_keys=True) != json.dumps(historical, sort_keys=True):
        raise ValueError("security replay differs from historical evidence")


def installed_version() -> str:
    expected = hidden_text.SECURITY_REPLAY_PACKAGE_VERSION
    for package in ("djvulibre-bin", "libdjvulibre21"):
        result = subprocess.run(["dpkg-query", "-W", "-f=${Version}", package],
                                check=True, capture_output=True, text=True)
        if result.stdout != expected:
            raise ValueError("security replay package version mismatch")
    return expected


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lane", choices=LANES)
    parser.add_argument("--historical", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    historical = json.loads(args.historical.read_text(encoding="utf-8"))
    probe, validate = LANES[args.lane]
    validate(historical)
    observed = probe(package_version=installed_version(), security_replay=True)
    verify_replay(args.lane, historical, observed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(observed, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"lane": args.lane, "historical_measurements_equal": True,
                      "package_version": hidden_text.SECURITY_REPLAY_PACKAGE_VERSION}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
