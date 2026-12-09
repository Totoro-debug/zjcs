import hashlib
import json
import struct
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from map10_geometry import Map10GeometryError, decode


class Map10GeometryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.map_root = ROOT / "unity/Assets/Official/World/Map/10"
        cls.receipt = json.loads((cls.map_root / "rendering-source-manifest.json").read_bytes())
        cls.raw = (cls.map_root / cls.receipt["geometry"]["unityPath"]).read_bytes()

    def test_decodes_pinned_official_geometry_and_texture_sources(self):
        raw = self.raw
        self.assertEqual(hashlib.sha256(raw).hexdigest(), self.receipt["geometry"]["sha256"])
        batches = decode(raw)

        self.assertEqual(len(batches), 1404)
        self.assertEqual(sum(len(batch["positions"]) // 2 for batch in batches), 17856)
        self.assertEqual(sum(len(batch["indices"]) for batch in batches), 26784)
        self.assertEqual(len({batch["metadata"]["texture"] for batch in batches}), 166)
        self.assertEqual(sum(batch["metadata"].get("effect", {}).get("kind") == "submersion"
                             for batch in batches), 26)
        textures = {item["uri"]: item for item in self.receipt["textures"]}
        referenced = {batch["metadata"]["texture"] for batch in batches}
        for uri in referenced:
            with self.subTest(texture=uri):
                texture = textures[uri]
                payload = (self.map_root / texture["path"]).read_bytes()
                self.assertEqual(len(payload), texture["bytes"])
                self.assertEqual(hashlib.sha256(payload).hexdigest(), texture["sha256"])
        self.assertEqual(batches[-1]["identifier"], None)

    def test_rejects_truncated_batch(self):
        raw = self.raw
        with self.assertRaises(Map10GeometryError):
            decode(raw[:-1])

    def test_rejects_index_outside_vertex_payload(self):
        raw = bytearray(self.raw)
        vertex_offset = 16 + struct.unpack_from("<I", raw, 12)[0]
        vertices = struct.unpack_from("<I", raw, vertex_offset)[0]
        first_index = vertex_offset + 4 + vertices * 32 + 4
        struct.pack_into("<I", raw, first_index, vertices)
        with self.assertRaisesRegex(Map10GeometryError, "index exceeds its vertex count"):
            decode(bytes(raw))


if __name__ == "__main__":
    unittest.main()
