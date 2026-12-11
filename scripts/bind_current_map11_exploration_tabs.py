"""Bind installed exploration tab clips and their export records to current inputs."""
import json
import subprocess
from pathlib import Path

from current_native_apk import CurrentNativeApk
from official_source import OfficialSource, ROOT
from refresh_current_battle_bgm_assets import sha, encode


HISTORY = 'assets/reference/official-map/mainline-modules-source-manifest.json'
CURRENT = 'assets/reference/official-map/current-map-ui-animation-inputs-source-manifest.json'
UI = 'unity/Assets/Official/World/Map/11/UI/map11-ui.json'
RECEIPT = 'assets/reference/official-map/current-map11-exploration-tabs-source-manifest.json'


def bind():
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    assert not (ROOT / RECEIPT).exists()
    history = json.loads(read(HISTORY))
    current = json.loads(read(CURRENT))
    assert current['manifest'] == source.version and current['apk_sha256'] == source.apk_sha256
    before = read(UI)
    ui = json.loads(before)
    outputs, records = [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for historical in history['tab_animation_records']:
            component, = [c for c in ui['components'] if c.get('path') == historical['path'] and
                          any(v.get('name') == historical['clip'] for v in c.get('fields', {}).get('clips', []))]
            clip, = [v for v in component['fields']['clips'] if v['name'] == historical['clip']]
            assert sha(json.dumps(clip, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()) == historical['sha256_export_record']
            old_source = clip['source']
            key = old_source['bundle'] + ':' + str(old_source['path_id'])
            native = current['native_clips'][key]
            assert native['unchanged']
            obj, = [o for o in apk.objects(old_source['bundle']) if str(o.path_id) == str(old_source['path_id'])]
            assert obj.type.name == 'AnimationClip' and obj.read().m_Name == clip['nativeName']
            assert sha(obj.get_raw_data()) == native['object_sha256']
            assert old_source['raw_sha256'] == native['source']['raw_sha256']
            equivalents = [r for r in current['outputs'] if '/Map12/UI/Native-' in r['path'] and
                          any(v['native_proof'] == key for v in r.get('candidate_inputs', []))]
            assert len(equivalents) == 2
            for equivalent in equivalents:
                path = equivalent['path'].replace('/Map12/', '/Map11/')
                if any(r['path'] == path for r in outputs):
                    continue
                raw, meta = read(path), read(path + '.meta')
                old, = [r for r in history['tab_outputs'] if r['path'] == path]
                assert sha(raw.replace(b'\r\n', b'\n')) == old['sha256'] == equivalent['sha256']
                assert raw.replace(b'\r\n', b'\n') == read(equivalent['path']).replace(b'\r\n', b'\n')
                assert sha(read(equivalent['path'] + '.meta')) == equivalent['meta_sha256']
                old_meta, = [r for r in history['tab_outputs'] if r['path'] == path + '.meta']
                assert old_meta['sha256'] in {sha(meta), sha(meta.replace(b'\r\n', b'\n'))}
                outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta),
                    native_proof=key, current_equivalent=equivalent['path'],
                    format='Identical complete installed clip bytes; existing consumer adaptation, GUID and local ID retained'))
            clip['source'] = apk.provenance(obj)
            records.append(dict(panel=historical['panel'], path=historical['path'], clip=clip['name'],
                previous_export_sha256=historical['sha256_export_record'], source=clip['source'],
                object_sha256=native['object_sha256']))
    assert len(outputs) == len(records) == 4
    original_ui = json.loads(before)
    assert json.dumps(original_ui, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode() == before.rstrip(b'\r\n')
    suffix = before[len(before.rstrip(b'\r\n')):]
    after = json.dumps(ui, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode() + suffix
    # Preserve all configuration values outside the four source records.
    restored = json.loads(after)
    for old, new in zip(json.loads(before)['components'], restored['components']):
        for a, b in zip(old.get('fields', {}).get('clips', []), new.get('fields', {}).get('clips', [])):
            if a != b:
                b['source'] = a['source']
    assert restored == json.loads(before)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    outputs.append(dict(path=UI, previous_sha256=sha(before), sha256=sha(after),
        format='Existing JSON structure; only four clip source records updated'))
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in inputs.items()],
        generator_sha256=sha(Path(__file__).read_bytes()), records=records, outputs=outputs,
        operation='Existing exploration tab animations equal the authenticated current complete clips. Retain payloads and metadata; synchronize only their export source records. No unused resources converted or runtime version binding added.')
    assert (ROOT / UI).read_bytes() == before
    (ROOT / UI).write_bytes(after)
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Bound four existing exploration tab animations and synchronized their source records.')


if __name__ == '__main__':
    bind()
