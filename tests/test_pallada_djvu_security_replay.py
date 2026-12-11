from copy import deepcopy
from hashlib import sha1, sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scriptorium import pallada_djvu_inventory as inventory
from scriptorium.pallada_djvu_scopes import PINS


class PalladaSecurityReplayTests(unittest.TestCase):
    def test_strict_version_and_exact_historical_projection(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.djvu"
            data = b"AT&TFORM" + b"\x00\x00\x00\x08" + b"DJVMfixture"
            path.write_bytes(data)
            carrier = inventory.Carrier(6, "4/4d", len(data), sha1(data).hexdigest(), 2, 1)
            pages = [b"", b"abc\n"]
            def run(command):
                return b"2\n" if command[0] == "djvused" else pages[int(command[1].split("=")[1]) - 1]
            old = inventory.inspect_carrier(path, carrier, package_version=inventory.PACKAGE_VERSION, run=run)
            digest = sha256((json.dumps(old, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")).hexdigest()
            pin = (*PINS[6][:2], digest, *PINS[6][3:])
            new_version = inventory.SECURITY_REPLAY_PACKAGE_VERSION
            with patch.dict(PINS, {6: pin}):
                new = inventory.inspect_carrier(path, carrier, package_version=new_version, run=run, security_replay=True)
                self.assertEqual(new["extractor"]["version"], new_version)
                self.assertFalse(new["admitted_for_calibration"])
                for version, mode in ((new_version, False), (inventory.PACKAGE_VERSION, True), ("other", True)):
                    with self.assertRaisesRegex(inventory.InventoryRefused, "TOOL_VERSION_MISMATCH"):
                        inventory.inspect_carrier(path, carrier, package_version=version, run=run, security_replay=mode)
                changed = deepcopy(new)
                changed["m2_parity_admissible"] = True
                with self.assertRaisesRegex(inventory.InventoryRefused, "SECURITY_REPLAY_INVENTORY_MISMATCH"):
                    inventory.verify_security_inventory(changed, 6)
                with self.assertRaisesRegex(inventory.InventoryRefused, "SECURITY_REPLAY_IDENTITY_MISMATCH"):
                    inventory.verify_security_inventory(new, 7)
                pages[1] = b"xyz\n"  # same counts, different bytes
                with self.assertRaisesRegex(inventory.InventoryRefused, "SECURITY_REPLAY_INVENTORY_MISMATCH"):
                    inventory.inspect_carrier(path, carrier, package_version=new_version, run=run, security_replay=True)

    def test_cli_checks_both_packages_and_refuses_warnings(self):
        version = inventory.SECURITY_REPLAY_PACKAGE_VERSION
        good = subprocess.CompletedProcess([], 0, version.encode(), b"")
        old = subprocess.CompletedProcess([], 0, inventory.PACKAGE_VERSION.encode(), b"")
        warning = subprocess.CompletedProcess([], 0, version.encode(), b"warning")
        with patch.object(inventory.subprocess, "run", side_effect=[good, good]) as run:
            inventory.require_cli_package_version(version, security_replay=True)
            self.assertEqual([call.args[0][-1] for call in run.call_args_list], ["djvulibre-bin", "libdjvulibre21"])
        for bad in (old, warning, subprocess.CompletedProcess([], 1, b"", b"")):
            with patch.object(inventory.subprocess, "run", side_effect=[good, bad]):
                with self.assertRaisesRegex(inventory.InventoryRefused, "TOOL_VERSION_MISMATCH"):
                    inventory.require_cli_package_version(version, security_replay=True)


if __name__ == "__main__":
    unittest.main()
