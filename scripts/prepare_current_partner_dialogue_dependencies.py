"""Stage only current dialogue nodes referenced by existing partner features."""
import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path
import yaml

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--work', required=True, type=Path)
work = parser.parse_args().work.resolve()
assert work.parent == (root / 'output/validation').resolve()
marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
assert marker['format'] == 1 and Path(marker['repository']).resolve() == root
sys.path.insert(0, str(root / 'scripts'))
from official_apk import Apk
from official_map_codec import unpack
from official_source import OfficialSource
from official_tables import Constructors
from npc_travel_language import language

sha = lambda raw: hashlib.sha256(raw).hexdigest()
baseline_paths = [
    'unity/Assets/Official/Partners/partner-dialogue-rules.json',
    'unity/Assets/Official/Partners/partner-rules.json',
    'unity/Assets/Official/Partners/partner-conversation-world.json',
    'unity/Assets/Game/Resources/Partners/OfficialPartnerDialoguePlaybackAssetCatalog.asset',
    'unity/Assets/Game/Runtime/Offline/Progression/OfficialPartnerConversationCatalog.cs',
    'unity/Assets/Game/Runtime/Presentation/Home/HomeHudView.Partners.cs',
]
baselines = {path: sha((root / path).read_bytes()) for path in baseline_paths}
previous = json.loads((root / 'unity/Assets/Official/Partners/partner-dialogue-rules.json').read_bytes())
partners = json.loads((root / 'unity/Assets/Official/Partners/partner-rules.json').read_bytes())
world = json.loads((root / 'unity/Assets/Official/Partners/partner-conversation-world.json').read_bytes())
assert previous['manifest'] in ('884_156692', '911_156995') and partners['manifest'] == world['manifest'] == '911_156995'
with Apk.current() as apk:
    constructors = Constructors(apk.source.prepared_path / 'official-code')
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
        r'new (Tb\w+)\(loader\("([^"]+)"\)', constructors.source('Tables'))}
    source = apk.asset('config_luban', '/npc_dialogue.g.bytes')
    payload = source.read().m_Script.encode('utf8', 'surrogateescape')
    rows = json.loads(json.dumps(constructors.table(payload, mapping['npc_dialogue']), ensure_ascii=False))
    map_obj = apk.asset('config_mapinfowrap', '/mapinfowrap_25.g.bytes')
    map_raw = map_obj.read().m_Script.encode('utf8', 'surrogateescape')
    map_data = unpack(map_raw)
    assert len(map_data) == 5 and map_data[0] == 25
    code_paths = []
    for name, text in constructors.sources.items():
        if not text: continue
        choices = [apk.source.prepared_path / 'official-code/common-source/Common' / (name + '.cs'),
                   apk.source.prepared_path / 'official-code/common-source/Common.LubanGen' / (name + '.cs')]
        if name in ('Pos2d', 'Vector2', 'Vector3'): choices = choices[1:]
        code_paths.append(next(path for path in choices if path.is_file()))
    for rel in ('common-source/Common/MapInfoWrap.cs',
                'common-source/MessagePack.Formatters.Common/MapInfoWrapFormatter.cs'):
        code_paths.append(apk.source.prepared_path / 'official-code' / rel)
    code_proof = apk.source.verify_code_files(sorted(set(code_paths)))
    source_proof = {'table': {'source': apk.provenance(source), 'sha256': sha(payload)},
                    'map25': {'source': apk.provenance(map_obj), 'sha256': sha(map_raw)},
                    'apk_sha256': apk.source.apk_sha256, 'official_code': code_proof}
old = previous['nodes']
old_keys = {(row['ClassId'], row['Node']) for row in old}
old_classes = {row['ClassId'] for row in old}
current = {(row['ClassId'], row['Node']): row for row in rows}
assert len(old_keys) == len(old) and len(current) == len(rows)
assert all(current[(row['ClassId'], row['Node'])] == row for row in old)
assert not [row for row in rows if row['ClassId'] in old_classes and (row['ClassId'], row['Node']) not in old_keys]
referenced = {value for npc in partners['tables']['npc'] if not 11015 <= npc['Id'] <= 11022
              for value in (npc['Dialogues'] or [])}
new_classes = referenced - old_classes
selected = [row for row in rows if row['ClassId'] in old_classes or row['ClassId'] in new_classes]
keys = {(row['ClassId'], row['Node']) for row in selected}
for row in selected:
    assert all((row['ClassId'], value) in keys for value in (row['NextNodes'] or []))
    assert all((value, 1) in keys for value in (row['NextIds'] or []))
conditions = {row['ClassId']: row['Condition'] for row in partners['tables']['conditions']}
pending = [row[field] for row in selected if row['ClassId'] in new_classes
           for field in ('UnlockCondition', 'ChainSequenceCondition') if row[field]]
visited, map_regions, types = set(), set(), collections.Counter()
while pending:
    value = pending.pop()
    kind = value['_type']
    types[kind] += 1
    if kind == 'WorldMapProgressCondition': map_regions.add((value['MapClassId'], value['Region']))
    for identity in ([value['Id']] if kind == 'LogicalNotCondition' else value.get('Ids') or []):
        if identity not in visited:
            visited.add(identity)
            assert identity in conditions
            pending.append(conditions[identity])
assert set(types) <= {'NoneCondition', 'NpcFriendshipLevelCondition', 'NpcDialogueEndCondition',
                      'CompositeAndCondition', 'WorldMapProgressCondition'}
assert all(map_id == 25 and region in map_data[4] for map_id, region in map_regions)
map25 = next((entry for entry in world['maps'] if entry['id'] == 25), None)
if map_regions:
    if map25 is None:
        map25 = {'id': 25, 'regions': [], 'goddesses': []}
        world['maps'].append(map25)
    by_region = {row['region']: row for row in map25['regions']}
    for _, region in sorted(map_regions):
        if region in by_region:
            assert by_region[region]['maximum'] == map_data[4][region]
        else:
            map25['regions'].append({'region': region, 'maximum': map_data[4][region]})
    map25['regions'].sort(key=lambda row: row['region'])
needed = [row for row in selected if row['ClassId'] in new_classes]
text_keys = {f"npc_dialogue_{row['ClassId']}_{row['Node']}_text" for row in selected}
text_keys.update(f"npc_dialogue_{row['ClassId']}_{node}_option_text" for row in selected
                 if len(row['NextNodes'] or []) > 1 for node in row['NextNodes'])
asset_path = root / 'unity/Assets/Game/Resources/Partners/OfficialPartnerDialoguePlaybackAssetCatalog.asset'
asset_raw = asset_path.read_bytes()
asset_text = asset_raw.decode('utf8')
line = '\r\n' if '\r\n' in asset_text else '\n'
existing = yaml.safe_load(asset_text.split('  texts:' + line, 1)[1].split('  sounds:', 1)[0])
assert len({row['key'] for row in existing}) == len(existing)
text_keys.update(row['key'] for row in existing)
texts, text_sources = language(text_keys, OfficialSource())
assert set(texts) == text_keys
assert all(texts[row['key']] == row['text'] for row in existing)
existing_keys = {row['key'] for row in existing}
new_texts = {key: value for key, value in texts.items() if key not in existing_keys}
addition = ''.join('  - {key: ' + key + ', text: ' + json.dumps(new_texts[key], ensure_ascii=False) + '}' + line
                   for key in sorted(new_texts))
assert asset_text.count('  sounds:') == 1
(work / 'dialogue-playback-catalog.asset').write_bytes(asset_text.replace('  sounds:', addition + '  sounds:', 1).encode('utf8'))
loader_path = root / 'unity/Assets/Game/Runtime/Offline/Progression/OfficialPartnerConversationCatalog.cs'
loader_raw = loader_path.read_bytes()
old_gate = b'payload["manifest"] != "884_156692"'
new_gate = old_gate.replace(b'884_156692', b'911_156995')
assert loader_raw.count(old_gate) + loader_raw.count(new_gate) == 1
(work / loader_path.name).write_bytes(loader_raw.replace(old_gate, new_gate))
home_path = root / 'unity/Assets/Game/Runtime/Presentation/Home/HomeHudView.Partners.cs'
home_raw = home_path.read_bytes()
home = home_raw.decode('utf8')
localizer = '                var dialogueLocalizer = OfficialPartnerDialoguePlaybackAssetCatalog.LoadDefault()'
if localizer not in home:
    anchor = '                Func<string, string> panelFallback = WorldMultiLanguageText.Localize;'
    old_fallback = '                        return panelFallback == null ? key : panelFallback(key);'
    assert home.count(anchor) == home.count(old_fallback) == 1
    home = home.replace(anchor, anchor + '\n' + localizer + '\n'
        '                    .CreateLocalizer(key => panelFallback == null ? key : panelFallback(key));')
    home = home.replace(old_fallback, '                        return dialogueLocalizer(key);')
(work / home_path.name).write_bytes(home.encode('utf8'))
old_rewards = {int(key) for row in old for key in (row['RewardItem'] or {})}
assert {int(key) for row in needed for key in (row['RewardItem'] or {})} <= old_rewards
files = {'partner-dialogue-rules.json': {'manifest': '911_156995', 'nodes': selected},
         'partner-conversation-world.json': world,
         'dialogue-language.json': {'texts': new_texts, 'sources': text_sources},
         'stage-proof.json': dict(source_proof, new_classes=sorted(new_classes), new_nodes=len(needed),
                                  region_ids=sorted(region for _, region in map_regions),
                                  condition_ids=sorted(visited), conditions=dict(types), text_count=len(new_texts),
                                  existing_text_catalog_sha256=sha(asset_raw),
                                  loader_baseline_sha256=sha(loader_raw), home_baseline_sha256=sha(home_raw),
                                  baselines=baselines, generator_sha256=sha(Path(__file__).read_bytes()))}
assert all(sha((root / path).read_bytes()) == digest for path, digest in baselines.items())
for name, value in files.items():
    (work / name).write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf8')
print('Staged', len(needed), 'referenced nodes,', len(new_texts), 'official text keys, and', len(map_regions), 'map regions.')
