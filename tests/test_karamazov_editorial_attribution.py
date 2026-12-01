"""Synthetic exact-context and privacy controls for electronic-edition attribution."""
import json
from hashlib import sha1
import unittest
from unittest.mock import patch

from scriptorium import karamazov_editorial_attribution as attribution
from scriptorium import karamazov_freeze as freeze
from scriptorium import karamazov_diagnostic as diagnostic


LEFT = "Уникальное окружение перед исправлением: "
RIGHT = " продолжение с уникальным окончанием фразы."
BEFORE = LEFT + "исправлено" + RIGHT
AFTER = LEFT + "опечатка" + RIGHT


def page(body):
    return "{{Отексте|АВТОР=Автор}}\n<onlyinclude>" + body + "</onlyinclude>"


class KaramazovAttributionTests(unittest.TestCase):
    def test_exact_context_both_directions(self):
        for reference, expected in ((BEFORE, "BASELINE_CONTEXT_MATCH"),
                                    (AFTER, "COUNTERFACTUAL_CONTEXT_MATCH"),
                                    (" unrelated ", "NO_EXACT_CONTEXT_MATCH"),
                                    (BEFORE + " / " + AFTER, "AMBIGUOUS_COMPARATOR_CONTEXT"),
                                    (BEFORE + " / " + BEFORE, "AMBIGUOUS_COMPARATOR_CONTEXT")):
            with self.subTest(expected=expected):
                row = attribution.compare_windows(BEFORE, AFTER, reference)
                self.assertEqual(row["result"], expected)
                self.assertNotIn(LEFT, json.dumps(row, ensure_ascii=False))

    def test_rendered_identical_and_whitespace_not_lexical(self):
        self.assertEqual(attribution.compare_windows(BEFORE, BEFORE, "")["result"],
                         "RENDERED_IDENTICAL")
        self.assertEqual(attribution.compare_windows(BEFORE, BEFORE.replace(" ", "  "), "")["result"],
                         "WHITESPACE_EQUIVALENT")
        self.assertEqual(attribution.compare_windows("а", "б", "а")["result"],
                         "INSUFFICIENT_CONTEXT")

    def test_repeated_source_context_is_ambiguous(self):
        baseline = BEFORE + " / " + BEFORE
        variant = AFTER + " / " + BEFORE
        self.assertEqual(attribution.compare_windows(baseline, variant, BEFORE)["result"],
                         "AMBIGUOUS_SOURCE_CONTEXT")
        self.assertEqual(attribution._count("aaa", "aa"), 2)

    def test_chapter_scope_excludes_navigation_and_scripts(self):
        html = ("<head><title>ГИМН И СЕКРЕТ</title></head><nav>Чужой текст</nav>"
                "<h3>ГИМН И СЕКРЕТ</h3><p>Повествование <i>в тексте</i>.</p>"
                "<script>Секрет сценария</script>"
                "<footer>Собрание сочинений в 15 томах. Л.: Наука, 1991.</footer>")
        body = attribution.comparator_text(html, "ГИМН И СЕКРЕТ")
        self.assertIn("Повествование в тексте.", body)
        self.assertNotIn("Чужой текст", body)
        self.assertNotIn("Секрет сценария", body)
        with self.assertRaises(attribution.AttributionRefusal):
            attribution.comparator_text(html.replace("1991", "1992"), "ГИМН И СЕКРЕТ")
        with self.assertRaises(attribution.AttributionRefusal):
            attribution.comparator_text(html + "<h3>ГИМН И СЕКРЕТ</h3>", "ГИМН И СЕКРЕТ")

    def test_receipt_pins_four_events_without_prose(self):
        raws = {
            75: page(LEFT + "{{Опечатка|опечатка|исправлено|О1}}" + RIGHT
                     + " Другое отдельное начало перед исправлением: "
                     + "{{Опечатка|буква|слово|О1}}" + " окончание другой строки с контекстом."),
            82: page(LEFT + "{{Опечатка|опечатка|исправлено|О3}}" + RIGHT),
            84: page(LEFT + "{{NB}}" + RIGHT),
        }
        identities = [{} for _ in range(98)]
        sources = {}
        comparators = {}
        for ordinal, raw in raws.items():
            title = str(ordinal)
            identities[ordinal - 1] = {
                "title": title, "kind": "book_chapter",
                "revision_id": attribution._TARGETS[ordinal][0],
                "mediawiki_sha1": sha1(raw.encode("utf-8")).hexdigest(),
            }
            sources[title] = raw
            comparators[ordinal] = {
                "status": "AVAILABLE",
                "response_sha256": "a" * 64,
                "text": freeze.extract_karamazov_body(raw, kind="book_chapter"),
            }
        with patch.object(diagnostic, "_pinned_manifest", return_value=identities):
            result = attribution.build_receipt({}, fetcher=lambda _: sources,
                                               comparator_fetcher=lambda: comparators)
            self.assertEqual(result["raw_sha1_verified_target_segments"], 3)
            self.assertEqual(len(result["cases"]), 4)
            self.assertTrue(all(c["result"] == "BASELINE_CONTEXT_MATCH" for c in result["cases"]))
            self.assertFalse(result["public_tag_rights_cleared"])
            self.assertFalse(result["source_text_included"])
            for fragment in (LEFT, RIGHT, "опечатка", "исправлено"):
                self.assertNotIn(fragment, json.dumps(result, ensure_ascii=False))
            comparators[82] = {"status": "NOT_RUN_ROBOTS_DISALLOWED"}
            unavailable = attribution.build_receipt({}, fetcher=lambda _: sources,
                                                    comparator_fetcher=lambda: comparators)
            self.assertEqual(unavailable["cases"][2]["result"], "NOT_RUN_ROBOTS_DISALLOWED")
            self.assertIsNone(unavailable["cases"][2]["comparator_response_sha256"])
            sources["75"] += " "
            with self.assertRaisesRegex(attribution.AttributionRefusal, "SOURCE_PIN"):
                attribution.build_receipt({}, fetcher=lambda _: sources,
                                          comparator_fetcher=lambda: comparators)


if __name__ == "__main__":
    unittest.main()
