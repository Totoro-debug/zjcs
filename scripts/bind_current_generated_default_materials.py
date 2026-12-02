"""Bind existing empty generated Material instances to their installed current Shaders."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_material_property_maps import original_material
from refresh_current_existing_sprites import pointer


COVERAGE = 'assets/reference/current-existing-shaders-coverage-source-manifest.json'
RECEIPT = 'assets/reference/current-generated-default-materials-source-manifest.json'
BINDINGS = {
    'unity/Assets/Game/Resources/World/Mainline/RegionLight2D.mat': 'unity/Assets/Game/Runtime/Presentation/World/Shaders/RegionLight2D.shader',
    'unity/Assets/Game/Resources/World/Mainline/RegionSpriteLit.mat': 'unity/Assets/Game/Runtime/Presentation/World/Shaders/RegionSpriteLit.shader',
    'unity/Assets/Game/Resources/World/Mainline/ScreenBlur.mat': 'unity/Assets/Game/Runtime/Presentation/World/Shaders/ScreenBlur.shader',
    'unity/Assets/Official/Partners/UI/FriendshipWindow/PartnerScreenBlur.mat': 'unity/Assets/Official/Partners/UI/FriendshipWindow/PartnerScreenBlur.shader',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(work):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, documents = {}, {}

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def document(path):
        if path not in documents:
            documents[path] = json.loads(read(path))
        return documents[path]

    history = {r['path']: r for r in json.loads((work / 'existing-material-history-selection.json').read_bytes())['selected']}
    coverage = document(COVERAGE)
    assert coverage['manifest'] == source.version
    outputs = []
    for path, shader_path in BINDINGS.items():
        raw, meta = read(path), read(path + '.meta')
        previous = history[path]
        assert sha(raw) == previous['previous_sha256'] and sha(meta) == previous['meta_sha256']
        for old in previous['historical']:
            digest = pointer(document(old['receipt']), old['pointer'])
            assert digest == old['sha256'] and digest in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
        shader, = [r for r in coverage['outputs'] if r['path'] == shader_path]
        shader_raw, shader_meta = read(shader_path), read(shader_path + '.meta')
        assert sha(shader_raw) == shader['sha256'] and sha(shader_meta) == shader['meta_sha256']
        proof = document(shader['source_receipt'])
        assert proof['manifest'] == source.version
        if 'apk_sha256' in proof:
            assert proof['apk_sha256'] == source.apk_sha256
        evidence, = [r for r in proof['outputs'] if r['path'] == shader_path]
        assert evidence['sha256'] == shader['sha256'] and evidence['source'] == shader['source']
        value = original_material(raw)
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', shader_meta)[1].decode()
        assert value == dict(serializedVersion=8, m_Name=Path(path).stem.replace('PartnerScreenBlur', 'ScreenBlur'),
            m_Shader=dict(fileID=4800000, guid=guid, type=3), m_ValidKeywords=[], m_InvalidKeywords=[],
            m_LightmapFlags=4, m_EnableInstancingVariants=0, m_DoubleSidedGI=0, m_CustomRenderQueue=-1,
            stringTagMap={}, disabledShaderPasses=[], m_SavedProperties=dict(serializedVersion=3,
                m_TexEnvs=[], m_Ints=[], m_Floats=[], m_Colors=[]))
        outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), historical=previous['historical'],
            shader=shader, format='Existing generated Material v8 with no property or keyword overrides; inherits current Shader defaults'))
    read('scripts/bind_current_generated_default_materials.py')
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        operation='Bind only the four existing generated default Materials to their already installed current official Shaders. Complete Material payloads contain no saved property, keyword, render-queue, tag or pass overrides. They inherit current Shader defaults and retain original bytes, GUIDs and formats. No fictitious native Material identity, new resources, regeneration or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound current generated default Materials:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work)
