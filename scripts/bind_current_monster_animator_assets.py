"""Bind installed monster Animator controllers to byte-identical current bundles."""
import collections
import hashlib
import json
import uuid
from pathlib import Path

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource


BASE = 'unity/Assets/Official/Combat/NativeMonsters/'
INVENTORY = BASE + 'inventory.json'
HISTORY = 'assets/reference/battle-animation/live-monsters-source-manifest.json'
STATE_CONFIG = 'unity/Assets/Game/Resources/Combat/monster-animator-bindings.json'
STATE_RECEIPT = 'assets/reference/battle-animation/current-monster-animator-bindings-source-manifest.json'
CLIP_RECEIPT = 'assets/reference/battle-animation/current-monster-animation-clips-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-monster-animator-assets-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bundle_sha(record):
    return record.get('raw_sha256', record.get('bundle_sha256'))


def bundle_size(record):
    return record.get('raw_size', record.get('bundle_size'))


def build():
    source = OfficialSource()
    if source.version != '911_156995':
        raise ValueError('Review the selected monster Animator source')
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    states = json.loads(read(STATE_RECEIPT))
    clips = json.loads(read(CLIP_RECEIPT))
    baseline_raw = read(RECEIPT)
    baseline = json.loads(baseline_raw)
    inventory = json.loads(read(INVENTORY))
    config = json.loads(read(STATE_CONFIG))
    state_output, = [row for row in states['outputs'] if row['path'] == STATE_CONFIG]
    if (history['manifest'] != '884_156692' or inventory['manifest'] != history['manifest']
            or states['manifest'] != source.version or clips['manifest'] != source.version
            or baseline['manifest'] != source.version or baseline['apk_sha256'] != source.apk_sha256
            or states['apk_sha256'] != source.apk_sha256 or clips['apk_sha256'] != source.apk_sha256
            or config['manifest'] != source.version or inputs[STATE_CONFIG] != state_output['sha256']
            or inputs[INVENTORY] != history['outputs'][INVENTORY]):
        raise ValueError('Existing monster Animator source receipts differ')
    if 'controller_bundle_verification' in baseline:
        raise ValueError('Preserve the existing current controller bundle verification')
    for path, expected in baseline['inputs'].items():
        if sha(read(path)) != expected:
            raise ValueError('Historical Animator receipt input changed: ' + path)
    previous_state, = [row for row in baseline['outputs'] if row['path'] == STATE_CONFIG]
    if previous_state['sha256'] != state_output['previous_sha256']:
        raise ValueError('Historical current-source state binding differs')
    for item in baseline['outputs']:
        path = item['path']
        expected = state_output['sha256'] if path == STATE_CONFIG else item['sha256']
        if sha(read(path)) != expected:
            raise ValueError('Retained current Animator asset changed: ' + path)
    if sha(read(STATE_CONFIG + '.meta')) != state_output['meta_sha256']:
        raise ValueError('Existing monster state metadata differs')
    by_id = {row['entityId']: row for row in inventory['models']}
    if len(by_id) != len(inventory['models']):
        raise ValueError('Existing monster identities are ambiguous')
    clip_outputs = {row['path']: row for row in clips['outputs']}
    if len(clip_outputs) != len(clips['outputs']):
        raise ValueError('Current monster clip receipt has duplicate paths')
    selected = {}
    verified_clips = set()
    baseline_sources = {row['path']: row for row in baseline['sources']}
    if len(baseline_sources) != len(baseline['sources']):
        raise ValueError('Current Animator receipt has duplicate source paths')
    extraction = history['source_extraction']
    for actor in states['originals']:
        row = by_id[actor['entityId']]
        path = BASE + row['nativeController']
        if not path.startswith(BASE + 'animators/') or not path.endswith('.controller'):
            raise ValueError('A selected Animator is outside the installed controller directory')
        native_key = 'ExportedProject/Assets/' + row['nativeController'].removeprefix('animators/')
        native = extraction['nativeAnimatorSources'][native_key]
        previous = extraction['sources'][native['original']]
        current = actor['controller']
        existing = baseline_sources[path]
        old_cab, old_id = native['original'].rsplit(':', 1)
        if (current['cab'].lower() != old_cab.lower() or current['source']['path_id'] != old_id
                or current['sha256'] != previous['payload_sha256']
                or existing['type'] != 'AnimatorController' or existing['source'] != current['source']
                or existing['original_sha256'] != current['sha256']
                or current['source']['bundle_hash'] != previous['source']['bundle_hash']
                or bundle_sha(current['source']) != bundle_sha(previous['source'])
                or bundle_size(current['source']) != bundle_size(previous['source'])):
            raise ValueError('Current complete Animator bundle differs: ' + path)
        for clip in actor['clips']:
            output = clip_outputs[clip['path']]
            if (output['historical_original'] != clip['original'] or output['source'] != clip['source']
                    or output['original_sha256'] != clip['sha256'] or output['non_null_object_references']):
                raise ValueError('Current used Animator motion differs: ' + clip['path'])
            if clip['path'] not in verified_clips:
                if (sha(read(clip['path'])) != output['sha256']
                        or sha(read(clip['path'] + '.meta')) != output['meta_sha256']):
                    raise ValueError('Installed Animator motion changed: ' + clip['path'])
                verified_clips.add(clip['path'])
        record = dict(path=path, original=native['original'], historical=previous,
                      current=current, historical_native_sha256=native['sha256'])
        if path in selected and selected[path] != record:
            raise ValueError('An installed Animator has ambiguous source identities: ' + path)
        selected[path] = record
    if {row['entityId'] for row in config['models']} != {row['entityId'] for row in states['originals']}:
        raise ValueError('Current Animator graph selection differs from installed bindings')

    groups = collections.defaultdict(list)
    for record in selected.values():
        groups[record['current']['source']['bundle']].append(record)
    outputs = []
    cache = source.prepared_path / 'native-conversion'
    with CurrentNativeApk(cache, source.version) as apk:
        union = apk.native_union_identity
        if sha(read(union['path'])) != union['sha256']:
            raise ValueError('Current original bundle union differs')
        for bundle, records in sorted(groups.items()):
            objects = {(obj.assets_file.name.lower(), str(obj.path_id)): obj for obj in apk.objects(bundle)
                       if obj.type.name == 'AnimatorController'}
            for record in records:
                path = record['path']
                current = record['current']
                obj = objects[(current['cab'].lower(), current['source']['path_id'])]
                if (apk.provenance(obj) != current['source'] or sha(obj.get_raw_data()) != current['sha256']
                        or current['source']['manifest'] != source.version):
                    raise ValueError('Current original Animator differs: ' + path)
                raw = read(path)
                meta = read(path + '.meta')
                if sha(raw) != history['outputs'][path] or sha(meta) != history['outputs'][path + '.meta']:
                    raise ValueError('Existing Animator asset or metadata changed: ' + path)
                outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta),
                    historical_original=record['original'], original_sha256=sha(obj.get_raw_data()),
                    historical_bundle_sha256=bundle_sha(record['historical']['source']),
                    source=apk.provenance(obj), cab=obj.assets_file.name,
                    historical_native_sha256=record['historical_native_sha256']))

    for path in ('official-source.json', 'scripts/bind_current_monster_animator_assets.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/official_source.py',
                 'scripts/official_bundle_reader.py', 'scripts/official_cloud_cache.py',
                 'scripts/bind_current_monster_animator_bindings.py',
                 'scripts/bind_current_monster_animation_clips.py'):
        read(path)
    for path, expected in inputs.items():
        if sha((ROOT / path).read_bytes()) != expected:
            raise ValueError('Monster Animator source changed during extraction: ' + path)
    previous_state['sha256'] = state_output['sha256']
    retained_outputs = {row['path'] for row in baseline['outputs']}
    baseline['controller_bundle_verification'] = dict(
        generator=dict(path='scripts/bind_current_monster_animator_assets.py',
                       sha256=inputs['scripts/bind_current_monster_animator_assets.py']),
        inputs={path: value for path, value in inputs.items() if path != RECEIPT and path not in retained_outputs},
        controllers=outputs,
        state_binding_receipt=dict(path=STATE_RECEIPT, sha256=inputs[STATE_RECEIPT]),
        clip_receipt=dict(path=CLIP_RECEIPT, sha256=inputs[CLIP_RECEIPT]),
        operation='Verify the complete current and historical original controller bundles and objects are byte-identical, including their serialized reference tables. Check each used state and motion through the current graph and clip receipts; preserve installed Animator payloads, GUIDs and metadata.')
    target = ROOT / RECEIPT
    temporary = target.with_name('.' + target.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        crlf = baseline_raw.count(b'\r\n')
        if crlf and crlf != baseline_raw.count(b'\n'):
            raise ValueError('Current monster Animator receipt has mixed line endings')
        newline = '\r\n' if crlf else '\n'
        payload = (json.dumps(baseline, ensure_ascii=False, indent=2) + '\n').replace('\n', newline).encode('utf-8')
        with temporary.open('xb') as stream:
            stream.write(payload)
        if sha(target.read_bytes()) != inputs[RECEIPT]:
            raise ValueError('Current monster Animator receipt changed before publication')
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    print('Bound existing identical monster Animator assets to current originals:', len(outputs))


if __name__ == '__main__':
    build()
