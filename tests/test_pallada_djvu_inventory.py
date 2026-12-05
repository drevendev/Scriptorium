from hashlib import sha1, sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scriptorium.pallada_djvu_inventory import (
    CARRIERS, PACKAGE_VERSION, Carrier, InventoryRefused, inspect_carrier, run_tool,
)


class PalladaDjvuInventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "test.djvu"
        self.data = b"AT&TFORM" + b"\x00\x00\x00\x08" + b"DJVMfixture"
        self.path.write_bytes(self.data)
        self.carrier = Carrier(6, "4/4d", len(self.data), sha1(self.data).hexdigest(), 3, 1118487037)
        self.outputs = [b"", b" \n\x0c", "Тест".encode("utf-8")]

    def fake_run(self, command):
        if command[0] == "djvused":
            return b"3\n"
        page = int(command[1].split("=")[1])
        return self.outputs[page - 1]

    def inspect(self, **kwargs):
        return inspect_carrier(self.path, self.carrier, package_version=PACKAGE_VERSION,
                               run=kwargs.get("run", self.fake_run))

    def test_inventory_preserves_physical_order_and_distinguishes_whitespace(self):
        result = self.inspect()
        self.assertEqual(result["carrier"]["sha256"], sha256(self.data).hexdigest())
        self.assertEqual([row["physical_page"] for row in result["pages"]], [1, 2, 3])
        self.assertEqual([row["nonwhitespace_codepoints"] for row in result["pages"]], [0, 0, 4])
        self.assertEqual(result["pages_with_nonwhitespace_output"], 1)
        self.assertEqual(result["total_extracted_codepoints"], 7)
        expected = b"".join(len(p).to_bytes(8, "big") + p for p in self.outputs)
        self.assertEqual(result["length_framed_page_output_sha256"], sha256(expected).hexdigest())
        self.assertNotIn("Тест", json.dumps(result, ensure_ascii=False))
        self.assertFalse(result["admitted_for_calibration"])
        self.assertFalse(result["m2_parity_admissible"])
        self.assertEqual(result["minimum_300k_from_body"], "NOT_RUN")
        self.assertEqual(result["reference_accuracy"], "NOT_RUN")

    def test_wrong_bytes_refused_before_tools(self):
        self.path.write_bytes(self.data[:-1] + b"X")
        with self.assertRaisesRegex(InventoryRefused, "CARRIER_IDENTITY_MISMATCH"):
            self.inspect(run=lambda _: self.fail("unexpected tool invocation"))

    def test_wrong_page_count_refused_before_text(self):
        with self.assertRaisesRegex(InventoryRefused, "PAGE_COUNT_MISMATCH"):
            self.inspect(run=lambda _: b"2\n")

    def test_invalid_utf8_refuses_without_payload(self):
        self.outputs[1] = b"private\xff"
        with self.assertRaisesRegex(InventoryRefused, "^INVALID_UTF8:PAGE_2$"):
            self.inspect()

    def test_wrong_version_refused(self):
        with self.assertRaisesRegex(InventoryRefused, "TOOL_VERSION_MISMATCH"):
            inspect_carrier(self.path, self.carrier, package_version="other",
                            run=lambda _: self.fail("unexpected tool invocation"))

    def test_warning_or_nonzero_never_leaks_payload(self):
        for rc, stderr in [(0, b"private warning"), (1, b"")]:
            with self.subTest(rc=rc), patch(
                "scriptorium.pallada_djvu_inventory.subprocess.run",
                return_value=subprocess.CompletedProcess([], rc, b"private text", stderr),
            ):
                with self.assertRaisesRegex(InventoryRefused, "^TOOL_EXIT_OR_WARNING$"):
                    run_tool(["djvutxt"])

    def test_provider_pins(self):
        self.assertEqual([CARRIERS[v].pages for v in (6, 7)], [406, 576])
        self.assertEqual([CARRIERS[v].byte_count for v in (6, 7)], [22235584, 27930547])
        self.assertEqual(CARRIERS[6].url.split("/commons/")[1][:4], "4/4d")
        self.assertEqual(CARRIERS[7].url.split("/commons/")[1][:4], "3/3d")
