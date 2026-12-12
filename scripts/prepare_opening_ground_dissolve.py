"""Recover the pinned opening GroundDissolve shader and verify its native bindings."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from prepare_opening_battlefield import StageScene, BUNDLE, VISUAL_PATH, HOST_PATH, read_ground_dissolve
from convert_current_windows_shaders import translate_shader
from prepare_current_battle_hud import work_directory

TARGET = ROOT / 'unity/Assets/Official/Opening/Battlefield/Resources/OpeningBattlefield/GroundDissolve.shader'
RECEIPT = ROOT / 'assets/reference/character-creation/opening-ground-dissolve-source-manifest.json'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)


def build(work):
    work = work_directory(work) / 'opening-ground-dissolve'
    (work / 'Sources').mkdir(parents=True, exist_ok=True)
    apk = Apk.current()
    scene = StageScene(apk, BUNDLE, VISUAL_PATH)
    host = StageScene(apk, BUNDLE, HOST_PATH)
    ground = read_ground_dissolve(scene, host)
    material = host.asset.objects[int(ground['material']['source']['path_id'])]
    shader = material.read().m_Shader.deref()
    translated, programs, stripped = translate_shader(shader.read(), 'ground-dissolve', work)
    if stripped:
        raise ValueError('Opening ground dissolve has untranslated passes')
    # The desktop project retains URP 2D: preserve the native pipeline/pass
    # selection tags as well as every executable variant and render state.
    write(TARGET, translated)
    guid = hashlib.md5(('zjcs:opening:ground-dissolve:' + current_version()).encode()).hexdigest()
    meta = f'fileFormatVersion: 2\nguid: {guid}\nShaderImporter:\n  externalObjects: {{}}\n  defaultTextures: []\n  nonModifiableTextures: []\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n'
    write(Path(str(TARGET) + '.meta'), meta.encode())
    bindings = []
    for obj in scene.asset.objects.values():
        if obj.type.name not in ('SpriteRenderer', 'TilemapRenderer'):
            continue
        value = obj.read()
        bindings.append(dict(renderer=scene.record(obj, obj.type.name),
            materials=[scene.record(p.deref(), 'Material') for p in value.m_Materials if p.path_id]))
    references = [b for b in bindings if any(m['cab'] == material.assets_file.name
        and m['path_id'] == str(material.path_id) for m in b['materials'])]
    # This check intentionally prevents inventing assignments to flattened
    # geometry. If the pinned native prefab changes, migrate its actual slots.
    if references:
        raise ValueError('Ground dissolve now has native renderer slots; migrate these before regenerating')
    dependencies = ['prepare_opening_ground_dissolve.py', 'prepare_opening_battlefield.py',
        'convert_current_windows_shaders.py', 'current_shader_programs.py', 'current_vulkan_shader.py',
        'official_platform_shader_programs.py', 'prepare_unity_map13_entity_shaders.py',
        'prepare_unity_map13_environment_shader.py', 'prepare_unity_map13_pipeline_shaders.py',
        'prepare_unity_map13_water_shaders.py', 'prepare_battle_hud_materials.py']
    code = ROOT / '.tools/source-packages/current' / apk.version / 'official-code/client-source'
    receipt = dict(manifest=apk.version, material=ground['material']['source'],
        controller=ground['source'], shader=ground['material']['shaderSource'],
        programs=[{k: v for k, v in p.items() if k != 'path'} for p in programs],
        renderer_bindings=bindings, ground_material_renderer_references=references,
        platform_adaptation='Original GLES executable translated to Windows HLSL; native URP 2D tags and render state retained',
        code=[dict(name=name, sha256=digest((code / name).read_bytes()))
              for name in ('GroundDissolve.cs', 'MyPlayableGroundEffect.cs')],
        generators=[dict(path='scripts/' + name, sha256=digest((ROOT/'scripts'/name).read_bytes())) for name in dependencies],
        outputs=[dict(path=p.relative_to(ROOT).as_posix(), sha256=digest(p.read_bytes()))
                 for p in (TARGET, Path(str(TARGET) + '.meta'))])
    write(RECEIPT, (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode())
    print('OPENING_GROUND_DISSOLVE_RECOVERED', len(programs), 'programs;', len(bindings), 'native renderer slots checked')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    build(parser.parse_args().work)
