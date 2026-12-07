"""Exercise committed GUID, Resources and shader dependencies through real Git trees."""
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import stage_committed_asset_closure as closure


class ShaderClosureTests(unittest.TestCase):
    def test_original_texture_resource_addresses_follow_the_committed_tree(self):
        validation = closure.ROOT / 'output/validation'
        validation.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='texture-closure-', dir=validation) as directory:
            root = Path(directory).resolve()
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            subprocess.run(['git', 'config', 'core.autocrlf', 'false'], cwd=root, check=True)
            inputs = {
                'Assets/Scene.asset': b'm_Textures: {guid: ' + b'1' * 32 + b'}\n',
                'Assets/Bindings/Textures.asset': (
                    b'textures:\n  - {Guid: ' + b'a' * 32 + b', Resource: Actors/Base}\n'
                    b'  - Guid: ' + b'b' * 32 + b'\n    Resource: "Actors/Palette"\n'),
                'Assets/Appearance/Resources/Actors/Base.asset': b'Texture2D:\n  m_Name: Base\n',
                'Assets/Other/Resources/Actors/Base.mat': b'Material:\n  m_Name: Base\n',
                'Assets/Appearance/Resources/Actors/Palette.asset': b'Texture2D:\n  m_Name: Palette\n',
                'Assets/Appearance/Resources/Actors/Unused.asset': b'unreferenced texture\n',
            }
            for number, (name, data) in enumerate(list(inputs.items())):
                inputs[name + '.meta'] = ('guid: ' + str(number) * 32 + '\n').encode()
            for name, data in inputs.items():
                path = root / 'unity' / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            subprocess.run(['git', 'add', '.'], cwd=root, check=True)
            subprocess.run(['git', '-c', 'commit.gpgsign=false', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                'commit', '-qm', 'Texture fixture'], cwd=root, check=True)
            work = root / 'output/validation/texture-closure'
            work.mkdir(parents=True)
            (work / '.zjcs-validation.json').write_text('{}')
            (root / 'unity/Assets/Bindings/Textures.asset').write_bytes(b'changed checkout')
            (root / 'unity/Assets/Appearance/Resources/Actors/Base.asset').write_bytes(b'changed texture')
            expected = {name: data for name, data in inputs.items() if '/Unused.asset' not in name}
            with patch.object(closure, 'ROOT', root):
                for attempt in range(2):
                    with self.subTest(cached_index=bool(attempt)):
                        outputs = closure.stage(work, 'HEAD', ['unity/Assets/Scene.asset'])
                        self.assertEqual(set(outputs), {'unity/' + name for name in expected})
                        for name, data in expected.items():
                            self.assertEqual((work / 'world-unity' / name).read_bytes(), data)
                            self.assertEqual(outputs['unity/' + name], hashlib.sha256(data).hexdigest())

    def test_shader_headers_follow_the_committed_tree_with_and_without_cached_index(self):
        validation = closure.ROOT / 'output/validation'
        validation.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='shader-closure-', dir=validation) as directory:
            root = Path(directory).resolve()
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            subprocess.run(['git', 'config', 'core.autocrlf', 'false'], cwd=root, check=True)
            inputs = {
                'Assets/Font.mat': b'Material:\n  m_Shader: {guid: ' + b'1' * 32 + b'}\n',
                'Assets/Shaders/Font.shader': b'#include "UnityCG.cginc"\n#include "Headers/Font.cginc"\n',
                'Assets/Shaders/Headers/Font.cginc': b'#include_with_pragmas "../Shared.hlsl"\n',
                'Assets/Shaders/Shared.hlsl': b'#include "Assets/Shaders/Headers/Font.cginc"\nfloat coverage;\n',
            }
            for number, (name, data) in enumerate(list(inputs.items())):
                inputs[name + '.meta'] = ('guid: ' + str(number) * 32 + '\n').encode()
            for name, data in inputs.items():
                path = root / 'unity' / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            subprocess.run(['git', 'add', '.'], cwd=root, check=True)
            subprocess.run(['git', '-c', 'commit.gpgsign=false', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                'commit', '-qm', 'Shader fixture'], cwd=root, check=True)
            work = root / 'output/validation/shader-closure'
            work.mkdir(parents=True)
            (work / '.zjcs-validation.json').write_text('{}')
            # The checkout may move on while validation remains pinned to its commit.
            (root / 'unity/Assets/Shaders/Headers/Font.cginc').write_bytes(b'changed checkout')
            with patch.object(closure, 'ROOT', root):
                for attempt in range(2):
                    with self.subTest(cached_index=bool(attempt)):
                        outputs = closure.stage(work, 'HEAD', ['unity/Assets/Font.mat'])
                        self.assertEqual(set(outputs), {'unity/' + name for name in inputs})
                        for name, data in inputs.items():
                            self.assertEqual((work / 'world-unity' / name).read_bytes(), data)
                            self.assertEqual(outputs['unity/' + name], hashlib.sha256(data).hexdigest())


if __name__ == '__main__':
    unittest.main()
