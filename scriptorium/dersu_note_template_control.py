"""Read-only synthetic control of the current Dersu note-list template.

The before/after latest metadata observations do not pin effective expansion.
No literary source text is sent or retained. This is a structural control only.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path

from .dersu_current_dependencies import dependency_keys, observe_latest
from .dersu_rendered_cite_inventory import compare_graph, compare_group_membership
from .wikisource_freeze import _api_query

TITLE = "Шаблон:Примечания"
KEY = (10, TITLE)
PIN = {
    "namespace": 10,
    "title_sha256": "97d361d73f303de958658c4f37258cce9354560999b6fbe04f6daa697f0a8c9d",
    "page_id": 53901,
    "revision_id": 5529031,
    "revision_timestamp": "2025-05-24T16:58:46Z",
    "mediawiki_sha1": "65e5e454ad704c09926624ddda07d9f024887fad",
    "status": "LATEST_REVISION_OBSERVED",
}
CONTEXT = "Scriptorium Cite diagnostic"
BODY = ('Synthetic A<ref name="a">Control alpha</ref>. '
        'Synthetic B<ref name="a"/>. '
        'Synthetic C<ref group="изд.">Control beta</ref>.\n\n')
LANES = {
    "NATIVE": '<references/>\n<references group="изд."/>',
    "TEMPLATE": "{{Примечания}}\n{{Примечания|group=изд.}}",
}
COUNTS = {"ref_definitions": 2, "ref_uses": 1,
          "distinct_ref_groups_including_default": 2}
GROUPS = {"": {"definitions": 1, "uses": 1},
          "изд.": {"definitions": 1, "uses": 0}}


def check_inventory(receipt):
    if (receipt.get("profile") != "scriptorium-dersu-reported-current-dependencies-v1"
            or receipt.get("chapter_count") != 30
            or receipt.get("effective_dependency_revisions") != "NOT_VERIFIED"):
        raise ValueError("TEMPLATE_INVENTORY_REFUSED")
    rows = receipt.get("chapters")
    if not isinstance(rows, list) or len(rows) != 30:
        raise ValueError("TEMPLATE_INVENTORY_REFUSED")
    observed = []
    for ordinal, row in enumerate(rows, 1):
        if type(row.get("ordinal")) is not int or row["ordinal"] != ordinal:
            raise ValueError("TEMPLATE_CHAPTER_ORDER_REFUSED")
        matches = [dep for dep in row["dependencies"]
                   if dep.get("title_sha256") == PIN["title_sha256"]]
        if matches:
            if matches != [PIN]:
                raise ValueError("TEMPLATE_INVENTORY_PIN_DRIFT")
            observed.append(ordinal)
    if observed != [n for n in range(1, 31) if n != 25]:
        raise ValueError("TEMPLATE_INVENTORY_COVERAGE_DRIFT")
    return len(observed)


def check_latest(query):
    if observe_latest({KEY}, query=query).get(KEY) != PIN:
        raise ValueError("TEMPLATE_LATEST_PIN_DRIFT")


def parse_lane(lane, *, query):
    response = query({"action": "parse", "title": CONTEXT,
                      "text": BODY + LANES[lane], "contentmodel": "wikitext",
                      "prop": "text|templates|parsewarnings", "disableeditsection": "1"})
    if not isinstance(response, dict) or any(
        k in response for k in ("error", "errors", "warnings", "continue")
    ):
        raise ValueError("TEMPLATE_PARSE_REFUSED")
    result = response.get("parse", {})
    html, deps = result.get("text"), result.get("templates")
    if (result.get("title") != CONTEXT or not isinstance(html, str)
            or not isinstance(deps, list) or result.get("parsewarnings") != []):
        raise ValueError("TEMPLATE_PARSE_SURFACE_REFUSED")
    keys = dependency_keys(deps)
    if (KEY in keys) != (lane == "TEMPLATE"):
        raise ValueError("TEMPLATE_REPORTED_MEMBERSHIP_REFUSED")
    graph = compare_graph(html, COUNTS)
    groups = compare_group_membership(html, GROUPS, graph)
    return {
        "lane": lane,
        "reported_template": KEY in keys,
        "reported_dependency_count": len(keys),
        "html_sha256": sha256(html.encode("utf-8")).hexdigest(),
        "graph": graph,
        "groups": groups,
    }


def audit(raw, *, query=_api_query):
    chapter_count = check_inventory(json.loads(raw))
    check_latest(query)
    lanes = [parse_lane(lane, query=query) for lane in LANES]
    check_latest(query)
    match = all(row["graph"]["status"] == "CARDINALITIES_MATCH"
                and row["groups"]["status"] == "GROUP_LIST_MEMBERSHIP_MATCH"
                for row in lanes)
    return {
        "profile": "scriptorium-dersu-current-note-template-control-v1",
        "scope": "SYNTHETIC_NATIVE_VS_CURRENT_TEMPLATE_CITE_STRUCTURE",
        "inventory_sha256": sha256(raw).hexdigest(),
        "chapters_reporting_pinned_template": chapter_count,
        "latest_template_metadata_before_and_after": PIN,
        "status": "SYNTHETIC_STRUCTURE_MATCH" if match else "SYNTHETIC_STRUCTURE_DIFFERS",
        "lanes": lanes,
        "effective_dependency_revisions": "NOT_VERIFIED",
        "historical_render_equivalence": "NOT_VERIFIED",
        "individual_note_identity": "NOT_RUN",
        "author_editor_attribution": "UNVERIFIED",
        "editorial_rights": "UNVERIFIED", "literary_body": "NOT_RUN",
        "size_threshold": "NOT_RUN", "first_edition_equivalence": "NOT_VERIFIED",
        "fantlab_input_identity": "UNKNOWN", "corpus_admitted": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dependencies", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = audit(args.dependencies.read_bytes())
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            json.dump(report, out, sort_keys=True, indent=2)
            out.write("\n")
    except (ValueError, TypeError, KeyError, AttributeError, OSError, RuntimeError):
        print("Dersu current note-template control refused")
        return 2
    return 0 if report["status"] == "SYNTHETIC_STRUCTURE_MATCH" else 1


if __name__ == "__main__":
    raise SystemExit(main())
