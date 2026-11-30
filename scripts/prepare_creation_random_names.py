"""Recover the selected random-name table, Chinese fragments and shared rule inputs."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_tables import Constructors
from prepare_map16_story_source import decode_localization
from prepare_unity_map13_sources import encode, meta


def prepare(work):
    if work.resolve().parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    apk = Apk.current()
    code = apk.source.prepared_path / 'official-code'
    constructors = Constructors(code)
    obj = apk.asset('config_luban', '/random_name.g.bytes')
    raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
    rows = constructors.table(raw, 'TbRandomNameInfo')
    keys = {'random_name_' + str(row['Id']) for row in rows}
    texts, language = decode_localization(apk, keys, keys)
    for row in rows:
        row['Text'] = texts['random_name_' + str(row['Id'])]
    output = ROOT / 'unity/Assets/Game/Resources/CharacterCreation/random-names.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = encode(dict(Manifest=apk.version, Rows=rows))
    source_files = [code / 'common-source/Common' / (name + '.cs') for name in (
        'RandomNameInfo', 'TbRandomNameInfo', 'RandomNameInfoParser', 'RandomNameDataOfUseType',
        'RandomNameInfoResult', 'RandomNameGroupAndWeight', 'RandomNameUseType', 'RandomNamePosType',
        'WeightRandomSelector', 'RandomUtils')]
    source_files.append(code / 'client-source/CreatePlayerSetNameSubPanel.cs')
    proof = dict(manifest=apk.version, table=dict(source=apk.provenance(obj),
        sha256=hashlib.sha256(raw).hexdigest()), language=language,
        sources=apk.source.verify_code_files(source_files), outputs={
            output.relative_to(ROOT).as_posix(): hashlib.sha256(payload).hexdigest()})
    ui = []
    def visit(go):
        fields = go.read()
        if fields.m_Name in ('RandomNameBtn', 'RandomNameInput'):
            ui.append(dict(name=fields.m_Name, active=fields.m_IsActive, source=apk.provenance(go)))
        for pointer in fields.m_Component:
            component = pointer.component.deref()
            if component.type.name in ('Transform', 'RectTransform'):
                for child in component.read().m_Children:
                    visit(child.deref().read().m_GameObject.deref())
    visit(apk.asset('defaultpackage_assets_prefabs_ui_createplayer.bundle', '/CreatePlayerPanel.prefab'))
    if {row['name'] for row in ui} != {'RandomNameBtn', 'RandomNameInput'}:
        raise ValueError('Original naming hierarchy is incomplete')
    proof['namingUi'] = ui
    runtime = ROOT / 'unity/Assets/Game/Runtime/Official/CreationNames/RandomNameRules.cs'
    proof['outputs'][runtime.relative_to(ROOT).as_posix()] = hashlib.sha256(runtime.read_bytes()).hexdigest()
    proof['sources'][Path(__file__).relative_to(ROOT).as_posix()] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    (work / output.name).write_bytes(payload)
    (work / 'random-name-source-manifest.json').write_bytes(encode(proof))
    print('Recovered original random-name rows:', len(rows), flush=True)


def install(work):
    if work.resolve().parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    proof = json.loads((work / 'random-name-source-manifest.json').read_bytes())
    from official_source import OfficialSource
    if proof['manifest'] != OfficialSource().version:
        raise ValueError('Staged random names no longer match the selected official source')
    for relative, digest in proof['sources'].items():
        if hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() != digest:
            raise ValueError('Random-name input changed: ' + relative)
    output = ROOT / 'unity/Assets/Game/Resources/CharacterCreation/random-names.json'
    payload = (work / output.name).read_bytes()
    if hashlib.sha256(payload).hexdigest() != proof['outputs'][output.relative_to(ROOT).as_posix()]:
        raise ValueError('Staged random-name data changed')
    for relative, digest in proof['outputs'].items():
        if relative == output.relative_to(ROOT).as_posix():
            continue
        if hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() != digest:
            raise ValueError('Random-name runtime changed: ' + relative)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(payload)
    meta(output)
    reference = ROOT / 'assets/reference/character-creation/random-name-source-manifest.json'
    reference.write_bytes(encode(proof))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.workspace.resolve()) if args.install else prepare(args.workspace.resolve())
