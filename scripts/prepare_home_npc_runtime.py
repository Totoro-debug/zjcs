"""Bind the verified original Home NPC model, actor parent and portal lookups."""
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from prepare_unity_profession_character_resources import asset, meta

RESOURCE = ROOT / 'unity/Assets/Game/Resources/Home/NativeNpc'
RECEIPT = ROOT / 'assets/reference/home-npc-runtime-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    inputs = {}
    def checked(relative):
        path = ROOT / relative
        inputs[relative] = sha(path)
        return json.loads(path.read_bytes())
    models = checked('assets/reference/home-npc-models-source-manifest.json')
    portals = checked('assets/reference/home-npc-story-playables-source-manifest.json')
    if models['manifest'] != OfficialSource().version or portals['manifest'] != models['manifest']:
        raise ValueError('Home NPC sources differ from the selected official source')
    for proof in (models, portals):
        for relative, expected in proof['outputs'].items():
            if sha(ROOT / relative) != expected:
                raise ValueError('Original NPC binding changed: ' + relative)
    ancestors = portals['environment']['ancestors']
    for ancestor in ancestors[1:]:
        fields = ancestor['fields']
        if (list(fields['m_LocalPosition'].values()) != [0, 0, 0]
            or list(fields['m_LocalScale'].values()) != [1, 1, 1]
            or list(fields['m_LocalRotation'].values()) != [0, 0, 0, 1]):
            raise ValueError('Project the changed original Home actor parent matrix explicitly')
    selected, = models['selections']
    if selected['asset']['path'] != 'Assets/Prefabs/Appearance/Npc/8402/HomeNpcModel_8402.prefab':
        raise ValueError('Bind the selected original Home NPC identity explicitly')
    script = ROOT / 'unity/Assets/Game/Runtime/Offline/NativeSpine/NativeSpinePrefabAssets.cs'
    for path in (Path(__file__), script, Path(str(script) + '.meta')):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    RESOURCE.mkdir(parents=True, exist_ok=True)
    prefab = RESOURCE / '8402.asset'
    asset(prefab, 'Original Home NPC 8402', script,
        dict(Prefab=selected['pointer'], Appearance=models['catalog']))
    root = ancestors[0]['fields']
    data = dict(NpcScale=portals['environment']['npc']['NpcScale'],
        ParentPosition=root['m_LocalPosition'], ParentRotation=root['m_LocalRotation'], ParentScale=root['m_LocalScale'],
        Playables=[dict(Name=Path(row['asset']['path']).stem, Resource=row['resource']) for row in portals['selections']])
    runtime = RESOURCE / 'actor-runtime.json'
    runtime.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    if not Path(str(runtime) + '.meta').exists(): meta(runtime)
    outputs = [prefab, Path(str(prefab) + '.meta'), runtime, Path(str(runtime) + '.meta')]
    for folder in (RESOURCE,):
        if not Path(str(folder) + '.meta').exists(): meta(folder, folder=True)
        outputs.append(Path(str(folder) + '.meta'))
    RECEIPT.write_text(json.dumps(dict(manifest=models['manifest'], inputs=inputs,
        outputs={path.relative_to(ROOT).as_posix(): sha(path) for path in outputs},
        scope='Local resource lookup over verified original NPC prefab/appearance assets, source actor parent transforms and source portal sequence addresses.'),
        ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Bound original Home NPC runtime lookups', flush=True)


if __name__ == '__main__': prepare()
