"""Verify installed current equipment-list sources and cross-prefab bindings."""
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity
from prepare_current_partner_native import documents
from prepare_current_equipment_list_native import NAMES, token


def verify():
    path = ROOT / 'assets/reference/character-ui/equipment-list-native-source-manifest.json'
    proof = json.loads(path.read_bytes())
    source = OfficialSource()
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('The equipment list must use the selected official source')
    for relative, expected in {**proof['original_sources'], **proof['inputs']}.items():
        if identity(ROOT / relative)['sha256'] != expected:
            raise ValueError('Changed equipment source input: ' + relative)
    for row in proof['installed_outputs']:
        if identity(ROOT / row['path']) != row:
            raise ValueError('Changed installed equipment dependency: ' + row['path'])
    roots = {row['name']: row for row in proof['prefabs']}
    if set(roots) != set(NAMES) or any(row['unresolved'] for row in roots.values()):
        raise ValueError('Recover both complete original equipment roots')
    prefabs = {}
    for name in NAMES:
        prefab = ROOT / 'unity/Assets/Game/Resources/Equipment/UI' / (name + '.prefab')
        prefabs[name] = documents(prefab.read_text('utf-8-sig'))
        if len(prefabs[name]) != roots[name]['mapped_objects']:
            raise ValueError('Native equipment hierarchy lost or added serialized objects')
    row_roots = [key for key, value in prefabs[NAMES[1]].items()
        if value.get('GameObject', {}).get('m_Name') == NAMES[1]]
    if len(row_roots) != 1:
        raise ValueError('The native loop row root is ambiguous')
    scroll, = [value['MonoBehaviour'] for value in prefabs[NAMES[0]].values()
        if 'DefaultPrefabSource' in value.get('MonoBehaviour', {})]
    expected = dict(fileID=row_roots[0], guid=token(NAMES[1]), type=3)
    if scroll['DefaultPrefabSource']['Prefab'] != expected:
        raise ValueError('The loop scroll must retain the actual original equipment row')
    print('Verified current native equipment-list closure and original scroll-row binding', flush=True)


if __name__ == '__main__':
    verify()
