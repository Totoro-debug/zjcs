"""World packet source proofs must consume and authenticate both complete blocks."""
import json
import struct
import unittest

from bind_current_world_skeleton_packets import unpack
from prepare_unity_profession_skeleton_data import string, block


class WorldPacketTests(unittest.TestCase):
    def packet(self):
        skeleton = b'{"bones":[{"name":"root"}],"animations":{"idle":{}}}'
        atlas = b'{"body":{"page":"body.png","x":4,"y":8}}'
        raw = b'ZJCSWRLD' + struct.pack('<I', 1) + string('884_156692') + string('tree_SkeletonData')
        return raw + struct.pack('<f', 0.25) + block(skeleton) + block(atlas), skeleton, atlas

    def test_existing_producer_packet_keeps_both_complete_blocks(self):
        raw, skeleton, atlas = self.packet()
        manifest, name, scale, blocks, hashes = unpack(raw)
        self.assertEqual((manifest, name, scale), ('884_156692', 'tree_SkeletonData', 0.25))
        self.assertEqual(blocks, [json.loads(skeleton), json.loads(atlas)])
        self.assertEqual(len(hashes), 2)

    def test_trailing_or_missing_bytes_cannot_certify_a_packet(self):
        raw, _, _ = self.packet()
        for changed in (raw + b'ignored', raw[:-1]):
            with self.subTest(length=len(changed)), self.assertRaises(AssertionError):
                unpack(changed)

    def test_corrupt_decompressed_digest_cannot_certify_a_packet(self):
        raw, _, _ = self.packet()
        start = 12 + len(string('884_156692')) + len(string('tree_SkeletonData')) + 4
        corrupt = bytearray(raw)
        corrupt[start + 4] ^= 1
        with self.assertRaises(AssertionError):
            unpack(bytes(corrupt))


if __name__ == '__main__':
    unittest.main()
