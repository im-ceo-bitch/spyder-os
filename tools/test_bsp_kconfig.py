from pathlib import Path
from tempfile import TemporaryDirectory
import contextlib
import io
import unittest
from bsp_kconfig import check, read_config

ROOT = Path(__file__).resolve().parents[1]


class BSPKconfigTests(unittest.TestCase):
    def test_parser(self):
        with TemporaryDirectory() as d:
            f = Path(d) / '.config'
            f.write_text('CONFIG_RFKILL=m\n# CONFIG_TYPEC is not set\nCONFIG_CFG80211=y\n')
            self.assertEqual(read_config(f), {'RFKILL': 'm', 'TYPEC': 'n', 'CFG80211': 'y'})

    def test_gate_rejects_modules(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check({'CFG80211':'y'}, {'CFG80211':'m'}, ['CFG80211'], [], []), ['CFG80211'])

    def test_gate_accepts_explicit_disabled_and_builtin(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check({}, {'PHY_EXYNOS5_USBDRD':'y','RFKILL':'y','CFG80211':'y','BRCMFMAC':'y'}, ['PHY_EXYNOS5_USBDRD','RFKILL','CFG80211','BRCMFMAC'], ['TYPEC'], []), [])

    def test_gate_rejects_unexpected_typec(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check({}, {'TYPEC':'m'}, [], ['TYPEC'], []), ['TYPEC'])

    def test_build_keeps_dependencies_and_gate(self):
        s = (ROOT / 'boot/starlte/build-bsp.sh').read_text()
        self.assertIn('for opt in TYPEC ARM64', s)
        self.assertIn('WLAN_VENDOR_BROADCOM RFKILL CFG80211 BRCMFMAC', s)
        self.assertLess(s.index('olddefconfig'), s.index('tools/bsp_kconfig.py'))
        self.assertLess(s.index('tools/bsp_kconfig.py'), s.index('-j"$jobs" Image'))


if __name__ == '__main__':
    unittest.main()
