"""Stage current official templates for the already installed Map15 group."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from finalize_current_grid_entity_assets import layout
from official_apk import ROOT
from official_ec_codec import Formats
from official_map_codec import unpack
from official_source import OfficialSource

HISTORY = 'assets/reference/official-map/map15-group-data-source-manifest.json'
TEMPLATES = 'unity/Assets/Game/Resources/Map15/Group/entity-templates.json'
CATALOG = 'unity/Assets/Game/Resources/Map15/Group/group-catalog.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty and path + '.meta' not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    old_raw, meta_raw = read(TEMPLATES), read(TEMPLATES + '.meta')
    catalog_raw = read(CATALOG)
    historical, = [r for r in history['outputs'] if r['path'] == TEMPLATES]
    assert historical['sha256'] in (sha(old_raw), sha(old_raw.replace(b'\r\n', b'\n')))
    old = json.loads(old_raw)
    catalog = json.loads(catalog_raw)
    assert old['manifest'] == catalog['manifest'] == history['manifest']
    expected = {r['entityClassId']: r for r in old['templates']}
    assert len(expected) == len(old['templates']) == catalog['counts']['templates']
    selected = {}
    source = OfficialSource()
    formats = Formats(source.prepared_path / 'official-code')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for address, pointer in apk.container('config_ec'):
            if not address.rsplit('/', 1)[-1].startswith(('World', 'ActionWorld', 'ActionCommon', 'Map', 'map_', 'ActivityMusicFestiva')):
                continue
            obj = pointer.deref()
            raw = obj.read().m_Script
            raw = raw.encode('utf8', 'surrogateescape') if isinstance(raw, str) else bytes(raw)
            try:
                rows, legacy = unpack(raw)[0], False
            except (ValueError, TypeError):
                rows, legacy = unpack(raw[2:])[0], True
            for parent, identity, components in rows:
                if parent or identity not in expected:
                    continue
                selected.setdefault(identity, []).append((address, legacy, components, obj, raw))
        assert set(selected) == set(expected), ('Missing current template', sorted(set(expected) - set(selected)))
        templates, sources, changes = [], {}, []
        for identity, old_row in sorted(expected.items()):
            choices = selected[identity]
            preferred = [r for r in choices if not r[1]] or choices
            assert len(preferred) == 1, ('Ambiguous current template', identity, [r[0] for r in preferred])
            address, legacy, components, obj, raw = preferred[0]
            values = {name.removeprefix('Common.'): formats.component(name, data[2:] if legacy and data else data)
                      for name, data in components}
            assert len(values) == len(components)
            before = {r['name']: json.loads(r['json']) for r in old_row['components']}
            assert len(before) == len(old_row['components'])
            changed = sorted(k for k in set(values) | set(before) if values.get(k) != before.get(k))
            if changed:
                changes.append(dict(entityClassId=identity, components=changed,
                    format_changed=layout(values) != layout(before)))
            templates.append(dict(entityClassId=identity, components=[dict(name=name,
                json=json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')))
                for name, value in sorted(values.items())]))
            evidence = dict(asset=address, source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                payload_sha256=sha(raw), legacy=legacy)
            assert address not in sources or sources[address] == evidence
            sources[address] = evidence
        union = apk.native_union_identity
    assert sum(len(r['components']) for r in templates) == catalog['counts']['templateComponents']
    formatter_inputs = source.verify_code_files(sorted(set(formats.sources.values())))
    payload = (json.dumps(dict(manifest=source.version, templates=templates), ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode('utf8')
    target = work / 'entity-templates.json'
    assert not target.exists()
    target.write_bytes(payload)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    plan = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        original_manifest=old['manifest'], native_input_union=union, sources=sources, formatter_inputs=formatter_inputs,
        staged=dict(path=target.relative_to(ROOT).as_posix(), sha256=sha(payload)),
        output=dict(path=TEMPLATES, previous_sha256=sha(old_raw), sha256=sha(payload), meta_sha256=sha(meta_raw)),
        changes=changes, validation_required=any(r['format_changed'] for r in changes), installed=False)
    (work / 'map15-template-plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Staged existing templates:', len(templates), 'changed:', len(changes),
          'format changes:', sum(r['format_changed'] for r in changes), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work)
