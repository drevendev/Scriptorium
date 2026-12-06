"""Source-free Part IV scope inventory; never changes the frozen literary body."""
from hashlib import sha256

# Suffix of the narrative endpoint in the separate 1953 electronic comparator.
# For locator matching only: collapse whitespace, map en/em dash and ellipsis.
ANCHOR_LENGTH = 52
ANCHOR_SHA256 = "ed0ca523d93401ceed9cbfbc9ad391a74c9053c0bb1941e57d418daaeda74938"
COMPARATOR_URL = "https://traumlibrary.ru/book/gorkiy-pss30-22/gorkiy-pss30-22.html"


def _anchor_matches(paragraph):
    value = " ".join(paragraph.translate(str.maketrans({"–": "-", "—": "-", "…": "..."})).split())
    return len(value) >= ANCHOR_LENGTH and sha256(value[-ANCHOR_LENGTH:].encode()).hexdigest() == ANCHOR_SHA256


def _inventory(part):
    paragraphs = part.split("\n\n")
    notes = "отдельные заметки"
    comments = "комментарии"
    def positions(label):
        return [i for i, paragraph in enumerate(paragraphs)
                if paragraph.strip().casefold() in (label, f"[{label}]")]
    note_positions = positions(notes)
    comment_positions = positions(comments)
    note_mentions = part.casefold().count(notes)
    comment_mentions = part.casefold().count(comments)
    anchor_positions = [i for i, paragraph in enumerate(paragraphs) if _anchor_matches(paragraph)]
    unique = len(note_positions) == note_mentions == 1 and len(anchor_positions) == 1
    adjacent = unique and note_positions[0] == anchor_positions[0] + 1
    nonempty_tail = adjacent and note_positions[0] < len(paragraphs) - 1
    if nonempty_tail and comment_mentions == 0:
        status = "NOTES_BOUNDARY_CANDIDATE"
    elif not note_mentions and not comment_mentions and anchor_positions == [len(paragraphs) - 1]:
        status = "TERMINAL_NARRATIVE_ANCHOR_NO_LABELS"
    else:
        status = "UNRESOLVED"
    return {
        "paragraph_count": len(paragraphs),
        "notes_label_mentions": note_mentions,
        "notes_standalone_label_count": len(note_positions),
        "commentary_label_mentions": comment_mentions,
        "commentary_standalone_label_count": len(comment_positions),
        "narrative_anchor_paragraph_count": len(anchor_positions),
        "anchor_immediately_precedes_unique_notes_label": adjacent,
        "nonempty_tail_after_candidate": nonempty_tail,
        "status": status,
    }


def _verified_part4(body, manifest):
    """Independently verify all four exact slices and return the final slice offset."""
    parts = manifest["parts"]
    if len(parts) != 4:
        raise ValueError("Klim scope part inventory drift")
    offset = 0
    for number, item in enumerate(parts, 1):
        start = offset
        identity = item["literary_body_identity"]
        count = identity["character_count_including_spaces"]
        if item["part"] != number or type(count) is not int or count <= 0:
            raise ValueError("Klim scope part order/count drift")
        part = body[offset:offset + count]
        if len(part) != count or sha256(part.encode()).hexdigest() != identity["raw_sha256"]:
            raise ValueError("Klim scope part identity drift")
        offset += count
        if number < 4:
            if body[offset:offset + 2] != "\n\n":
                raise ValueError("Klim scope separator drift")
            offset += 2
    if offset != len(body):
        raise ValueError("Klim scope composite length drift")
    return start, part


def build_scope_inventory(body, manifest):
    """Use the already verified composite; independently verify its four exact slices."""
    _, part = _verified_part4(body, manifest)
    item = manifest["parts"][3]
    identity = item["literary_body_identity"]
    count = identity["character_count_including_spaces"]
    return {
        "scope_version": "scriptorium-klim-samgin-part4-scope-inventory-v1",
        "part4_revision_id": parts[3]["source_revision"]["revision_id"],
        "part4_character_count_including_spaces": count,
        "part4_sha256": identity["raw_sha256"],
        "composite_sha256": sha256(body.encode()).hexdigest(),
        "comparator_url": COMPARATOR_URL,
        "anchor_match_policy": "paragraph suffix; whitespace collapsed; dash and ellipsis typography mapped only for locator matching",
        "inventory": _inventory(part),
        "sketch_content_identity": "NOT_VERIFIED",
        "print_collation": "NOT_RUN",
        "scope_metric_comparison": "NOT_RUN",
        "source_text_included": False,
        "m2_parity_admissible": False,
        "corpus_admission": False,
    }


def split_notes_candidate(body, manifest):
    """Return exact narrative prefix, label, and tail, or None for unresolved scope.

    This is a counterfactual split, not a claim that the tail is a verified manuscript.
    Only Part IV is inspected; earlier parts and their separators remain untouched.
    """
    start, part = _verified_part4(body, manifest)
    if _inventory(part)["status"] != "NOTES_BOUNDARY_CANDIDATE":
        return None
    paragraphs = part.split("\n\n")
    index = next(i for i, paragraph in enumerate(paragraphs) if _anchor_matches(paragraph)) + 1
    prefix = body[:start] + "\n\n".join(paragraphs[:index])
    label = paragraphs[index]
    tail = "\n\n".join(paragraphs[index + 1:])
    if not tail.strip() or body != prefix + "\n\n" + label + "\n\n" + tail:
        return None
    return prefix, label, tail
