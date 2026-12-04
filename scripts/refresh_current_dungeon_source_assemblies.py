"""Refresh only installed, import-disabled dungeon serialization assemblies."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import struct
import subprocess
import yaml
from Crypto.Hash import MD4

from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_battle_bgm_assets import sha, encode


HISTORY = 'assets/reference/dungeon-ui/884_156692/source-manifest.json'
PREFIX = 'unity/Assets/Official/Dungeons/884_156692/Plugins/'
RECEIPT = 'assets/reference/dungeon-ui/current-source-assemblies-source-manifest.json'
REFERENCES = 'assets/reference/current-wwise-reference-assets-source-manifest.json'


def managed_format(raw):
    """Read the PE/CLI envelope without loading or executing the assembly."""
    assert raw[:2] == b'MZ'
    pe, = struct.unpack_from('<I', raw, 60)
    assert raw[pe:pe + 4] == b'PE\0\0'
    machine, sections = struct.unpack_from('<HH', raw, pe + 4)
    optional_size, characteristics = struct.unpack_from('<HH', raw, pe + 20)
    optional = pe + 24
    magic, = struct.unpack_from('<H', raw, optional)
    assert magic in (0x10b, 0x20b) and characteristics & 0x2000
    directory = optional + (96 if magic == 0x10b else 112)

    def offset(rva):
        for i in range(sections):
            start = optional + optional_size + 40 * i
            virtual_size, address, raw_size, raw_start = struct.unpack_from('<IIII', raw, start + 8)
            if address <= rva < address + max(virtual_size, raw_size):
                result = raw_start + rva - address
                assert 0 <= result < len(raw)
                return result
        raise ValueError('Managed image RVA is outside its sections')

    cli_rva, cli_size = struct.unpack_from('<II', raw, directory + 14 * 8)
    assert cli_size >= 72
    cli = offset(cli_rva)
    size, major, minor, metadata_rva, metadata_size, flags = struct.unpack_from('<IHHIII', raw, cli)
    assert size == 72 and metadata_size
    metadata = offset(metadata_rva)
    assert raw[metadata:metadata + 4] == b'BSJB'
    metadata_major, metadata_minor = struct.unpack_from('<HH', raw, metadata + 4)
    length, = struct.unpack_from('<I', raw, metadata + 12)
    runtime = raw[metadata + 16:metadata + 16 + length].rstrip(b'\0').decode('ascii')
    return dict(machine=machine, pe_magic=magic, cli_version=[major, minor], cli_flags=flags,
        metadata_version=[metadata_major, metadata_minor], runtime_version=runtime)


def reference_bindings(work, read, outputs, source):
    raw = read(REFERENCES)
    references = json.loads(raw)
    assert references['manifest'] == source.version and references['apk_sha256'] == source.apk_sha256
    selected = {r['path']: r for r in outputs}
    declarations, affected = {}, []
    for index, row in enumerate(references['outputs']):
        binding = row.get('script_binding', {})
        if binding.get('path') not in selected:
            continue
        target = selected[binding['path']]
        assert binding['sha256'] == references['inputs'][binding['path']] == target['previous_sha256']
        assert binding['native_class'] == 'WwiseEventReference' and not binding['native_namespace']
        assert target['original_filename'] == binding['native_assembly'] + '.dll'
        expected_id, = struct.unpack('<i', MD4.new(('s\0\0\0' + binding['native_class']).encode()).digest()[:4])
        assert binding['pointer']['fileID'] == expected_id
        for name, previous in binding['declarations'].items():
            if name not in declarations:
                dotnet, ilspy = '.tools/dotnet/dotnet.exe', '.tools/ilspycmd/tools/net10.0/any/ilspycmd.dll'
                read(dotnet)
                read(ilspy)
                result = subprocess.run([str(ROOT / dotnet), str(ROOT / ilspy), '-t', name, str(ROOT / target['native']['path'])],
                    capture_output=True, text=True, encoding='utf-8', check=True,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                text = result.stdout
                assert re.search(r'\bclass\s+' + re.escape(name) + r'\s*:\s*' + re.escape(previous['base']) + r'\b', text)
                fields = [dict(type=t, name=n) for t, n in re.findall(r'^\s*(?:public|private|protected)\s+(\w+)\s+(\w+)\s*;', text, re.M)]
                assert fields == previous['fields'], ('Shared script fields changed; validate separately', name)
                declarations[name] = dict(base=previous['base'], fields=fields, decompiled_sha256=sha(text.encode()))
                (work / (name + '.cs')).write_text(text, encoding='utf8')
            binding['declarations'][name] = deepcopy(declarations[name])
        binding['sha256'] = target['sha256']
        binding['source_receipt'] = RECEIPT
        affected.append(index)
    assert len(affected) == 21
    for path in {references['outputs'][i]['script_binding']['path'] for i in affected}:
        references['inputs'][path] = selected[path]['sha256']
    payload = (json.dumps(references, ensure_ascii=False, indent=2) + '\n').encode()
    if b'\r\n' in raw:
        payload = payload.replace(b'\n', b'\r\n')
    target = work / 'staged' / REFERENCES
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return [dict(installed_path=REFERENCES, previous_sha256=sha(raw), installed_sha256=sha(payload),
        output_indices=affected, scope='Shared DLL script hashes, statically recovered declarations and matching input identity only; resource payloads and other Wwise source records retained')]


def prepare(work):
    assert work.is_dir() and work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent source assembly edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    assert json.loads(read('official-source.json'))['active'] == source.version == '911_156995'
    history = json.loads(read(HISTORY))
    cache = source.prepared_path / 'native-conversion'
    export_path = (cache / 'native-export-source-manifest.json').relative_to(ROOT).as_posix()
    export = json.loads(read(export_path))
    assert export['manifest'] == source.version
    assert export['settings']['ScriptExportMode'] == 'DllExportWithoutRenaming'
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code_raw = read(code_path)
    code = json.loads(code_raw)
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    union_path = (cache / 'source-manifest.json').relative_to(ROOT).as_posix()
    union_raw = read(union_path)
    union = json.loads(union_raw)
    assert sha(union_raw) == export['input_manifest_sha256']
    assert union['manifest'] == source.version and union['apk_sha256'] == source.apk_sha256
    metadata_path = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata_path)) == code['metadata_sha256']
    checked = {r['path']: r['sha256'] for r in export['outputs']}
    selected = [r for r in history['outputs'] if r['path'].startswith(PREFIX) and r['path'].endswith('.dll')]
    assert len(selected) == 11
    outputs = []
    for row in selected:
        path = row['path']
        raw, meta = read(path), read(path + '.meta')
        assert sha(raw) == row['sha256']
        assert sha(meta) == row['meta_sha256']
        # .meta uses ordinary YAML rather than Unity's document tags.
        plugin = yaml.safe_load(meta)['PluginImporter']
        assert plugin['platformData'] and all(p['second']['enabled'] == 0 for p in plugin['platformData'])
        assert plugin['isPreloaded'] == 0
        relative = 'ExportedProject/Assets/' + row['source']
        native_path = (cache / export['export_directory'] / relative).relative_to(ROOT).as_posix()
        payload = read(native_path)
        assert sha(payload) == checked[relative]
        filename = Path(row['source']).name
        descriptor_path = (cache / 'inputs/Managed' / filename).relative_to(ROOT).as_posix()
        descriptor_raw = read(descriptor_path)
        if filename in code['assemblies']:
            digest = code['assemblies'][filename]['decoded_sha256']
            role = 'current decoded hot-update assembly'
            assert sha(descriptor_raw) == digest
        else:
            descriptor, = [r for r in export['type_dependencies'] if r['output'] == 'inputs/Managed/' + filename]
            digest, role = descriptor['sha256'], descriptor['role']
            assert sha(descriptor_raw) == digest
            original = (source.prepared_path / 'official-code/aot-metadata/DummyDll' / filename).relative_to(ROOT).as_posix()
            assert read(original) == descriptor_raw
        old_format, new_format = managed_format(raw), managed_format(payload)
        assert old_format == new_format, ('Managed assembly format changed; validate separately', path, old_format, new_format)
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        inputs.pop(path)
        outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta),
            native=dict(path=native_path, sha256=sha(payload)), descriptor=dict(path=descriptor_path, sha256=digest, role=role),
            format=new_format, original_filename=Path(row['source']).name,
            operation='Direct replacement of the existing disabled serialization assembly from its authenticated current native export; filename, GUID and import configuration retained'))
    consumers = reference_bindings(work, read, outputs, source)
    inputs.pop(REFERENCES)
    inputs['scripts/refresh_current_dungeon_source_assemblies.py'] = sha(Path(__file__).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs, partial_consumers=consumers,
        native_export=dict(path=export_path, completed=export['completed'],
            prior_code_manifest_sha256=export['code_manifest_sha256'], current_code_manifest_sha256=sha(code_raw),
            scope='Only the individually authenticated existing DLL outputs and their selected current managed inputs; no equivalence claim for other code-manifest entries or unrelated native export failures'),
        operation='Replace only the eleven installed ApkSource DLL resources with their current native serialization exports. Preserve PE/CLI formats, local filenames, GUIDs and disabled PluginImporter platforms. No runtime assemblies are enabled, no unused DLL is installed, and same-format replacements require no runtime validation.')
    (work / 'source-assembly-plan.json').write_bytes(encode(plan))
    print('Staged current dungeon source assemblies:', len(outputs), 'changed:', sum(r['sha256'] != r['previous_sha256'] for r in outputs), flush=True)


def install(work):
    assert not (ROOT / RECEIPT).exists()
    raw = (work / 'source-assembly-plan.json').read_bytes()
    plan = json.loads(raw)
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in plan['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((work / 'staged' / row['path']).read_bytes()) == row['sha256']
    for row in plan['partial_consumers']:
        assert sha((ROOT / row['installed_path']).read_bytes()) == row['previous_sha256']
        assert sha((work / 'staged' / row['installed_path']).read_bytes()) == row['installed_sha256']
    for row in plan['outputs']:
        if row['previous_sha256'] != row['sha256']:
            (ROOT / row['path']).write_bytes((work / 'staged' / row['path']).read_bytes())
    for row in plan['partial_consumers']:
        (ROOT / row['installed_path']).write_bytes((work / 'staged' / row['installed_path']).read_bytes())
    (ROOT / RECEIPT).write_bytes(raw)
    print('Installed current dungeon source assemblies:', len(plan['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    assert args.work.is_dir() and args.work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    install(args.work) if args.install else prepare(args.work)
