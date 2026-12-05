"""Bind existing monster preview animations to identical complete current native inputs."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace

from bind_current_materials import pointers
from current_native_apk import CurrentNativeApk
from home_bottom_bar_animator_binding import verify_controller
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents, identity, pointer
from refresh_current_home_tip_source_objects import encode, sha


RECEIPT = 'assets/reference/current-rt-monster-animators-source-manifest.json'
HISTORY = (
    'assets/reference/battle-animation/demon-result-rt-model-source-manifest.json',
    'assets/reference/daily-challenges/activity-rt-monster-assets-source-manifest.json',
)


def bind(work):
    if work.parent != ROOT / 'output/validation' or Path(json.loads(
            (work / '.zjcs-validation.json').read_bytes())['repository']).resolve() != ROOT:
        raise ValueError('Use an owned isolated validation directory')
    if (ROOT / RECEIPT).exists():
        raise FileExistsError(RECEIPT)
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, bundles = {}, [], {}

    def read(path):
        if path in dirty or not (ROOT / path).is_file():
            raise ValueError('Concurrent or absent animator input: ' + path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for receipt_path in HISTORY:
            receipt = json.loads(read(receipt_path))
            extraction = receipt['source_extraction']
            scopes = {p.split('/animators/', 1)[0] + '/animators/' for p in receipt['outputs'] if p.endswith('.controller')}
            if len(scopes) != 1:
                raise ValueError('Recover unique installed animator root')
            prefix, = scopes
            clips, controllers, consumed = {}, [], set()
            for native_path, projection in extraction['nativeAnimatorSources'].items():
                suffix = Path(native_path).suffix.lower()
                if suffix not in ('.anim', '.controller'):
                    continue
                path = prefix + native_path.split('ExportedProject/Assets/', 1)[1]
                if path not in tracked or path + '.meta' not in tracked:
                    raise ValueError('Only bind existing tracked animator assets')
                raw, meta = read(path), read(path + '.meta')
                if sha(raw) != receipt['outputs'][path] or sha(meta) != receipt['outputs'][path + '.meta']:
                    raise ValueError('Installed animator differs from its historical receipt: ' + path)
                original = extraction['sources'][projection['original']]
                bundle = original['source']['bundle']
                if bundle not in bundles:
                    bundles[bundle] = {str(o.path_id): o for o in apk.objects(bundle)}
                obj = bundles[bundle][original['source']['path_id']]
                native_identity = obj.assets_file.name + ':' + str(obj.path_id)
                if native_identity.casefold() != projection['original'].casefold() or sha(
                        obj.get_raw_data()) != original['payload_sha256']:
                    raise ValueError('Complete current animator input changed: ' + path)
                docs = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
                guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
                record = dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), guid=guid,
                              source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                              format_change=False,
                              historical=dict(receipt=receipt_path, native_projection=native_path,
                                              native_identity=projection['original'],
                                              object_sha256=original['payload_sha256']))
                if suffix == '.anim':
                    if obj.type.name != 'AnimationClip' or len(docs) != 1:
                        raise ValueError('Expected one installed AnimationClip')
                    body, = [v['AnimationClip'] for v in docs.values() if 'AnimationClip' in v]
                    fields = obj.read_typetree(check_read=True)
                    if body['m_Name'] != fields['m_Name'] or bool(body['m_Legacy']) != bool(fields['m_Legacy']):
                        raise ValueError('Animation projection identity or consumer mode differs')
                    if list(pointers(fields)) or re.findall(rb'guid: ([a-f0-9]{32})', raw):
                        raise ValueError('Bind animation external references separately')
                    if sha(raw) != projection['sha256']:
                        raise ValueError('Installed animation differs from the recorded native projection')
                    if guid in clips:
                        raise ValueError('Ambiguous installed animation GUID')
                    clips[guid] = (obj, record)
                else:
                    if obj.type.name != 'AnimatorController':
                        raise ValueError('Current controller type differs')
                    controllers.append((obj, docs, record))
                outputs.append(record)
            for obj, docs, record in controllers:
                root, = [key for key, value in docs.items() if 'AnimatorController' in value]
                binding = SimpleNamespace(recovery=SimpleNamespace(
                    fields=lambda value: value.read_typetree(check_read=True)), objects={})
                record['native_subassets'] = verify_controller(binding, obj, docs, root)
                motions = []
                for guid, clip in binding.objects.items():
                    if guid not in clips or identity(clips[guid][0]) != identity(clip):
                        raise ValueError('Controller motion differs from the installed clip source')
                    consumed.add(guid)
                    motions.append(dict(path=clips[guid][1]['path'], guid=guid,
                                        source=apk.provenance(clip), object_sha256=sha(clip.get_raw_data())))
                refs = {identity(pointer(p, obj)) for p in pointers(obj.read_typetree(check_read=True))}
                if refs != {identity(clip) for clip in binding.objects.values()}:
                    raise ValueError('Unsupported current controller dependency')
                record['motion_bindings'] = motions
            if consumed != clips.keys():
                raise ValueError('Recorded animation selection contains an unused clip')
            print('Bound current animator sources:', prefix, len(clips), len(controllers), flush=True)
    for name in ('scripts/bind_current_rt_monster_animators.py', 'scripts/current_native_apk.py',
                 'scripts/home_bottom_bar_animator_binding.py', 'scripts/prepare_current_partner_native.py'):
        read(name)
    for row in outputs:
        inputs.pop(row['path'])
    for name, digest in inputs.items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError('Animator binding input changed')
    for row in outputs:
        if sha((ROOT / row['path']).read_bytes()) != row['sha256'] or sha(
                (ROOT / (row['path'] + '.meta')).read_bytes()) != row['meta_sha256']:
            raise ValueError('Concurrent installed animator change')
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
                 operation='Bind existing monster preview controllers and every actual motion to complete identical current native inputs. Authenticate historical native-to-installed path and payload mappings, full controller states/transitions/conditions/parameters, exact clip identities and absence of external clip references. Preserve existing converted animation bytes, controller bindings, GUIDs and formats; no unused conversion or same-format runtime validation.')
    (work / 'rt-monster-animator-plan.json').write_bytes(encode(proof))
    (ROOT / RECEIPT).write_bytes(encode(proof))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work.resolve())
