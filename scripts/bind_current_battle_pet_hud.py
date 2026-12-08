"""Bind the installed pet HUD projection to its matching current native sources."""
import hashlib
import json
from pathlib import Path
import re

from current_component_schemas import CurrentSchemas
from official_apk import Apk, ROOT
from official_tables import Constructors
from prepare_battle_pet_hud import FIELDS
from refresh_current_ui_graphics import object_path


DATA = 'unity/Assets/Game/Resources/Combat/battle-pet-hud.json'
SIDECAR = 'unity/Assets/Game/Resources/Combat/battle-pet-hud-source-manifest.json'
LOADER = 'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattlePetHudView.cs'
PANELS = 'unity/Assets/Official/Combat/HUD/panels-runtime.json'
HISTORY = 'assets/reference/battle-hud/pet-widget-source-manifest.json'
PORTRAITS = 'assets/reference/battle-hud/current-pet-hud-portraits-source-manifest.json'
RECEIPT = 'assets/reference/battle-hud/current-pet-widget-source-manifest.json'
BUNDLE = 'defaultpackage_assets_prefabs_ui_fight_fightmainpanel_module_skilllistcontent.bundle'
ROOT_ID = '-7646836086202966463'
OLD_ROOT = '/FightMainPanel/Content/Bottom/Anim'
PET_ROOT = '/SkillListContent/BgSlot/GamePetSkillIconItem'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    assert not (ROOT / RECEIPT).exists()
    inputs = {p: (ROOT / p).read_bytes() for p in (DATA, SIDECAR, LOADER, PANELS, HISTORY, PORTRAITS)}
    data, sidecar, history, portraits = (json.loads(inputs[p]) for p in (DATA, SIDECAR, HISTORY, PORTRAITS))
    assert data['manifest'] == sidecar['manifest'] == '854_156383'
    assert sidecar['output_sha256'] == sha(inputs[DATA]) and portraits['manifest'] == '911_156995'
    existing = next(row for row in portraits['outputs'] if row['path'] == DATA)
    assert existing['sha256'] == sha(inputs[DATA]) and data['portraitManifest'] == '911_156995'
    for row in portraits['outputs']:
        if row['path'] == DATA:
            continue
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256'], row['path']
    panels = json.loads(inputs[PANELS])
    old_nodes = {row['path']: row for row in next(p['nodes'] for p in panels['prefabs'] if p['key'] == 'main')
                 if row['path'].startswith(OLD_ROOT + PET_ROOT)}
    nodes, references, table_inputs = {}, {}, {}
    with Apk.current() as apk:
        assert apk.version == '911_156995'
        objects = apk.objects(BUNDLE)
        schemas = CurrentSchemas()
        selected = []
        for obj in objects:
            if obj.type.name == 'GameObject':
                go = obj.read()
                path, root = object_path(obj)
                if root != ROOT_ID or not path.startswith(PET_ROOT):
                    continue
                rect = next(ref.component.deref() for ref in go.m_Component if ref.component.deref().type.name == 'RectTransform')
                raw = rect.read_typetree()
                vec = lambda key: [raw[key]['x'], raw[key]['y']]
                current = dict(name=go.m_Name, active=bool(go.m_IsActive), anchor_min=vec('m_AnchorMin'),
                               anchor_max=vec('m_AnchorMax'), anchored_position=vec('m_AnchoredPosition'),
                               size_delta=vec('m_SizeDelta'), pivot=vec('m_Pivot'),
                               scale=[raw['m_LocalScale']['x'], raw['m_LocalScale']['y']])
                names = []
                for ref in go.m_Component:
                    component = ref.component.deref()
                    if component.type.name == 'MonoBehaviour':
                        names.append(component.read(check_read=False).m_Script.read().m_ClassName)
                current['scripts'] = names
                installed = old_nodes[OLD_ROOT + path]
                assert all(installed.get(key) == value for key, value in current.items()), path
                nodes[path] = dict(object=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                                   rect_sha256=sha(rect.get_raw_data()))
            elif obj.type.name == 'MonoBehaviour':
                basic = obj.read(check_read=False)
                if basic.m_Script.path_id and basic.m_Script.read().m_ClassName == 'GamePetSkillIcon':
                    selected.append(obj)
        assert set(old_nodes) == {OLD_ROOT + path for path in nodes} and len(selected) == 1
        obj = selected[0]
        fields = schemas.read(obj)
        assert set(fields) == set(FIELDS) | {'m_GameObject', 'm_Enabled', 'm_Script', 'm_Name'}
        assert fields['m_Enabled'] == 1 and fields['m_Name'] == ''
        for name in FIELDS:
            ref = fields[name]
            assert ref['m_FileID'] == 0 and ref['m_PathID']
            target = obj.assets_file.objects[ref['m_PathID']]
            go = target if target.type.name == 'GameObject' else target.read(check_read=False).m_GameObject.deref()
            path, root = object_path(go)
            assert root == ROOT_ID and OLD_ROOT + path == data['references'][name]
            references[name] = dict(source=apk.provenance(target), object_sha256=sha(target.get_raw_data()))
        animation = obj.assets_file.objects[fields['mTriggerSupportSkillAnim']['m_PathID']].read()
        clip = animation.m_Animations[0].deref()
        assert clip.read().m_Name == 'FightMainPanel_GamePetSkillIconItem_Discharge'
        assert sha(clip.get_raw_data()) == history['discharge_clip']['object_sha256']
        constructors = Constructors(apk.source.prepared_path / 'official-code')
        mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
                   re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
        tables = {}
        for name in ('pet_evolution', 'item', 'skill_rank'):
            source = apk.asset('config_luban', '/' + name + '.g.bytes')
            raw = source.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, mapping[name])
            table_inputs[name] = dict(source=apk.provenance(source), object_sha256=sha(source.get_raw_data()),
                                      payload_sha256=sha(raw), constructor=mapping[name])
        evolutions = {(row['ClassId'], row['EvolutionPhase']): row for row in tables['pet_evolution']}
        items = {row['ClassId']: row for row in tables['item']}
        ranks = {row['Rank']: row['Quality'] for row in tables['skill_rank']}
        for row in data['evolutions']:
            native = evolutions[(row['classId'], row['phase'])]
            assert row['supportSkillId'] == native['SupportSkills'][0]
            assert not row['resource'] or row['resource'].rsplit('/', 1)[-1] == native['PetIcon'].rsplit('/', 1)[-1]
        for row in data['supportIcons']:
            assert row['resource'].rsplit('/', 1)[-1] == items[row['itemId']]['RawIcon'].rsplit('/', 1)[-1]
        for row in data['ranks']:
            assert ranks[row['rank']] == row['quality']
        for row in data['defaultRanks']:
            assert row['rank'] == min(rank for rank, quality in ranks.items() if quality == items[row['itemId']]['Quality'])
        component = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), fields=fields)
        clip_proof = dict(source=apk.provenance(clip), object_sha256=sha(clip.get_raw_data()))
        apk_sha256 = apk.source.apk_sha256
    assert inputs[DATA].count(b'854_156383') == inputs[LOADER].count(b'854_156383') == 1
    updated = inputs[DATA].replace(b'854_156383', b'911_156995')
    loader = inputs[LOADER].replace(b'854_156383', b'911_156995')
    new_sidecar = (json.dumps(dict(manifest='911_156995', output_sha256=sha(updated)), indent=2) + '\n').encode()
    for path, raw in inputs.items():
        assert (ROOT / path).read_bytes() == raw, ('Concurrent change', path)
    proof = dict(format=1, manifest='911_156995', apk_sha256=apk_sha256, format_changed=False,
                 previous={path: sha(raw) for path, raw in inputs.items()}, component=component,
                 nodes=nodes, references=references, clip=clip_proof, tables=table_inputs,
                 meta_sha256=sha((ROOT / (DATA + '.meta')).read_bytes()),
                 outputs={DATA: sha(updated), SIDECAR: sha(new_sidecar), LOADER: sha(loader)},
                 tool_sha256=sha(Path(__file__).read_bytes()),
                 operation='Compare existing pet widget node paths, rectangle transforms, script identities, reference targets, native animation and display tables against the current module; preserve the installed resource paths and portrait assets.')
    (ROOT / DATA).write_bytes(updated)
    (ROOT / SIDECAR).write_bytes(new_sidecar)
    (ROOT / LOADER).write_bytes(loader)
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode())
    print('Bound the existing battle pet HUD to the matching current native sources.')


if __name__ == '__main__':
    main()
