"""Bind the existing Map13 native animation graph to byte-identical current objects."""
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT, UnityPy


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    receipt_path = ROOT / 'assets/reference/official-map/map13-native-prop-animators-source-manifest.json'
    destination = ROOT / 'assets/reference/official-map/current-map13-prop-animators-source-manifest.json'
    if destination.exists():
        raise FileExistsError(destination)
    receipt_raw = receipt_path.read_bytes()
    previous = json.loads(receipt_raw)
    inputs = {receipt_path.relative_to(ROOT).as_posix(): sha(receipt_raw)}
    outputs = {}
    def retained(record):
        path = ROOT / record['path']
        raw = path.read_bytes()
        if sha(raw) != record['sha256']:
            raise ValueError('Retained native graph output changed: ' + record['path'])
        item = dict(path=record['path'], sha256=record['sha256'])
        meta = Path(str(path) + '.meta')
        if meta.is_file():
            metadata = meta.read_bytes()
            if record.get('meta_sha256') and sha(metadata) != record['meta_sha256']:
                raise ValueError('Retained native graph metadata changed: ' + record['path'])
            item['meta_sha256'] = sha(metadata)
        outputs[record['path']] = item
        return raw
    original_raw = retained(previous['source'])
    original = json.loads(original_raw)
    retained(previous['execution_cases'])
    for row in previous['outputs']:
        retained(row)
    windows = previous['native_windows_bundle']
    bundle_raw = retained(windows)
    environment = UnityPy.load(bundle_raw)
    targets = {str(obj.path_id): obj for obj in environment.objects}
    window_objects = {row['key']: row for row in windows['objects']}
    sources, bundles = [], {}
    with Apk.current() as apk:
        for row in original['objects']:
            name = row['source']['bundle']
            if name not in bundles:
                bundles[name] = {str(obj.path_id): obj for obj in apk.objects(name)}
            obj = bundles[name].get(row['path_id'])
            if obj is None or obj.type.name != row['kind']:
                raise ValueError('Recover changed current native identity: ' + row['key'])
            raw = obj.get_raw_data()
            if sha(raw) != row['payload_sha256']:
                raise ValueError('Current native object changed; replace the graph before binding: ' + row['key'])
            converted = window_objects[row['key']]
            target = targets[converted['windows_path_id']]
            if (converted['source_payload_sha256'] != row['payload_sha256']
                    or sha(target.get_raw_data()) != converted['windows_payload_sha256']
                    or obj.serialized_type.old_type_hash != target.serialized_type.old_type_hash):
                raise ValueError('Windows native graph is not bound to this original object layout: ' + row['key'])
            sources.append(dict(runtime_key=row['key'], type=row['kind'], source=apk.provenance(obj),
                                original_sha256=sha(raw), native_type_hash=obj.serialized_type.old_type_hash.hex(),
                                windows_path_id=converted['windows_path_id'], windows_sha256=converted['windows_payload_sha256']))
        proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
            generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs,
            sources=sources, outputs=list(outputs.values()),
            replacement_policy='Every original controller and clip is byte-identical to the selected current APK/CDN object. Existing authoring outputs, execution metadata and Windows bundle retain their recorded bytes and GUIDs. Runtime keys are stable local identities; historical source receipts remain unchanged. No runtime validation or repeated conversion is required.')
    for row in outputs.values():
        if sha((ROOT / row['path']).read_bytes()) != row['sha256']:
            raise ValueError('Native graph changed during source binding: ' + row['path'])
    if receipt_path.read_bytes() != receipt_raw:
        raise ValueError('Native graph historical receipt changed during source binding')
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound existing Map13 native graph to current source:', len(sources), 'objects;', len(outputs), 'payloads')


if __name__ == '__main__':
    bind()
