"""Recover current island story tags, registrations and spatial settings from native inputs."""
from official_source import current_version
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_unity_schema import ScriptSchemas
from prepare_unity_map13_sources import encode, meta, sha, source_path, write


def build():
    with Apk.current() as apk:
        if apk.version != current_version():
            raise ValueError('Island story spatial bindings require the selected source')
        rules_path = ROOT / 'unity/Assets/Official/World/Map/10/Source/entity-rules.json'
        rules_receipt = ROOT / 'assets/reference/official-map/current-map10-entity-rules-source-manifest.json'
        story_path = ROOT / 'unity/Assets/Official/World/Map/10/Source/island-stories.json'
        story_receipt = ROOT / 'assets/reference/official-map/current-map10-story-source-manifest.json'
        rules_proof, story_proof = json.loads(rules_receipt.read_bytes()), json.loads(story_receipt.read_bytes())
        if rules_proof['manifest'] != apk.version or story_proof['manifest'] != apk.version:
            raise ValueError('Island spatial inputs belong to a different source')
        if not any(row['path'] == source_path(rules_path) and row['sha256'] == sha(rules_path.read_bytes()) for row in rules_proof['outputs']):
            raise ValueError('Island entity source differs from its receipt')
        if story_proof['output']['sha256'] != sha(story_path.read_bytes()):
            raise ValueError('Island NPC references differ from current story source')
        rules, stories = json.loads(rules_path.read_bytes()), json.loads(story_path.read_bytes())
        classes = {row['entity'] for row in rules['placement']['entities']}
        classes.update((3001, 3002))
        classes.update(node['EntityClassId'] for graph in stories['graphs'].values() for node in graph['nodes'].values()
                       if node['_type'] in ('AddMapExclusiveNpcAroundPlayerNode', 'AddMapExclusiveNpcNode') and node['EntityClassId'] > 0)
        code = apk.source.prepared_path / 'official-code'
        schemas = ScriptSchemas(code_root=code)
        index_object = next(pointer.deref() for path, pointer in apk.container('config_ec') if path.endswith('/index.g.txt'))
        index = json.loads(index_object.read().m_Script)
        records, prefabs = [], []
        for identity in sorted(classes):
            directory, = [key for key, values in index.items() if identity in values]
            path = ('assets/prefabs/ecentity/' + directory + '/' + str(identity) + '.prefab').lower()
            bundle_key = 'defaultpackage_' + path.replace('/', '_')
            bundles = sorted((key for key in apk.index if bundle_key.startswith(key.removesuffix('.bundle'))), key=len, reverse=True)
            root = next(pointer.deref() for bundle in bundles for name, pointer in apk.container(bundle)
                        if name.lower() == path and pointer.type.name == 'GameObject')
            record = dict(EntityClassId=identity, TagType=0, RegisterKeys=[])
            proof = dict(class_id=identity, root=apk.provenance(root), components=[])
            for reference in root.read().m_Component:
                component = reference.component.deref()
                if component.type.name != 'MonoBehaviour':
                    continue
                name = component.read(check_read=False).m_Script.read().m_ClassName
                if name not in ('MapEntityTag', 'StoryNodeRegister'):
                    continue
                fields = schemas.read(component)
                proof['components'].append(dict(type=name, source=apk.provenance(component),
                                                sha256=sha(component.get_raw_data()), fields=fields))
                if name == 'MapEntityTag':
                    record['TagType'] = fields['TagType']
                else:
                    if len(fields['StoryNodeKeys']) != len(fields['StoryNodes']):
                        raise ValueError('Original island story registration arrays differ')
                    for key, target in zip(fields['StoryNodeKeys'], fields['StoryNodes']):
                        if target != dict(m_FileID=0, m_PathID=root.path_id):
                            raise ValueError('Island story registration needs an explicit child binding: ' + str(identity))
                        record['RegisterKeys'].append(key)
            records.append(record)
            prefabs.append(proof)
        settings_object = apk.asset('scriptableconfig_modules_story', '/StorySettings.asset')
        settings = schemas.read(settings_object)
        payload = dict(manifest=apk.version, mapClassId=10, Entities=records,
                       **{key: settings[key] for key in ('GetEntityPosOffset', 'PlayerArroundRangeSize', 'PlayerTalkDistException')})
        output = ROOT / 'unity/Assets/Official/World/Map/10/Resources/Map10/story-spatial.json'
        write(output, encode(payload))
        meta(output)
        consumed = [code / 'client-source' / name for name in ('StoryUtils.cs', 'GetEntityBaseNode.cs',
                    'GetEntityPosNode.cs', 'GetPosAroundStoryObjectNode.cs', 'MapEntityTag.cs', 'StoryNodeRegister.cs')]
        consumed.append(code / 'common-source/StorySettings.cs')
        verified = apk.source.verify_code_files(consumed)
        receipt = ROOT / 'assets/reference/official-map/current-map10-story-spatial-source-manifest.json'
        write(receipt, encode(dict(manifest=apk.version, mapClassId=10, apk_sha256=apk.source.apk_sha256,
            inputs={source_path(path): sha(path.read_bytes()) for path in (rules_path, rules_receipt, story_path, story_receipt)},
            verified_code_inputs=verified, prefabs=prefabs, schemas=schemas.records,
            index=dict(source=apk.provenance(index_object), sha256=sha(index_object.get_raw_data())),
            settings=dict(source=apk.provenance(settings_object), sha256=sha(settings_object.get_raw_data())),
            outputs=[dict(path=source_path(output), sha256=sha(output.read_bytes()))],
            operation='Read current native island placement/player/story NPC root tags, root registration targets and StorySettings. Full story execution remains separate runtime verification.')))
        print('Map10 current story spatial:', len(records), 'native entity prefabs', flush=True)


if __name__ == '__main__':
    build()
