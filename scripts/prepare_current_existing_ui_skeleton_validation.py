"""Prepare an owned cached Unity project for changed installed UI skeletons."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import subprocess

from refresh_current_existing_ui_skeleton_packets import ROOT, PLAN, owned, documents, encode, sha
from prepare_activity_monster_native import yaml_bytes

FIXTURE = 'scripts/fixtures/current_existing_ui_skeleton_validation.cs'


def prepare(work, project):
    owned(work)
    assert project.parent.parent == ROOT / 'output/validation'
    owned(project.parent)
    assert not (project / 'Temp/UnityLockfile').exists()
    plan_raw = (work / PLAN).read_bytes()
    plan = json.loads(plan_raw)
    inputs, installed, cases = {}, {}, []
    index_path = work / 'existing-guid-index.json'
    if index_path.exists():
        guids = json.loads(index_path.read_bytes())
    else:
        paths = subprocess.check_output(['rg', '--files', 'unity/Assets', '-g', '*.meta'], cwd=ROOT).decode().splitlines()
        guids = {}
        for index, path in enumerate(paths):
            path = path.replace('\\', '/')
            raw = (ROOT / path).read_bytes()
            match = re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)
            if match:
                guid = match[1].decode()
                assert guid not in guids, ('Duplicate existing GUID', guid)
                guids[guid] = path[:-5]
            if index % 20000 == 0:
                print('Indexed existing GUIDs:', index, flush=True)
        index_path.write_bytes(encode(guids))
    package_guids = {}
    for path in (project / 'Library/PackageCache').rglob('*.meta'):
        match = re.search(rb'(?m)^guid: ([a-f0-9]{32})', path.read_bytes())
        if match:
            package_guids[match[1].decode()] = path
    resource_paths = {}
    for path in guids.values():
        if '/Resources/' in path:
            key = path.split('/Resources/', 1)[1].rsplit('.', 1)[0]
            resource_paths.setdefault(key, []).append(path)
    pending = []
    partner_catalog_path = 'unity/Assets/Game/Resources/Partners/PartnerNativeDetailActorAssets.asset'
    catalog_raw = (ROOT / partner_catalog_path).read_bytes()
    inputs[partner_catalog_path] = sha(catalog_raw)
    partner_catalog = documents(catalog_raw.decode('utf-8-sig').replace('\r\n', '\n'))[11400000]['MonoBehaviour']
    npc_loader, = [row for row in partner_catalog['assets'] if row['Path'] ==
        'Assets/AppearanceAssets/Npc/npc_middle_model/npc_middle_model_TextureLoader_High.asset']
    npc_loader_path, = resource_paths[npc_loader['Resource']]
    npc_loader_raw = (ROOT / npc_loader_path).read_bytes()
    npc_loader_fields = documents(npc_loader_raw.decode('utf-8-sig').replace('\r\n', '\n'))[11400000]['MonoBehaviour']
    pending.extend([npc_loader_path, guids[partner_catalog['config']['guid']]])
    selected_texture_guids = set()
    for row in npc_loader_fields['placeholderMap']:
        placeholder = guids[row['placeholderTexture']['guid']]
        raw = (ROOT / placeholder).read_bytes()
        if re.search(rb'(?m)^  m_Name: (npc_8402|pWeapon_100_8402|pWeapon_200_8402)_placeholder\r?$', raw):
            selected_texture_guids.add(row['targetTextureReference']['AssetReference']['mAssetGuid'])
    assert len(selected_texture_guids) == 3
    for row in partner_catalog['textures']:
        if row['Guid'] in selected_texture_guids:
            path, = resource_paths[row['Resource']]
            pending.append(path)
    # A validation-only projection of the installed shared catalog. Keep all
    # original texture addresses; copy only the three requested existing images.
    npc_catalog = deepcopy(partner_catalog)
    npc_catalog.update(assets=[npc_loader], prefabs=[], atlases=[npc_loader_fields['atlasAsset']])
    projected_catalog = yaml_bytes({11400000: dict(MonoBehaviour=npc_catalog)})
    for kind in ('Activity', 'Rank'):
        base = 'unity/Assets/Official/DailyChallenges/UI/' + kind + '/'
        catalog = base + 'Resources/DailyChallenges/' + kind + '/PartAssets.asset'
        fields = documents((ROOT / catalog).read_text(encoding='utf-8-sig').replace('\r\n', '\n'))[11400000]['MonoBehaviour']
        pending.append(catalog)
        for row in fields['textures']:
            candidates = resource_paths[row['Resource']]
            assert len(candidates) == 1
            pending.append(candidates[0])
        native = base + 'NativePrefabs/74226f9ab68c9e9c.prefab'
        parts = base + 'Resources/DailyChallenges/' + kind + '/Parts/'
        pending.append(native)
        for model in ('pWeapon_100_G_007_UI_Integrated', 'pWeapon_200_G_007_UI_Integrated'):
            pending.append(parts + model + '.prefab')
        for row in plan['outputs']:
            if row['path'].startswith(base) and row['format_change']:
                wrapper = row['source_proofs']['wrapper']['path']
                cases.append(dict(wrapper=wrapper.removeprefix('unity/'), sha256=row['sha256'], npc_id=row['npc_id'],
                    npc_loader=npc_loader_path.removeprefix('unity/'),
                    catalog='DailyChallenges/' + kind + '/PartAssets',
                    prefabs=[native.removeprefix('unity/')] if row['npc_id'] else
                        [(parts + model + '.prefab').removeprefix('unity/') for model in ('pWeapon_100_G_007_UI_Integrated', 'pWeapon_200_G_007_UI_Integrated')]))
    seen = set()

    def copy(path, raw=None):
        if raw is None:
            raw = (ROOT / path).read_bytes()
            inputs[path] = sha(raw)
        relative = path.removeprefix('unity/')
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.read_bytes() != raw:
            target.write_bytes(raw)
        installed[relative] = sha(raw)

    while pending:
        path = pending.pop()
        if path in seen:
            continue
        seen.add(path)
        raw = (ROOT / path).read_bytes()
        if raw.startswith(b'%YAML'):
            for guid in set(re.findall(rb'guid: ([a-f0-9]{32})', raw)):
                guid = guid.decode()
                if guid.startswith('0000000000000000'):
                    continue
                if guid in package_guids:
                    package_path = package_guids[guid]
                    inputs[package_path.relative_to(ROOT).as_posix()] = sha(package_path.read_bytes())
                    continue
                assert guid in guids, ('Missing existing dependency', path, guid)
                assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / (guids[guid] + '.meta')).read_bytes())[1].decode() == guid
                pending.append(guids[guid])
        copy(path, raw)
        inputs[path] = sha(raw)
        copy(path + '.meta')
    for row in plan['outputs']:
        if row['format_change']:
            payload = (ROOT / row['staged']).read_bytes()
            assert sha(payload) == row['sha256']
            copy(row['path'], payload)
            inputs.pop(row['path'], None)
    catalog_relative = 'Assets/CurrentExistingUiSkeletonValidation/Resources/CurrentExistingUiSkeletonValidation/NpcAssets.asset'
    for relative, raw in [(catalog_relative, projected_catalog), (catalog_relative + '.meta',
            ('fileFormatVersion: 2\nguid: ' + sha(b'current-existing-ui-skeleton-npc-catalog')[:32] +
             '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode())]:
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        installed[relative] = sha(raw)
    # These shared production implementations define packet parsing and animation.
    for folder in ('PartnersUI', 'ProfessionUI'):
        for path in (ROOT / 'unity/Assets/Game/Runtime/Offline' / folder).glob('*'):
            if path.is_file() and path.suffix in ('.cs', '.meta', '.asmdef'):
                copy(path.relative_to(ROOT).as_posix())
    folder = 'Assets/CurrentExistingUiSkeletonValidation/Editor/'
    fixture = (ROOT / FIXTURE).read_bytes()
    assembly = encode(dict(name='Zjcs.CurrentExistingUiSkeletonValidation', includePlatforms=['Editor'], references=[
        'Zjcs.Offline.PartnersUI', 'Zjcs.Offline.ProfessionUI', 'Zjcs.Official.PartnersUI', 'Zjcs.Official.PartnerDetailUI',
        'Zjcs.Official.ProfessionUI', 'Unity.Newtonsoft.Json', 'Unity.ugui',
        'Unity.RenderPipelines.Core.Runtime', 'Unity.RenderPipelines.Universal.Runtime']))
    for name, raw in [('CurrentExistingUiSkeletonValidation.cs', fixture), ('Zjcs.CurrentExistingUiSkeletonValidation.asmdef', assembly)]:
        target = project / folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        installed[folder + name] = sha(raw)
    inputs[FIXTURE] = sha(fixture)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    cases_raw = encode(dict(plan_sha256=sha(plan_raw), rows=cases))
    (work / 'ui-skeleton-validation-cases.json').write_bytes(cases_raw)
    (work / 'ui-skeleton-validation-preparation.json').write_bytes(encode(dict(
        project=project.relative_to(ROOT).as_posix(), inputs=inputs, installed=installed,
        cases_sha256=sha(cases_raw), plan_sha256=sha(plan_raw))))
    print('Prepared original prefab closure:', len(seen), 'assets;', len(cases), 'changed packets', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--project', required=True, type=Path)
    args = parser.parse_args()
    prepare(args.work.resolve(), args.project.resolve())
