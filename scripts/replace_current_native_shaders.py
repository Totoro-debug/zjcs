"""Replace existing native-module shaders from the complete pinned Windows cache."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from bind_current_materials import sha
from current_conversion_state import verify_transition
from official_apk import Apk, ROOT
from official_source import OfficialSource


def program_domains(raw):
    text = raw.decode('utf8').replace('\r\n', '\n')
    blocks = re.findall(r'\b(CGPROGRAM|HLSLPROGRAM)\s*\n(.*?)END(?:CG|HLSL)', text, re.S)
    result = []
    for dialect, body in blocks:
        keywords = tuple(sorted(re.findall(r'(?m)^#pragma multi_compile(?:_local)? __ (\w+)\s*$', body)))
        if not keywords:
            result.append((dialect, (), ()))
            continue
        depth, programs = 0, []
        for directive, expression in re.findall(r'(?m)^\s*#(if|ifdef|ifndef|elif|else|endif)\b([^\r\n]*)', body):
            selects = directive == 'if' and depth == 0 or directive == 'elif' and depth == 1
            if directive == 'else' and depth == 1:
                raise ValueError('Unbounded original shader program selection')
            if directive in ('if', 'ifdef', 'ifndef'):
                depth += 1
            elif directive == 'endif':
                depth -= 1
            if not selects:
                continue
            terms = re.findall(r'(!?)defined\((\w+)\)', expression.strip())
            condition = ' && '.join(negative + 'defined(' + name + ')' for negative, name in terms)
            if condition != expression.strip() or tuple(sorted(name for _, name in terms)) != keywords:
                raise ValueError('Unknown shader program selection syntax')
            programs.append(tuple(sorted(name for negative, name in terms if not negative)))
        if depth or len(programs) != len(set(programs)) or not programs:
            raise ValueError('Invalid original shader program domain')
        result.append((dialect, keywords, tuple(sorted(programs))))
    if not result:
        raise ValueError('Shader needs an explicit native format comparison')
    return result


def replace(destination, work):
    if destination.exists():
        raise FileExistsError(destination)
    if not work.resolve().is_relative_to((ROOT / 'output/validation').resolve()):
        raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True, exist_ok=True)
    selected = OfficialSource()
    cache = selected.prepared_path / 'native-conversion/all-assets/windows-shaders'
    cache_manifest = cache / 'source-manifest.json'
    cache_raw = cache_manifest.read_bytes()
    converted = json.loads(cache_raw)
    inventory_path = cache.parent / 'inventory.json'
    if (converted['manifest'] != selected.version or not converted['completed'] or converted['unresolved']
            or sha(inventory_path.read_bytes()) != converted['inventory_sha256']):
        raise ValueError('Current shader cache is incomplete or changed')
    for digest in [converted['generator_sha256']] + [r['sha256'] for r in converted['conversion_dependencies']]:
        if sha((cache / 'Converters' / (digest + '.py')).read_bytes()) != digest:
            raise ValueError('Retained shader converter changed')
    shaders = {}
    for row in converted['shaders']:
        identity = row['source']
        if not identity['input'].startswith('inputs/DefaultPackage/'):
            continue  # Built-in files require their serialized-file CAB as well.
        key = identity['input'].removeprefix('inputs/DefaultPackage/'), str(identity['path_id'])
        if key in shaders:
            raise ValueError('Ambiguous current shader object')
        shaders[key] = row
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode('utf8').split('\0'))
    inputs = {cache_manifest.relative_to(ROOT).as_posix(): sha(cache_raw),
              inventory_path.relative_to(ROOT).as_posix(): converted['inventory_sha256']}
    plans, pending, bundles, visited = [], [], {}, set()
    with Apk.current() as apk:
        for receipt in sorted((ROOT / 'assets/reference').rglob('*source-manifest.json')):
            receipt_raw = receipt.read_bytes()
            document = json.loads(receipt_raw)
            objects = document.get('objects', document.get('resources', {}))
            installed = document.get('installed_output_sha256', document.get('installed', {}))
            if not isinstance(objects, dict) or not isinstance(installed, dict):
                continue
            for row in objects.values():
                if not isinstance(row, dict) or row.get('type') != 'Shader' or not row.get('output'):
                    continue
                matches = [p for p in installed if p.endswith('/' + row['output']) and (ROOT / p).is_file()]
                if not matches:
                    continue
                if len(matches) != 1:
                    raise ValueError('Resolve installed shader ownership: ' + row['output'])
                name = matches[0]
                if name in visited:
                    continue
                try:
                    if name in dirty or name + '.meta' in dirty:
                        raise ValueError('Concurrent shader modifications')
                    path = ROOT / name
                    old, meta = path.read_bytes(), Path(str(path) + '.meta').read_bytes()
                    if sha(old) != installed[name]:
                        verify_transition(name, installed[name], sha(old))
                    if sha(meta) != installed[name + '.meta']:
                        raise ValueError('Installed shader metadata changed')
                    source = row['source']
                    bundle = source['bundle']
                    current = shaders.get((bundle, str(source['path_id'])))
                    if current is None:
                        raise ValueError('Recover current shader source identity')
                    payload = (cache / current['path']).read_bytes()
                    if sha(payload) != current['sha256'] or current['generator_sha256'] != converted['generator_sha256']:
                        raise ValueError('Current converted shader payload changed')
                    for program in current['programs']:
                        if sha((cache / program['path']).read_bytes()) != program['sha256']:
                            raise ValueError('Original GPU program changed')
                    if program_domains(old) != program_domains(payload):
                        raise ValueError('Update shader keyword/program configuration with this replacement')
                    old_name = re.search(rb'\bShader\s+("[^"\r\n]+")\s*\{', old)
                    new_name = re.search(rb'\bShader\s+("[^"\r\n]+")\s*\{', payload)
                    if not old_name or not new_name or old_name[1] != new_name[1]:
                        raise ValueError('Preserve or explicitly remap shader load name')
                    if bundle not in bundles:
                        bundles[bundle] = {str(o.path_id): o for o in apk.objects(bundle)}
                    obj = bundles[bundle][str(source['path_id'])]
                    if obj.type.name != 'Shader' or sha(obj.get_raw_data()) != current['source']['object_sha256']:
                        raise ValueError('Converted shader differs from selected current object')
                    if b'\r\n' in old:
                        payload = payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
                    target = work / 'staged' / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(payload)
                    inputs[receipt.relative_to(ROOT).as_posix()] = sha(receipt_raw)
                    plans.append(dict(path=name, previous_sha256=sha(old), sha256=sha(payload),
                                      meta_sha256=sha(meta), source=apk.provenance(obj),
                                      original_sha256=current['source']['object_sha256'],
                                      converted_path=(cache / current['path']).relative_to(ROOT).as_posix(),
                                      converted_sha256=current['sha256'], programs=current['programs']))
                    visited.add(name)
                except (ValueError, KeyError, FileNotFoundError) as error:
                    pending.append(dict(path=name, receipt=receipt.relative_to(ROOT).as_posix(), reason=str(error)))
    for name, expected in inputs.items():
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Shader source receipt changed while staging: ' + name)
    for row in plans:
        path = ROOT / row['path']
        if sha(path.read_bytes()) != row['previous_sha256'] or sha(Path(str(path) + '.meta').read_bytes()) != row['meta_sha256']:
            raise ValueError('Shader changed while staging: ' + row['path'])
    for row in plans:
        if row['previous_sha256'] != row['sha256']:
            payload = (work / 'staged' / row['path']).read_bytes()
            if sha(payload) != row['sha256']:
                raise ValueError('Staged shader changed')
            path = ROOT / row['path']
            temporary = path.with_name(path.name + '.current.tmp')
            temporary.write_bytes(payload)
            temporary.replace(path)
    proof = dict(manifest=selected.version, apk_sha256=selected.apk_sha256,
                 generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=plans, pending=pending,
                 replacement_policy='Existing native-module Windows shader assets only. Preserve installed metadata GUIDs, shader names, HLSL container dialect and complete keyword/program domains. Payloads use the complete current Windows shader cache and pinned original Shader objects/GPU programs. Same-format direct replacement without runtime validation; changed program domains are separately pending configuration updates.')
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Installed current shaders:', len(plans), 'changed:', sum(r['previous_sha256'] != r['sha256'] for r in plans), 'pending:', len(pending))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--activate', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    replace(args.activate, args.work)
