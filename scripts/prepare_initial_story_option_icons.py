"""Bind the original initial-weapon option Sprite through the shared native converter."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess

import yaml
from UnityPy.classes.PPtr import PPtr

from official_apk import Apk, ROOT
from prepare_current_creation_ui_sprites import CurrentUiSprites
from prepare_current_partner_native import documents
from prepare_partner_card_native import Dumper
from prepare_unity_profession_character_resources import meta
from official_unity_schema import ScriptSchemas
from prepare_unity_profession_reward_sprites import fields, source_header

DEST = ROOT / 'unity/Assets/Official/Home/InitialStoryOptionIcons'
CATALOG = ROOT / 'unity/Assets/Game/Resources/Home/HomeStoryOptionAssets.asset'
PROOF = ROOT / 'assets/reference/character-creation/initial-story-option-icons-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    previous = CATALOG.read_bytes()
    original_catalog_sha256 = sha(previous)
    if PROOF.exists():
        proof = json.loads(PROOF.read_bytes())
        if sha(previous) != proof['outputs'][CATALOG.relative_to(ROOT).as_posix()]:
            raise ValueError('Preserve changed story option bindings')
        original_catalog_sha256 = proof['previous_catalog_sha256']
    outputs, dependencies = {}, {}
    listed = subprocess.run(['rg', '--files', 'unity/Assets', '-g', '*.meta'],
        cwd=ROOT, capture_output=True, text=True, check=True)
    guid_paths = {}
    for name in listed.stdout.splitlines():
        with (ROOT / name).open('rb') as stream:
            match = re.search(rb'(?m)^guid: ([0-9a-f]{32})', stream.read(256))
        if match:
            guid_paths.setdefault(match[1].decode(), []).append(name)
    with Apk.current() as apk:
        converter = CurrentUiSprites(apk, work / 'initial-story-option-icons')
        original, = [obj for obj in apk.objects('defaultpackage_assets_image_ui_dialogue.bundle')
            if obj.type.name == 'Sprite' and obj.read().m_Name == 'Iconarrow']
        sprite = converter.sprite(original)

        def install(row, kind):
            source = ROOT / row['path']
            raw = source.read_bytes()
            if sha(raw) != row['sha256']:
                raise ValueError('Staged original option dependency changed')
            matches = guid_paths.get(row['guid'], [])
            if len(matches) > 1:
                raise ValueError('Duplicate original dependency GUID: ' + row['guid'])
            if matches:
                target = (ROOT / matches[0]).with_suffix('')
                if target.read_bytes().replace(b'\r\n', b'\n') != raw.replace(b'\r\n', b'\n'):
                    raise ValueError('Canonical option dependency differs: ' + str(target))
                for path in (target, Path(str(target) + '.meta')):
                    dependencies[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
            else:
                target = DEST / (kind + '-' + row['guid'] + '.asset')
                target.parent.mkdir(parents=True, exist_ok=True)
                for suffix in ('', '.meta'):
                    payload = Path(str(source) + suffix).read_bytes()
                    dest = Path(str(target) + suffix)
                    if dest.exists() and dest.read_bytes() != payload:
                        raise ValueError('Preserve changed option dependency: ' + str(dest))
                    dest.write_bytes(payload)
                    outputs[dest.relative_to(ROOT).as_posix()] = sha(payload)
            return dict(row, path=target.relative_to(ROOT).as_posix())

        editor = Path('D:/Tool/Unity/Editor/Data')
        schemas = ScriptSchemas({
            'Unity.TextMeshPro': ROOT / 'unity/Library/ScriptAssemblies/Unity.TextMeshPro.dll',
            'UnityEngine.TextCoreFontEngineModule': editor / 'Managed/UnityEngine/UnityEngine.TextCoreFontEngineModule.dll',
            'netstandard': editor / 'NetStandard/ref/2.1.0/netstandard.dll',
        }, code_root=apk.source.prepared_path / 'official-code')
        font = apk.asset('textmesh_pro_assets_sprite_assets_profession', '/Profession.asset')
        original_fields = schemas.read(font)
        if original_fields['m_Name'] != 'Profession' or original_fields['fallbackSpriteAssets']:
            raise ValueError('Inspect original profession sprite font dependencies')
        font_texture = PPtr(**original_fields['spriteSheet'], assetsfile=font.assets_file).deref()
        font_texture = install(converter.texture(font_texture), 'texture')
        material = PPtr(**original_fields['material'], assetsfile=font.assets_file).deref()
        material_fields = material.read_typetree()
        if material.read().m_Shader.read().m_ParsedForm.m_Name != 'TextMeshPro/Sprite':
            raise ValueError('Inspect original profession sprite shader')

        def native_asset(path, class_id, file_id, body):
            raw = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!' + str(class_id)
                + ' &' + str(file_id) + '\n' + yaml.dump(body, Dumper=Dumper, sort_keys=False)).encode()
            if path.exists() and path.read_bytes() != raw:
                raise ValueError('Preserve changed original sprite font: ' + str(path))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            if not Path(str(path) + '.meta').exists(): meta(path, native=True)
            for output in (path, Path(str(path) + '.meta')):
                outputs[output.relative_to(ROOT).as_posix()] = sha(output.read_bytes())
            return dict(fileID=file_id, guid=re.search(r'(?m)^guid: (\w+)',
                Path(str(path) + '.meta').read_text())[1], type=2)

        common_material = ROOT / 'unity/Assets/Game/Resources/Map11/UI/Common.mat'
        common_sprite = ROOT / 'unity/Assets/Game/Resources/Map11/UI/Common.asset'
        dependencies[common_material.relative_to(ROOT).as_posix()] = sha(common_material.read_bytes())
        dependencies[common_sprite.relative_to(ROOT).as_posix()] = sha(common_sprite.read_bytes())
        native_material = source_header()
        native_material.update(copy.deepcopy(material_fields))
        native_material['m_Shader'] = next(iter(documents(common_material.read_text()).values()))['Material']['m_Shader']
        native_material['serializedVersion'] = 8
        native_material['stringTagMap'] = dict(native_material['stringTagMap'])
        properties = native_material['m_SavedProperties']
        for key, values in list(properties.items()):
            if key == 'm_TexEnvs':
                for name, value in values:
                    tex = PPtr(**value['m_Texture'], assetsfile=material.assets_file).deref()
                    original_texture = PPtr(**original_fields['spriteSheet'], assetsfile=font.assets_file).deref()
                    if tex.path_id != original_texture.path_id or tex.assets_file.name != original_texture.assets_file.name:
                        raise ValueError('Inspect additional profession material texture')
                    value['m_Texture'] = dict(fileID=2800000, guid=font_texture['guid'], type=2)
            properties[key] = [{name: value} for name, value in values]
        properties['serializedVersion'] = 3
        material_ref = native_asset(DEST / 'Profession.mat', 21, 2100000, {'Material': native_material})
        native_font = source_header()
        native_font.update(copy.deepcopy(original_fields))
        native_font['m_Script'] = next(iter(documents(common_sprite.read_text()).values()))['MonoBehaviour']['m_Script']
        native_font['m_GameObject'] = dict(fileID=0)
        native_font['material'] = material_ref
        native_font['spriteSheet'] = dict(fileID=2800000, guid=font_texture['guid'], type=2)
        glyph_sprites = []
        for glyph in native_font['m_SpriteGlyphTable']:
            pointer = glyph['sprite']
            if pointer['m_PathID']:
                original_sprite = PPtr(**pointer, assetsfile=font.assets_file).deref()
                binding = install(converter.sprite(original_sprite), 'sprite')
                glyph_sprites.append(binding)
                glyph['sprite'] = dict(fileID=21300000, guid=binding['guid'], type=2)
        native_font = fields(native_font)
        font_ref = native_asset(DEST / 'Profession.asset', 114, 11400000, {'MonoBehaviour': native_font})
        textures = [install(row, 'texture') for row in converter.textures.values()]
        sprite = install(sprite, 'sprite')
        if DEST.exists():
            if not Path(str(DEST) + '.meta').exists(): meta(DEST, folder=True)
            outputs[Path(str(DEST) + '.meta').relative_to(ROOT).as_posix()] = sha(Path(str(DEST) + '.meta').read_bytes())
        source_doc, = documents(previous.decode()).values()
        source_doc['MonoBehaviour']['IconArrow'] = dict(fileID=21300000, guid=sprite['guid'], type=2)
        source_doc['MonoBehaviour']['Profession'] = font_ref
        encoded = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n'
            + yaml.dump(source_doc, Dumper=Dumper, sort_keys=False)).encode()
        CATALOG.write_bytes(encoded)
        outputs[CATALOG.relative_to(ROOT).as_posix()] = sha(encoded)
        inputs = [Path(__file__).resolve(), ROOT / 'scripts/prepare_current_creation_ui_sprites.py',
            ROOT / 'scripts/prepare_current_creation_skin_icons.py', ROOT / 'scripts/prepare_unity_map12_team_panel_sprites.py',
            ROOT / 'scripts/prepare_unity_profession_reward_sprites.py', ROOT / 'scripts/official_unity_schema.py']
        runtime = [ROOT / 'unity/Assets/Game/Runtime/Offline/HomeUI/HomeStoryOptionAssets.cs',
            ROOT / 'unity/Assets/Game/Runtime/Offline/HomeStoryDialog/HomeStoryDialogServices.cs']
        PROOF.write_text(json.dumps(dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
            previous_catalog_sha256=original_catalog_sha256, binding=dict(path='UI/Dialogue/Iconarrow', field='IconArrow', native=sprite),
            sprites=[sprite] + glyph_sprites, textures=textures, inputs={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in inputs},
            profession=dict(source=apk.provenance(font), object_sha256=sha(font.get_raw_data()),
                fields=original_fields, material=dict(source=apk.provenance(material), fields=material_fields),
                schemas=schemas.records),
            outputs=outputs, dependencies=dependencies,
            runtime={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in runtime}), ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        print('Bound original initial weapon option Sprite:', sprite['path'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
