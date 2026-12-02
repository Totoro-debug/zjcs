"""Bind existing Wwise reference assets through current intrinsic GUIDs and complete fields."""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

from Crypto.Hash import MD4
from UnityPy.classes.PPtr import PPtr

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_existing_sprites import pointer
from refresh_current_weapon_meshes import documents, same_native_fields


RECEIPT = 'assets/reference/current-wwise-reference-assets-source-manifest.json'
KINDS = {'WwiseEventReference', 'WwiseSwitchReference', 'WwiseSwitchGroupReference'}
EDITOR = {'m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance',
          'm_PrefabAsset', 'm_EditorHideFlags', 'm_EditorClassIdentifier'}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(work):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    selection = json.loads((work / 'remaining-wwise-reference-selection.json').read_bytes())
    owners = json.loads((work / 'wwise-reference-guid-owners.json').read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending, script_bindings = {}, [], [], {}

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def local(path):
        raw = read(path)
        headers = re.findall(rb'(?m)^--- !u!(\d+) &(-?\d+)', raw)
        assert len(headers) == 1 and headers[0][0] == b'114'
        parsed = documents(raw)
        fields = next(iter(parsed.values()))['MonoBehaviour']
        assert not fields['m_GameObject']['fileID']
        for key in EDITOR & fields.keys():
            value = fields[key]
            assert value in ('', 'null', '0', None) or isinstance(value, dict) and value == {'fileID': 0}, (path, key)
        meta = read(path + '.meta')
        return raw, fields, meta

    def owner(reference):
        options = owners[reference['guid']]
        assert len(options) == 1, ('Ambiguous local GUID owner', reference)
        path, = options
        metadata = read(path + '.meta')
        assert re.search(rb'(?m)^guid: ' + reference['guid'].encode() + rb'\r?$', metadata)
        return path

    def script(reference, native_script):
        typ = native_script.read()
        kind = typ.m_ClassName
        assert kind in KINDS
        path = owner(reference)
        key = path + ':' + kind
        if key in script_bindings:
            return script_bindings[key]
        raw = read(path)
        binding = dict(path=path, sha256=sha(raw), pointer=reference, native_class=kind,
                       native_namespace=typ.m_Namespace, native_assembly=typ.m_AssemblyName)
        if path.endswith('.cs'):
            assert reference['fileID'] == 11500000
            assert re.search(r'\bclass\s+' + re.escape(kind) + r'\b', raw.decode('utf-8-sig'))
            binding['format'] = 'Existing C# script with the current native class name and serialized fields'
        else:
            assert path.endswith('.dll') and kind == 'WwiseEventReference' and not typ.m_Namespace
            expected_id, = struct.unpack('<i', MD4.new(('s\0\0\0' + kind).encode()).digest()[:4])
            assert reference['fileID'] == expected_id
            dotnet = '.tools/dotnet/dotnet.exe'
            ilspy = '.tools/ilspycmd/tools/net10.0/any/ilspycmd.dll'
            read(dotnet)
            read(ilspy)
            declarations = {}
            for name in (kind, 'WwiseObjectReference'):
                result = subprocess.run([str(ROOT / dotnet), str(ROOT / ilspy), '-t', name, str(ROOT / path)],
                    capture_output=True, text=True, encoding='utf-8', check=True,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                text = result.stdout
                parent = 'WwiseObjectReference' if name == kind else 'ScriptableObject'
                assert re.search(r'\bclass\s+' + name + r'\s*:\s*' + parent + r'\b', text)
                fields = re.findall(r'^\s*(?:public|private|protected)\s+(\w+)\s+(\w+)\s*;', text, re.M)
                expected = [] if name == kind else [('string', 'objectName'), ('uint', 'id'), ('string', 'guid')]
                assert fields == expected
                declarations[name] = dict(base=parent, fields=[dict(type=t, name=n) for t, n in fields], decompiled_sha256=sha(text.encode()))
            binding.update(format='Existing DLL type and Unity MonoScript ID; statically decoded inherited serialized fields', declarations=declarations)
        script_bindings[key] = binding
        return binding

    cache = source.prepared_path / 'native-conversion'
    code = source.prepared_path / 'code-manifest.json'
    read(code.relative_to(ROOT).as_posix())
    read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())
    managed = cache / 'changed-inputs/Managed'
    if not managed.is_dir():
        managed = cache / 'inputs/Managed'
    for path in sorted(managed.glob('*.dll')):
        read(path.relative_to(ROOT).as_posix())
    schemas = CurrentSchemas()
    wanted, accepted = set(), []
    for row in selection:
        path = row['path']
        if any(p in dirty for p in [path, path + '.meta', *[h['receipt'] for h in row['historical']]]):
            pending.append(dict(path=path, reason='Concurrent asset or historical source edit'))
            continue
        raw, fields, meta = local(path)
        historical = []
        for prior in row['historical']:
            recorded = pointer(json.loads(read(prior['receipt'])), prior['pointer'])
            digest = recorded['sha256'] if isinstance(recorded, dict) else recorded
            assert digest == prior['sha256']
            if digest in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                historical.append(prior)
        if not historical:
            pending.append(dict(path=path, reason='Installed payload differs from historical output'))
            inputs.pop(path)
            continue
        assert re.fullmatch(r'[0-9A-F]{8}(?:-[0-9A-F]{4}){3}-[0-9A-F]{12}', fields['guid'])
        wanted.add(fields['guid'])
        accepted.append((row, raw, fields, meta, historical))
    bank = defaultdict(list)
    with CurrentNativeApk(cache, source.version) as apk:
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
        for family in ('event', 'switch', 'switchgroup'):
            for obj in apk.objects('defaultpackage_assets_wwise_scriptableobjects_' + family + '.bundle'):
                if obj.type.name == 'MonoBehaviour' and obj.peek_name() in wanted:
                    fields = schemas.read(obj)
                    assert fields['guid'] == obj.peek_name()
                    bank[fields['guid']].append(obj)
        checked = {}

        def verify(obj, path):
            key = obj.assets_file.name.lower(), str(obj.path_id), path
            if key in checked:
                return checked[key]
            raw, installed, meta = local(path)
            native = schemas.read(obj)
            assert installed['guid'] == native['guid']
            assert not native['m_GameObject']['m_PathID']
            native_script = PPtr(**native['m_Script'], assetsfile=obj.assets_file).deref()
            binding = script(installed['m_Script'], native_script)
            expected = {k: v for k, v in native.items() if k not in ('m_Script', 'm_GameObject')}
            body = {k: v for k, v in installed.items() if k not in EDITOR | {'m_Script', 'm_GameObject'}}
            assert expected.keys() == body.keys(), ('Serialized field schema changed', path)
            references = []
            for field, value in expected.items():
                if isinstance(value, dict) and value.keys() == {'m_FileID', 'm_PathID'}:
                    assert field == 'WwiseSwitchGroupReference' and value['m_PathID']
                    target = PPtr(**value, assetsfile=obj.assets_file).deref()
                    target_path = owner(body[field])
                    target_record = verify(target, target_path)
                    references.append(dict(field=field, pointer=body[field], path=target_path,
                                           source=target_record['source'], object_sha256=target_record['object_sha256']))
                else:
                    same_native_fields(value, body[field], (field,))
            record = dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), type='MonoBehaviour',
                source=apk.provenance(obj), cab=obj.assets_file.name, object_sha256=sha(obj.get_raw_data()),
                native_class=binding['native_class'], native_fields=native, script_binding=binding,
                script_source=dict(source=apk.provenance(native_script), object_sha256=sha(native_script.get_raw_data())),
                references=references)
            checked[key] = record
            return record

        for row, raw, installed, meta, historical in accepted:
            choices = bank[installed['guid']]
            if len(choices) != 1:
                pending.append(dict(path=row['path'], reason='Current intrinsic GUID absent or ambiguous'))
                inputs.pop(row['path'])
                continue
            record = verify(choices[0], row['path'])
            outputs.append(dict(record, previous_sha256=sha(raw), historical=historical,
                format='Current complete reference fields and group identity; existing standalone asset bytes, script pointer, local object ID and GUID retained'))
            inputs.pop(row['path'])
    for name in ('scripts/bind_current_wwise_references.py', 'scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/official_unity_schema.py',
                 'scripts/refresh_current_weapon_meshes.py', 'scripts/refresh_current_existing_sprites.py'):
        read(name)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    assert outputs
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, pending=pending, schemas=schemas.records,
        operation='Bind historically installed Wwise reference assets by their unique official intrinsic GUID. Strictly decode and compare every current serialized field, script type and actual switch-group pointer. Preserve existing bytes, metadata and script pointers, including statically inspected DLL type IDs. Same contents and format: no runtime validation or unused resource conversion. Audio banks, media, runtime code and DLL contents retain their separate source scopes.')
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound complete current Wwise reference assets:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
