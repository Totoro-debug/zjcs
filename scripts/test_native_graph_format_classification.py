"""Regress native graph format decisions independently of visual payload values."""
import copy
from pathlib import Path
import unittest
import uuid

from finalize_current_grid_entity_assets import layout, file_layout
from validation_workspace import validation_root


class NativeGraphFormatTests(unittest.TestCase):
    def test_particle_mesh_reference_can_be_filled_without_a_format_change(self):
        before = {'ParticleSystemRenderer': {'serializedVersion': 6, 'm_RenderMode': 0, 'm_Mesh': {'fileID': 0}}}
        after = copy.deepcopy(before)
        after['ParticleSystemRenderer'].update(m_RenderMode=4,
            m_Mesh={'fileID': 4300000, 'guid': '6878fde5ba495493ae0bbf99a29ceeec', 'type': 2})
        self.assertEqual(layout(before), layout(after))

    def test_particle_sprite_animation_frames_are_values(self):
        before = {'TextureSheetAnimationModule': {'sprites': [{'sprite': {'fileID': 0}}]}}
        after = {'TextureSheetAnimationModule': {'sprites': [
            {'sprite': {'fileID': 21300000, 'guid': identity * 32, 'type': 2}} for identity in ('a', 'b', 'c', 'd')]}}
        self.assertEqual(layout(before), layout(after))

    def test_serializer_version_change_requires_validation(self):
        self.assertNotEqual(layout({'serializedVersion': 2}), layout({'serializedVersion': 3}))

    def test_replacing_a_script_type_requires_validation(self):
        before = {'m_Script': {'fileID': 11500000, 'guid': 'a' * 32, 'type': 3}}
        after = {'m_Script': {'fileID': 11500000, 'guid': 'b' * 32, 'type': 3}}
        self.assertNotEqual(layout(before), layout(after))

    def test_ec_managed_view_type_and_added_fields_require_validation(self):
        before = {'type': {'class': 'LegacyView', 'ns': 'Views', 'asm': 'Views'}, 'data': {}}
        after = {'type': {'class': 'CurrentView', 'ns': 'Views', 'asm': 'Views'}, 'data': {}}
        self.assertNotEqual(layout(before), layout(after))
        self.assertNotEqual(layout({'mECViews': []}), layout({'mECViews': [], 'references': {'version': 2}}))

    def test_mesh_channel_storage_change_requires_validation(self):
        before = {'m_Channels': [{'stream': 0, 'offset': 0, 'format': 0, 'dimension': 3}]}
        after = {'m_Channels': [{'stream': 0, 'offset': 0, 'format': 2, 'dimension': 3}]}
        self.assertNotEqual(layout(before), layout(after))
        self.assertNotEqual(layout({'m_IndexFormat': 0}), layout({'m_IndexFormat': 1}))

    def test_texture_storage_change_requires_validation(self):
        self.assertNotEqual(layout({'m_TextureFormat': 4}), layout({'m_TextureFormat': 1}))
        self.assertNotEqual(layout({'m_MipCount': 1}), layout({'m_MipCount': 4}))

    def test_sprite_keys_tags_and_physics_vertices_are_typed_values(self):
        before = {'m_RenderDataKey': {'a' * 32: 0}, 'm_AtlasTags': [], 'm_PhysicsShape': []}
        after = {'m_RenderDataKey': {'b' * 32: 21300000}, 'm_AtlasTags': ['sheet'],
            'm_PhysicsShape': [[{'x': 0, 'y': 0}, {'x': 1.0, 'y': 1.0}]]}
        self.assertEqual(layout(before), layout(after))
        after['m_PhysicsShape'][0][0]['z'] = 0
        self.assertNotEqual(layout(before), layout(after))

    def test_empty_sprite_byte_buffer_spellings_have_one_format(self):
        work = validation_root() / ('native-graph-format-' + uuid.uuid4().hex)
        work.mkdir()
        before, after = work / 'empty.prefab', work / 'quoted.prefab'
        header = '%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!213 &21300000\nSprite:\n  m_AtlasRD:\n'
        try:
            before.write_text(header + '    m_IndexBuffer:\n    _typelessdata:\n', encoding='utf-8')
            after.write_text(header + "    m_IndexBuffer: ''\n    _typelessdata: ''\n", encoding='utf-8')
            self.assertEqual(file_layout(before), file_layout(after))
        finally:
            before.unlink(missing_ok=True); after.unlink(missing_ok=True); work.rmdir()


if __name__ == '__main__':
    unittest.main()
