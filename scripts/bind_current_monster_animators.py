"""Bind the complete retained monster animation graph to unchanged current objects."""
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    receipt_path = ROOT / 'assets/reference/battle-animation/live-monsters-source-manifest.json'
    binding_path = ROOT / 'assets/reference/battle-animation/monster-animator-bindings-source-manifest.json'
    destination = ROOT / 'assets/reference/battle-animation/current-monster-animator-assets-source-manifest.json'
    if destination.exists():
        raise FileExistsError(destination)
    original_raw, binding_raw = receipt_path.read_bytes(), binding_path.read_bytes()
    previous, binding = json.loads(original_raw), json.loads(binding_raw)
    extraction = previous['source_extraction']
    inputs = {receipt_path.relative_to(ROOT).as_posix(): sha(original_raw),
              binding_path.relative_to(ROOT).as_posix(): sha(binding_raw)}
    outputs, sources, bundles = {}, [], {}
    with Apk.current() as apk:
        for relative, row in extraction['nativeAnimatorSources'].items():
            original = extraction['sources'][row['original']]
            source = original['source']
            name = source['bundle']
            if name not in bundles:
                bundles[name] = {str(obj.path_id): obj for obj in apk.objects(name)}
            obj = bundles[name].get(str(source['path_id']))
            if obj is None or obj.type.name not in ('AnimationClip', 'AnimatorController'):
                raise ValueError('Recover changed current monster animation identity: ' + row['original'])
            raw = obj.get_raw_data()
            if sha(raw) != original['payload_sha256']:
                raise ValueError('Replace changed monster animation before source binding: ' + row['original'])
            target = 'unity/Assets/Official/Combat/NativeMonsters/animators/' + relative.removeprefix('ExportedProject/Assets/')
            for path in (target, target + '.meta'):
                payload = (ROOT / path).read_bytes()
                if sha(payload) != previous['outputs'][path]:
                    raise ValueError('Retained monster animation output changed: ' + path)
                outputs[path] = dict(path=path, sha256=sha(payload))
            sources.append(dict(path=target, type=obj.type.name, source=apk.provenance(obj),
                                original_sha256=sha(raw), historical_native_sha256=row['sha256']))
        for path, expected in binding['outputs'].items():
            raw = (ROOT / path).read_bytes()
            if sha(raw) != expected:
                raise ValueError('Retained monster state binding changed: ' + path)
            outputs[path] = dict(path=path, sha256=sha(raw))
        proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
            generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs,
            sources=sources, outputs=list(outputs.values()),
            replacement_policy='All original controller and clip payloads are byte-identical to the selected current APK/CDN objects. Retain verified native assets, metadata GUIDs, state bindings and their local load identities. Export-generated collision suffixes do not define official object identity. No repeated conversion or runtime validation is required. Skeleton, texture and other monster resources remain separately sourced.')
    for row in outputs.values():
        if sha((ROOT / row['path']).read_bytes()) != row['sha256']:
            raise ValueError('Monster animation output changed during binding: ' + row['path'])
    for name, expected in inputs.items():
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Monster animation historical receipt changed during binding: ' + name)
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound complete current monster animation graph:', len(sources), 'objects;', len(outputs), 'installed payloads')


if __name__ == '__main__':
    bind()
