from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scriptorium import perelman_djvu_page_map as page_map
from scriptorium import perelman_djvu_text_layer as hidden_text
from scriptorium.perelman_djvu_security_replay import installed_version, verify_replay


class SecurityReplayTests(unittest.TestCase):
    def test_exact_replay_and_strict_historical_validation(self):
        pages = [b"abc\n"] * hidden_text.EXPECTED_PROVIDER_PAGE_COUNT
        for lane, build, validate in (
            ("hidden-text", lambda **kw: hidden_text.build_diagnostic(b"".join(pages), pages, **kw), hidden_text.validate_diagnostic),
            ("page-map", lambda **kw: page_map.build_page_map(pages, **kw), page_map.validate_page_map),
        ):
            with self.subTest(lane=lane):
                old = build(package_version=hidden_text.EXPECTED_PACKAGE_VERSION)
                new = build(package_version=hidden_text.SECURITY_REPLAY_PACKAGE_VERSION, security_replay=True)
                verify_replay(lane, old, new)
                self.assertEqual(new["extractor"]["package_version"], hidden_text.SECURITY_REPLAY_PACKAGE_VERSION)
                with self.assertRaises(ValueError):
                    validate(new)
                with self.assertRaises(ValueError):
                    validate(old, security_replay=True)
                with self.assertRaises(ValueError):
                    build(package_version="unknown", security_replay=True)
                changed = deepcopy(new)
                changed["carrier"]["sha256"] = "0" * 64
                with self.assertRaises(ValueError):
                    verify_replay(lane, old, changed)
                changed = deepcopy(new)
                changed["m2_parity_admissible"] = True
                with self.assertRaises(ValueError):
                    verify_replay(lane, old, changed)
                pages[0] = b"xyz\n"
                changed = build(package_version=hidden_text.SECURITY_REPLAY_PACKAGE_VERSION, security_replay=True)
                pages[0] = b"abc\n"
                with self.assertRaisesRegex(ValueError, "differs"):
                    verify_replay(lane, old, changed)

    def test_binary_and_library_must_both_match(self):
        expected = hidden_text.SECURITY_REPLAY_PACKAGE_VERSION
        with patch("scriptorium.perelman_djvu_security_replay.subprocess.run", side_effect=[SimpleNamespace(stdout=expected), SimpleNamespace(stdout=expected)]) as run:
            self.assertEqual(installed_version(), expected)
            self.assertEqual([call.args[0][-1] for call in run.call_args_list], ["djvulibre-bin", "libdjvulibre21"])
        with patch("scriptorium.perelman_djvu_security_replay.subprocess.run", side_effect=[SimpleNamespace(stdout=expected), SimpleNamespace(stdout=hidden_text.EXPECTED_PACKAGE_VERSION)]):
            with self.assertRaises(ValueError):
                installed_version()
