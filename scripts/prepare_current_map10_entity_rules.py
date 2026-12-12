"""Recover island entity templates and placement components independently of stories."""
from official_source import current_version
import json
import re
from pathlib import Path

from official_apk import Apk, ROOT
from official_ec_codec import Formats
from official_map_codec import entities, ground, unpack
from official_tables import Constructors
from prepare_unity_map13_sources import encode, meta, sha, source_path, write


def references(value):
    if isinstance(value, list):
        for item in value:
            yield from references(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            if key.endswith(('ActionId', 'ActionIds')):
                for identity in item if isinstance(item, list) else [item]:
                    if isinstance(identity, int) and identity > 0:
                        yield identity
            yield from references(item)
    elif isinstance(value, str) and value.startswith('{'):
        try:
            yield from references(json.loads(re.sub(r'([A-Za-z_][A-Za-z_0-9]*):', r'"\1":', value)))
        except json.JSONDecodeError:
            pass


def build():
    with Apk.current() as apk:
        if apk.version != current_version():
            raise ValueError('Initial island entity rules require the selected official source')
        code = apk.source.prepared_path / 'official-code'
        formats, constructors = Formats(code), Constructors(code)
        inputs = []

        def payload(bundle, suffix):
            obj = apk.asset(bundle, suffix)
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            inputs.append(dict(source=apk.provenance(obj), payload_sha256=sha(raw)))
            return raw

        navigation = ground(payload('config_ec_maprootentitylite', '/10.g.bytes'))
        placement = entities(payload('config_mapinfowrap', '/mapinfowrap_10.g.bytes'))
        if navigation['id'] != 10 or placement['id'] != 10:
            raise ValueError('Original island map identity differs')
        local = {}
        for parent, identity, components in unpack(payload('config_ec', '/map_10.g.bytes'))[0]:
            if parent != 10 or identity in local:
                raise ValueError('Foreign or duplicate island placement')
            local[identity] = {kind.removeprefix('Common.'): formats.component(kind, raw)
                               for kind, raw in components}
        if set(local) != {row['id'] for row in placement['entities']}:
            raise ValueError('The island placement/component closure differs')
        candidates = {}
        for path, pointer in apk.container('config_ec'):
            name = path.rsplit('/', 1)[-1]
            if not name.startswith(('World', 'ActionWorld', 'ActionCommon')):
                continue
            obj = pointer.deref()
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            legacy = False
            try:
                rows = unpack(raw)[0]
            except (ValueError, TypeError):
                rows = unpack(raw[2:])[0]
                legacy = True
            for parent, identity, components in rows:
                if parent or identity in candidates and legacy and not candidates[identity][1]:
                    continue
                candidates[identity] = (components, legacy, dict(source=apk.provenance(obj),
                    asset=path, legacy=legacy, payload_sha256=sha(raw)))
        required = {row['entity'] for row in placement['entities']}
        required.update((navigation['character'], navigation['member']))
        required.update(references(list(local.values())))
        story_path = ROOT / 'unity/Assets/Official/World/Map/10/Source/island-stories.json'
        story_receipt_path = ROOT / 'assets/reference/official-map/current-map10-story-source-manifest.json'
        story_receipt = json.loads(story_receipt_path.read_bytes())
        if story_receipt['manifest'] != apk.version or story_receipt['output']['sha256'] != sha(story_path.read_bytes()):
            raise ValueError('Island NPC template references differ from current story source')
        story_source = json.loads(story_path.read_bytes())
        required.update(node['EntityClassId'] for graph in story_source['graphs'].values() for node in graph['nodes'].values()
                        if node['_type'] in ('AddMapExclusiveNpcAroundPlayerNode', 'AddMapExclusiveNpcNode') and node['EntityClassId'] > 0)
        inputs.extend(dict(path=source_path(p), sha256=sha(p.read_bytes())) for p in (story_path, story_receipt_path))
        templates, proofs = {}, {}
        while pending := sorted(required - set(templates)):
            for identity in pending:
                if identity not in candidates:
                    raise ValueError('Missing island entity/action template: ' + str(identity))
                components, legacy, proof = candidates[identity]
                values = {kind.removeprefix('Common.'): formats.component(kind, raw[2:] if legacy and raw else raw)
                          for kind, raw in components}
                templates[identity], proofs[identity] = values, proof
                required.update(references(values))
        mapping = {cls: name for cls, name in re.findall(
            r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
        tables = {}
        for cls in ('TbEntityExtendParameterInfo', 'TbEntityMapUIDisplayInfo', 'TbMapAreaInfo', 'TbMapInfo'):
            name = mapping[cls]
            bundle = 'config_luban_' + name.rsplit('/', 1)[0].replace('/', '_').lower() if '/' in name else 'config_luban'
            rows = constructors.table(payload(bundle, '/' + name + '.g.bytes'), cls)
            tables[cls] = [row for row in rows if row['ClassId'] == 10] if cls in ('TbMapAreaInfo', 'TbMapInfo') else [
                row for row in rows if row['EntityClassId'] in templates]
        source = ROOT / 'unity/Assets/Official/World/Map/10/Source/entity-rules.json'
        runtime = ROOT / 'unity/Assets/Official/World/Map/10/Resources/Map10/entity-rules.json'
        raw = encode(dict(manifest=apk.version, mapClassId=10, placement=placement,
                          entities=local, templates=templates, tables=tables))
        projected = encode(dict(manifest=apk.version, mapClassId=10, entityTemplates=[
            dict(EntityClassId=identity, Components=[dict(Type=kind, Json=json.dumps(fields, ensure_ascii=False, separators=(',', ':')))
                 for kind, fields in sorted(values.items())]) for identity, values in sorted(templates.items())]))
        for path, content in ((source, raw), (runtime, projected)):
            write(path, content)
            meta(path)
        consumed = set(formats.sources.values())
        for cls in constructors.sources:
            for folder in ('common-source/Common', 'common-source/Common.LubanGen'):
                path = code / folder / (cls + '.cs')
                if path.is_file():
                    consumed.add(path)
        verified = apk.source.verify_code_files(sorted(consumed))
        receipt = ROOT / 'assets/reference/official-map/current-map10-entity-rules-source-manifest.json'
        write(receipt, encode(dict(manifest=apk.version, mapClassId=10, apk_sha256=apk.source.apk_sha256,
            inputs=inputs, template_sources=proofs, verified_code_inputs=verified,
            outputs=[dict(path=source_path(p), sha256=sha(p.read_bytes())) for p in (source, runtime)],
            operation='Recover current island placements, complete template/action closure and the lookup rows for these classes/map 10. Project templates independently of story graphs; graphics and complete island playback remain separate verification.')))
        print('Map10 entity rules:', len(local), 'placements,', len(templates), 'templates/actions', flush=True)


if __name__ == '__main__':
    build()
