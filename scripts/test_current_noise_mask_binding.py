"""Reject cross-package shader reuse despite identical Unity shader names."""
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import current_battle_native_skill_graphs as converter
from validation_workspace import temporary_validation_directory


class NoiseMaskBindingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = temporary_validation_directory('noise-mask-binding-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.patch = patch.object(converter, 'ROOT', self.root)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        identity_patch = patch.object(converter, 'identity', lambda p: dict(
            path=p.relative_to(self.root).as_posix(), sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
        identity_patch.start()
        self.addCleanup(identity_patch.stop)
        self.cache = self.root / 'cache'
        self.folder = self.cache / 'native-export/ExportedProject/Assets/Shaders/Effect'
        self.folder.mkdir(parents=True)
        (self.cache / 'all-assets').mkdir()
        self.target = 'unity/Assets/Current_Noise_Mask_Pro_0.shader'
        target = self.root / self.target
        target.parent.mkdir(parents=True)
        target.write_bytes(b'current translated shader')
        Path(str(target) + '.meta').write_bytes(b'current target metadata')
        self.rows = [dict(name='Effect/Noise_Mask_Pro', object_sha256='apk',
                          input='inputs/Launch/launch_unityshaders.bundle'),
                     dict(name='Effect/Noise_Mask_Pro', object_sha256='online',
                          input='inputs/DefaultPackage/defaultpackage_unityshaders.bundle')]
        self.proof = dict(shaders=[dict(object_sha256='online',
            source=dict(bundle='defaultpackage_unityshaders.bundle'))],
            outputs=[dict(path=p.relative_to(self.root).as_posix(),
                          sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                     for p in (target, Path(str(target) + '.meta'))])
        self.write_meta('Noise_Mask_Pro', 'launch_unityshaders', 'a' * 32)
        self.write_meta('Noise_Mask_Pro_0', 'defaultpackage_unityshaders', 'b' * 32)

    def write_meta(self, name, bundle, guid):
        (self.folder / (name + '.asset.meta')).write_text(
            'guid: ' + guid + '\nNativeFormatImporter:\n  assetBundleName: ' + bundle + '\n', encoding='utf-8')

    def bind(self):
        (self.cache / 'all-assets/inventory.json').write_text(json.dumps(dict(shaders=self.rows)), encoding='utf-8')
        (self.root / 'proof.json').write_text(json.dumps(self.proof), encoding='utf-8')
        return converter.verified_noise_mask_binding(self.cache, reference_receipt='proof.json')

    def test_selects_online_bytes_and_metadata_instead_of_same_named_apk_shader(self):
        self.assertEqual({'b' * 32: dict(source='Shaders/Effect/Noise_Mask_Pro_0.asset',
                                      target=self.target)}, self.bind())

    def test_default_uses_current_shared_shader_receipt_after_fire_core_reuses_it(self):
        expected = self.bind()
        folder = self.root / 'assets/reference/battle-animation'
        folder.mkdir(parents=True)
        (folder / 'conqueror-current-graphs-source-manifest.json').write_text(
            json.dumps(self.proof), encoding='utf-8')
        (folder / 'fire-core-current-skill-graphs-source-manifest.json').write_text(
            json.dumps(dict(shaders=[], outputs=[])), encoding='utf-8')
        self.assertEqual(expected, converter.verified_noise_mask_binding(self.cache))

    def test_refuses_a_receipt_for_other_official_bytes(self):
        self.proof['shaders'][0]['object_sha256'] = 'retired'
        with self.assertRaises(ValueError):
            self.bind()

    def test_refuses_ambiguous_export_metadata_for_the_selected_package(self):
        self.write_meta('Noise_Mask_Pro_1', 'defaultpackage_unityshaders', 'c' * 32)
        with self.assertRaises(ValueError):
            self.bind()

    def test_refuses_modified_installed_translation(self):
        (self.root / self.target).write_bytes(b'unrecorded replacement')
        with self.assertRaises(AssertionError):
            self.bind()


if __name__ == '__main__':
    unittest.main()
