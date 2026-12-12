"""Verify packaged Map15 Resources against their generated receipt."""
import hashlib
import json
import unittest

from prepare_unity_map15_group_data import OUT, RECEIPT, ROOT


class Map15GroupDataTests(unittest.TestCase):
    def test_installed_group_is_complete_and_hash_locked(self):
        receipt = json.loads(RECEIPT.read_bytes())
        catalog = json.loads((OUT / "group-catalog.json").read_bytes())
        official = json.loads((ROOT / "official-source.json").read_bytes())
        self.assertEqual(receipt["manifest"], official["active"])
        self.assertEqual(catalog["manifest"], receipt["manifest"])
        profile = official["profiles"][receipt["manifest"]]
        self.assertEqual(receipt["apk_sha256"], profile["apk"]["sha256"])
        self.assertTrue(all(row["manifest"] == receipt["manifest"] for row in receipt["inputs"]))
        self.assertTrue(all(row["manifest"] == receipt["manifest"]
                            for row in receipt["template_sources"].values()))
        for path, expected in receipt["tools"].items():
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), expected, path)
        self.assertEqual(receipt["counts"]["maps"], 60)
        self.assertEqual(receipt["counts"]["regions"], 118)
        self.assertEqual(receipt["counts"]["placements"], 2899)
        self.assertEqual(receipt["counts"]["templates"], 88)
        self.assertEqual(receipt["counts"]["templateComponents"], 779)
        self.assertEqual(receipt["counts"]["components"], 23303)
        self.assertEqual(len(catalog["maps"]), 60)

        for record in receipt["outputs"]:
            path = ROOT / record["path"]
            payload = path.read_bytes()
            self.assertIn(record["sha256"], (hashlib.sha256(payload).hexdigest(),
                hashlib.sha256(payload.replace(b"\r\n", b"\n")).hexdigest()), record["path"])

        placements = 0
        for row in catalog["maps"]:
            payload = json.loads((OUT / "maps" / (str(row["ClassId"]) + ".json")).read_bytes())
            self.assertEqual(payload["manifest"], receipt["manifest"])
            self.assertEqual(payload["map"]["ClassId"], row["ClassId"])
            self.assertEqual(payload["map"]["NextMapClassId"], row["NextMapClassId"])
            self.assertEqual(len(payload["regions"]), row["RegionCount"])
            placed = payload["regionData"]["placement"]["entities"]
            self.assertEqual(len(placed), row["PlacementCount"])
            components = payload["entityComponents"]
            self.assertEqual({str(item["id"]) for item in placed}, {str(item["id"]) for item in components})
            self.assertTrue(all(component["name"] and component["json"]
                                for entity in components for component in entity["components"]))
            placements += len(placed)

        self.assertEqual(placements, 2899)
        entrance = json.loads((OUT / "maps/15.json").read_bytes())
        self.assertEqual(entrance["map"]["NextMapClassId"], 42001)
        self.assertEqual(entrance["regions"][0]["LimitServerRank"], 5)
        templates = json.loads((OUT / "entity-templates.json").read_bytes())["templates"]
        self.assertEqual(len(templates), 88)
        self.assertTrue(all(template["entityClassId"] > 0 and template["components"]
                            for template in templates))


if __name__ == "__main__":
    unittest.main()
