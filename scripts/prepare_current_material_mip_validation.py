"""Prepare complete-mip GPU and original particle lifecycle checks in an isolated project."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import uuid

from official_apk import ROOT
from prepare_current_hud_images_validation import copy_asset_closure
from refresh_current_weapon_meshes import documents


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve() and (work / '.zjcs-validation.json').is_file()
    project = work / 'unity-project'
    assert not project.exists()
    editor = project / 'Assets/Editor'
    editor.mkdir(parents=True)
    inputs = {}

    def copy(source, target=None):
        raw = source.read_bytes()
        inputs[source.relative_to(ROOT).as_posix()] = sha(raw)
        target = target or project / source.relative_to(ROOT / 'unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)

    for name in ('ProjectVersion.txt', 'ProjectSettings.asset', 'GraphicsSettings.asset', 'QualitySettings.asset', 'TagManager.asset'):
        copy(ROOT / 'unity/ProjectSettings' / name)
    settings = project / 'ProjectSettings/ProjectSettings.asset'
    text = settings.read_text(encoding='utf-8-sig')
    text = re.sub(r'(?m)^  companyName:.*$', '  companyName: ZjcsValidation', text)
    text = re.sub(r'(?m)^  productName:.*$', '  productName: MaterialMips_' + work.name.rsplit('-', 1)[-1], text)
    settings.write_text(text, encoding='utf-8')
    manifest = json.loads((ROOT / 'unity/Packages/manifest.json').read_bytes())
    for name, value in manifest['dependencies'].items():
        if value.startswith('file:'):
            manifest['dependencies'][name] = 'file:' + (ROOT / 'unity/Packages' / value[5:]).as_posix()
    (project / 'Packages').mkdir()
    (project / 'Packages/manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    texture_proof = json.loads((ROOT / 'assets/reference/current-multi-mip-material-textures-source-manifest.json').read_bytes())
    material_proof = json.loads((ROOT / 'assets/reference/current-multi-mip-materials-source-manifest.json').read_bytes())
    assert len(texture_proof['outputs']) == 6 and len(material_proof['outputs']) == 7
    paths = [ROOT / r['path'] for r in material_proof['outputs']]
    pipeline = ROOT / 'unity/Assets/Official/World/Map/13/NativePipeline'
    paths.extend(pipeline.rglob('*.asset'))
    paths.append(ROOT / 'unity/Assets/UniversalRenderPipelineGlobalSettings.asset')
    copied = copy_asset_closure(project, paths)
    for path in copied:
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        meta = Path(str(path) + '.meta')
        if meta.is_file():
            inputs[meta.relative_to(ROOT).as_posix()] = sha(meta.read_bytes())
    materials = []
    guids = {}
    for row in material_proof['outputs']:
        path = row['path']
        assert sha((ROOT / path).read_bytes()) == row['sha256']
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / (path + '.meta')).read_bytes())[1].decode()
        guids[guid] = path.removeprefix('unity/')
        materials.append(dict(path=path.removeprefix('unity/'), guid=guid))
    textures = []
    for row in texture_proof['outputs']:
        fields = next(iter(documents((ROOT / row['path']).read_bytes()).values()))['Texture2D']
        textures.append(dict(path=row['path'].removeprefix('unity/'), pixels_sha256=row['pixels_sha256'],
            width=int(fields['m_Width']), height=int(fields['m_Height']), format=int(fields['m_TextureFormat']),
            readable=bool(int(fields['m_IsReadable'])), settings={k: float(v) if k == 'm_MipBias' else int(v)
                for k, v in fields['m_TextureSettings'].items() if k != 'serializedVersion'},
            mips=[dict(level=m['level'], width=m['width'], height=m['height'],
                rgba_size=m.get('native_size', m.get('rgba_size')), rgba_sha256=m.get('native_sha256', m.get('rgba_sha256'))) for m in row['mips']]))
    source = ROOT / 'unity/Assets/Official/ProfessionUI/Native/Prefabs/UI/Profession/ProfessionUpgradePropItem.prefab'
    raw = source.read_bytes()
    inputs[source.relative_to(ROOT).as_posix()] = sha(raw)
    docs = documents(raw)
    blocks = {}
    for match in re.finditer(rb'(?ms)^--- !u!(\d+) &(-?\d+)[^\r\n]*\r?\n.*?(?=^--- !u!|\Z)', raw):
        blocks[int(match[2])] = (int(match[1]), match[0])
    particles = []
    for oid, (kind, block) in blocks.items():
        if kind != 199:
            continue
        renderer = docs[oid]['ParticleSystemRenderer']
        matched = [r for r in renderer['m_Materials'] if r.get('guid') in guids]
        if not matched:
            continue
        assert len(matched) == 1 and len(renderer['m_Materials']) == 1
        go_id = renderer['m_GameObject']['fileID']
        go = docs[go_id]['GameObject']
        component_ids = [r['component']['fileID'] for r in go['m_Component']]
        assert sorted(blocks[i][0] for i in component_ids) == [4, 198, 199]
        transform_id = next(i for i in component_ids if blocks[i][0] == 4)
        transform = docs[transform_id]['Transform']
        assert not transform['m_Children']
        ids = [go_id] + component_ids
        selected = []
        for identifier in ids:
            payload = blocks[identifier][1]
            if identifier == transform_id:
                payload, count = re.subn(rb'(?m)^(  m_Father: \{fileID: )-?\d+(\})', rb'\g<1>0\2', payload)
                assert count == 1
            selected.append(payload)
        payload = b'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n' + b''.join(selected)
        assert {int(v) for v in re.findall(rb'\{fileID: (-?\d+)\}', payload)}.issubset({0, *ids})
        relative = 'Assets/MaterialMipParticles/Particle-' + str(len(particles)) + '.prefab'
        target = project / relative
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(payload)
        guid = uuid.uuid5(uuid.NAMESPACE_URL, work.name + '/' + relative).hex
        Path(str(target) + '.meta').write_text('fileFormatVersion: 2\nguid: ' + guid + '\nPrefabImporter:\n  externalObjects: {}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n', encoding='utf-8')
        particles.append(dict(path=relative, material=guids[matched[0]['guid']], source=source.relative_to(ROOT).as_posix(),
            source_game_object=go_id, source_component_ids=component_ids, sha256=sha(payload),
            adaptation='Exact original native GameObject/Transform/ParticleSystem/Renderer blocks; only parent PPtr cleared for isolated replay'))
    assert len(particles) == 5 and len({r['material'] for r in particles}) == 4
    copy(ROOT / 'scripts/fixtures/current_material_mip_validation.cs', editor / 'CurrentMaterialMipValidation.cs')
    fixture = dict(textures=textures, materials=materials, particles=particles)
    (work / 'material-mip-fixture.json').write_text(json.dumps(fixture, ensure_ascii=False, indent=2), encoding='utf-8')
    (work / 'material-mip-validation-inputs.json').write_text(json.dumps(dict(inputs=inputs, particles=particles,
        texture_receipt_sha256=sha((ROOT / 'assets/reference/current-multi-mip-material-textures-source-manifest.json').read_bytes()),
        material_receipt_sha256=sha((ROOT / 'assets/reference/current-multi-mip-materials-source-manifest.json').read_bytes())), ensure_ascii=False, indent=2), encoding='utf-8')
    print('Prepared isolated GPU validation:', len(textures), 'textures,', len(materials), 'materials,', len(particles), 'original native particle systems;', project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work)
