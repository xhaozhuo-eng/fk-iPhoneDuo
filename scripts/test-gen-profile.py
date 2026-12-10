import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("gen_profile", ROOT / "scripts/gen-profile.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ProfileGeneratorTest(unittest.TestCase):
    def test_d27_generates_expected_cpp_values_and_stable_digest(self):
        p = module.load(ROOT / "profiles/d27ap-14,7.json")
        header = module.generate(p, Path("d27ap-14,7.json"))
        self.assertIn('kBuild[] = "24B156"', header)
        self.assertIn("kPanelWidth = 1170", header)
        self.assertIn("kPanelHeight = 2532", header)
        self.assertIn("kSha256[] =", header)

    def test_v68_unknown_patch_set_is_empty_and_dsc_is_x1(self):
        p = module.load(ROOT / "profiles/v68ap-19,4.json")
        self.assertEqual([], p["firmware"]["patchSets"])
        self.assertEqual("dyld_shared_cache_arm64e_x1", p["firmware"]["dyldCache"]["baseName"])
        self.assertEqual("V68AP", p["identity"]["model"])
        self.assertEqual(("0x8160", "0x0E"), (p["soc"]["chipId"], p["soc"]["boardId"]))
        self.assertEqual("RELEASE_ARM64_T8160", p["os"]["releaseArch"])
        self.assertEqual([(1398, 2034, 460), (1878, 2670, 430)],
                         [(x["widthPx"], x["heightPx"], x["ppi"]) for x in p["display"]["panels"]])

    def test_rejects_unsupported_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "invalid.json"
            data = module.load(ROOT / "profiles/d27ap-14,7.json")
            bad.write_text(json.dumps(dict(data, schemaVersion=99)), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "schema version"):
                module.load(bad)


if __name__ == "__main__":
    unittest.main()
