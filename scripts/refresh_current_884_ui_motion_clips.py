"""Refresh existing priority-884 UI clips and their actual SDK script bindings."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from Crypto.Hash import MD4
import UnityPy
from UnityPy.classes.PPtr import PPtr
from bind_current_materials import pointers
from current_native_apk import CurrentNativeApk
from install_current_animation_assets import package_scripts
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents
from refresh_current_home_tip_source_objects import encode, sha
from replace_current_native_images import serialization_format


RECEIPT = 'assets/reference/dungeon-ui/current-884-ui-motion-clips-source-manifest.json'
RESULT = 'assets/reference/dungeon-ui/current-result-window-source-manifest.json'
RESULT_CLIP = 'unity/Assets/Official/Dungeons/ResultWindow/Prefabs/UI/Fight/GameEndPanelBase_Show.anim'
SDK_GUIDS = {'fe87c0e1cc204ed48ad3b37840f39efc', 'f4688fdb7df04437aeb418b961361dc5',
             '9541d86e2fd84c1d9990edf0852d74ab'}


def stage(work, receipt_path=RECEIPT):
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    selected = json.loads((work / 'preflight.json').read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, loaded = {}, [], {}

    def read(path):
        if path in dirty and path != Path(__file__).relative_to(ROOT).as_posix():
            raise ValueError('Concurrent UI animation input edit: ' + path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def relative(path):
        return path.relative_to(ROOT).as_posix()

    export = json.loads(read(relative(cache / 'native-export-source-manifest.json')))
    union_raw = read(relative(cache / 'source-manifest.json'))
    union = json.loads(union_raw)
    if (union['manifest'], union['apk_sha256']) != (source.version, source.apk_sha256) or export[
            'manifest'] != source.version or export['input_manifest_sha256'] != sha(union_raw):
        raise ValueError('Current export input identity differs')
    if export['exporter_sha256'] != sha(read('.tools/assetripper-1.3.14/AssetRipper.GUI.Free.exe')):
        raise ValueError('Native exporter identity changed')
    exported = {r['path']: r for r in export['outputs']}
    native_inputs = {r['name']: r for r in union['inputs'] if r.get('package') == 'DefaultPackage'}
    standards = package_scripts(SDK_GUIDS)
    if set(standards) != SDK_GUIDS:
        raise ValueError('Current SDK script bindings are incomplete')
    with CurrentNativeApk(cache, source.version) as apk:
        for row in selected:
            path = row['path']
            if path not in tracked or path + '.meta' not in tracked:
                raise ValueError('Only replace existing tracked animation assets')
            before, meta = read(path), read(path + '.meta')
            if sha(before) != row['sha256']:
                raise ValueError('Selected UI animation changed')
            historical = []
            for origin in row['historical']:
                receipt = json.loads(read(origin['receipt']))
                value = receipt
                for token in origin['pointer'].strip('/').split('/'):
                    token = token.replace('~1', '/').replace('~0', '~')
                    value = value[int(token)] if isinstance(value, list) else value[token]
                if isinstance(value, dict) and value.get('path') == path and value.get('sha256') in {
                        sha(before), sha(before.replace(b'\r\n', b'\n'))}:
                    historical.append(origin)
            if not historical:
                raise ValueError('Authenticate the existing historical animation projection')
            docs = documents(before.decode('utf-8-sig').replace('\r\n', '\n'))
            old_id, = docs
            old = docs[old_id]['AnimationClip']
            record = dict(path=path, previous_sha256=sha(before), meta_sha256=sha(meta),
                          format_change=False, historical=historical)
            if row['name'] == 'GameEndPanelBase_Show':
                proof = json.loads(read(RESULT))
                if (proof['manifest'], proof['apk_sha256']) != (source.version, source.apk_sha256):
                    raise ValueError('Current result animation belongs to another source')
                source_row, = [r for r in proof['installed_outputs'] if r['path'] == RESULT_CLIP]
                payload = read(RESULT_CLIP)
                if sha(payload) != source_row['sha256']:
                    raise ValueError('Current result animation changed')
                record['current_conversion'] = dict(receipt=RESULT, path=RESULT_CLIP, sha256=sha(payload))
            else:
                if len(row['natives']) != 1 or len(row['exports']) != 1:
                    raise ValueError('Resolve a unique current native animation and export')
                native, converted = row['natives'][0], row['exports'][0]
                origin = native['source']
                obj, = [o for o in apk.objects(origin['bundle'])
                        if str(o.path_id) == native['path_id'] and o.assets_file.name == native['cab']]
                fields = obj.read_typetree(check_read=True)
                if obj.type.name != 'AnimationClip' or apk.provenance(obj) != origin or sha(
                        obj.get_raw_data()) != native['object_sha256'] or fields['m_Name'] != row['name']:
                    raise ValueError('Current native animation identity differs')
                if origin['bundle'] not in loaded:
                    entry = native_inputs[origin['bundle']]
                    raw = read(relative(cache / entry['output']))
                    if sha(raw) != entry['decoded_sha256']:
                        raise ValueError('Native export cached bundle changed')
                    loaded[origin['bundle']] = {(o.assets_file.name, str(o.path_id)): o
                                               for o in UnityPy.load(raw).objects}
                cached = loaded[origin['bundle']][(obj.assets_file.name, str(obj.path_id))]
                if cached.get_raw_data() != obj.get_raw_data() or cached.read_typetree(check_read=True) != fields:
                    raise ValueError('Export input differs from the actual selected official object')
                export_path = converted['path']
                payload = read(relative(cache / 'native-export' / export_path))
                if sha(payload) != exported[export_path]['sha256'] or sha(payload) != converted['sha256']:
                    raise ValueError('Current animation export changed')
                remap, bindings = {}, []
                for value in pointers(fields):
                    dep = PPtr(**value, assetsfile=obj.assets_file).deref()
                    if dep.type.name != 'MonoScript':
                        raise ValueError('Bind additional native animation references separately')
                    typ = dep.read()
                    full = '.'.join(filter(None, (typ.m_Namespace, typ.m_ClassName)))
                    sdk, = [r for r in standards.values() if r['full_name'] == full
                            and r['assembly'] == typ.m_AssemblyName.removesuffix('.dll')]
                    assembly = typ.m_AssemblyName.removesuffix('.dll')
                    dll_meta, = [p for p in exported if p.endswith('/' + assembly + '.dll.meta')]
                    metadata = read(relative(cache / 'native-export' / dll_meta))
                    if sha(metadata) != exported[dll_meta]['sha256']:
                        raise ValueError('Exported SDK assembly metadata changed')
                    guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata)[1].decode()
                    file_id = int.from_bytes(MD4.new(b's\0\0\0' + (
                        typ.m_Namespace + typ.m_ClassName).encode()).digest()[:4], 'little', signed=True)
                    key = (file_id, guid)
                    target = dict(fileID=11500000, guid=sdk['guid'], type=3)
                    if key in remap and remap[key] != target:
                        raise ValueError('Ambiguous exported script identity')
                    remap[key] = target
                    for entry in sdk['inputs']:
                        if sha(read(entry['path'])) != entry['sha256']:
                            raise ValueError('Current SDK script source changed')
                    bindings.append(dict(source=apk.provenance(dep), object_sha256=sha(dep.get_raw_data()),
                                         full_name=full, assembly=assembly,
                                         exported_pointer=dict(fileID=file_id, guid=guid, type=3),
                                         current_pointer=target))
                after_docs = documents(payload.decode('utf-8-sig').replace('\r\n', '\n'))
                clip_id, = after_docs
                body = after_docs[clip_id]['AnimationClip']
                native_clip = obj.read()
                settings = body['m_AnimationClipSettings']
                if body['m_Name'] != fields['m_Name'] or body['m_Legacy'] != fields['m_Legacy'] or body[
                        'm_SampleRate'] != fields['m_SampleRate'] or body['m_WrapMode'] != fields['m_WrapMode']:
                    raise ValueError('Current export playback identity differs')
                if abs(settings['m_StartTime'] - native_clip.m_MuscleClip.m_StartTime) > 1e-6 or abs(
                        settings['m_StopTime'] - native_clip.m_MuscleClip.m_StopTime) > 1e-6 or bool(
                        settings['m_LoopTime']) != bool(native_clip.m_MuscleClip.m_LoopTime):
                    raise ValueError('Current export playback settings differ')
                actual = {(int(a), b.decode()) for a, b in re.findall(
                    rb'\{fileID: (-?\d+), guid: ([a-f0-9]{32}), type: 3\}', payload)}
                if actual != remap.keys() or {g.decode() for g in re.findall(
                        rb'guid: ([a-f0-9]{32})', payload)} != {g for _, g in remap}:
                    raise ValueError('Current exported script reference set differs from native dependencies')

                def replace(match):
                    ptr = remap[(int(match[1]), match[2].decode())]
                    return ('{fileID: 11500000, guid: ' + ptr['guid'] + ', type: 3}').encode()

                payload = re.sub(rb'\{fileID: (-?\d+), guid: ([a-f0-9]{32}), type: 3\}', replace, payload)
                record.update(source=origin, cab=obj.assets_file.name, object_sha256=sha(obj.get_raw_data()),
                              native_export=dict(path=relative(cache / 'native-export' / export_path),
                                                 sha256=exported[export_path]['sha256']),
                              script_bindings=bindings)
            new_docs = documents(payload.decode('utf-8-sig').replace('\r\n', '\n'))
            new_id, = new_docs
            after = new_docs[new_id]['AnimationClip']
            if any(old[k] != after[k] for k in ('serializedVersion', 'm_Name', 'm_Legacy')):
                raise ValueError('Animation load identity changed; separate validation required')
            payload = payload.replace(b'--- !u!74 &' + str(new_id).encode(),
                                      b'--- !u!74 &' + str(old_id).encode(), 1)
            if b'\r\n' in before:
                payload = payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            if serialization_format(before) != serialization_format(payload):
                raise ValueError('Animation format changed; separate validation required')
            staged = work / 'staged' / path
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(payload)
            record['sha256'] = sha(payload)
            outputs.append(record)
            inputs.pop(path)
    for name in ('scripts/refresh_current_884_ui_motion_clips.py', 'scripts/current_native_apk.py',
                 'scripts/install_current_animation_assets.py', 'scripts/replace_current_native_images.py'):
        read(name)
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                 receipt_path=receipt_path,
                 outputs=outputs, global_export_completed=export['completed'],
                 operation='Replace only existing UI clips, prioritizing 884, with complete authenticated current exports or the already installed current result-window clip. Bind each actual native SDK script type to its current package script using the exported assembly GUID and declared type file ID. Preserve clip formats, consumer modes, names, local IDs, GUIDs and metadata; no unused resource conversion or same-format runtime validation.')
    (work / 'motion-clip-plan.json').write_bytes(encode(proof))
    print('Staged priority-884 current UI motion clips:', len(outputs), flush=True)


def install(work, receipt_path=RECEIPT):
    proof = json.loads((work / 'motion-clip-plan.json').read_bytes())
    source = OfficialSource()
    if proof.get('receipt_path', RECEIPT) != receipt_path:
        raise ValueError('Staged animation receipt destination differs')
    if (proof['manifest'], proof['apk_sha256']) != (source.version, source.apk_sha256):
        raise ValueError('Staged UI animation source differs')
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for name, digest in proof['inputs'].items():
        if (name in dirty and name != Path(__file__).relative_to(ROOT).as_posix()) or sha((ROOT / name).read_bytes()) != digest:
            raise ValueError('UI animation preparation input changed: ' + name)
    for row in proof['outputs']:
        path = row['path']
        if path in dirty or path + '.meta' in dirty or sha((ROOT / path).read_bytes()) != row[
                'previous_sha256'] or sha((ROOT / (path + '.meta')).read_bytes()) != row['meta_sha256']:
            raise ValueError('Concurrent installed UI animation edit')
        if sha((work / 'staged' / path).read_bytes()) != row['sha256']:
            raise ValueError('Staged UI animation changed')
    for row in proof['outputs']:
        (ROOT / row['path']).write_bytes((work / 'staged' / row['path']).read_bytes())
    (ROOT / receipt_path).write_bytes(encode(proof))
    print('Installed priority-884 current UI motion clips:', len(proof['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--receipt', default=RECEIPT)
    args = parser.parse_args()
    work = args.work.resolve()
    if work.parent != ROOT / 'output/validation' or Path(json.loads(
            (work / '.zjcs-validation.json').read_bytes())['repository']).resolve() != ROOT:
        raise ValueError('Use an owned isolated validation directory')
    destination = (ROOT / args.receipt).resolve()
    if not destination.is_relative_to(ROOT / 'assets/reference') or not destination.name.endswith('-source-manifest.json'):
        raise ValueError('Use a source receipt beneath assets/reference')
    if destination.exists():
        raise FileExistsError(destination)
    (install if args.install else stage)(work, destination.relative_to(ROOT).as_posix())
