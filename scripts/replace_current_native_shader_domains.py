"""Replace retained shader domains together with their exact program filter counts."""
import json
from pathlib import Path
import re

from bind_current_materials import sha
from official_apk import Apk, ROOT
from official_source import OfficialSource
from replace_current_native_shaders import program_domains


FILTER = 'unity/Assets/Game/Editor/OfficialSparseShaderVariants.cs'


def update_filter(raw, plans):
    text = raw.decode('utf8')
    delta, home_delta, theme_delta = 0, 0, 0
    for row in plans:
        path = row['path'].removeprefix('unity/')
        before, after = row['previous_programs_per_pass'], row['programs_per_pass']
        old = '["' + path + '"] = ' + str(before) + ','
        new = '["' + path + '"] = ' + str(after) + ','
        if text.count(old) != 1:
            raise ValueError('Shader program filter entry changed: ' + path)
        text = text.replace(old, new)
        stages = row['pass_count'] * (after - before) * 2
        delta += stages
        if path.startswith('Assets/Official/Home/'):
            home_delta += stages
        if path.startswith('Assets/Official/Combat/ThemeUI/'):
            theme_delta += stages
    def increase(pattern, amount):
        nonlocal text
        text, count = re.subn(pattern, lambda m: m[1] + str(int(m[2]) + amount) + m[3], text, flags=re.S)
        if count != 1:
            raise ValueError('Shader stage total configuration changed: ' + pattern)
    increase(r'(if \(stages != )(\d+)(\) throw new BuildFailedException\("Original shader stage domain changed)', delta)
    increase(r'(public static void Validate\(\) => ValidatePrograms\(originalPrograms, )(\d+)(\);)', delta)
    for method, amount in [('ValidateHomeFurnitureShaders', home_delta), ('ValidateBattleThemeUi', theme_delta)]:
        if amount:
            increase(r'(public static void ' + method + r'\(\).*?\.ToDictionary\(row => row.Key, row => row.Value\), )(\d+)([,\)])', amount)
    return text.encode('utf8')


def replace(work):
    destination = ROOT / 'assets/reference/current-native-shader-domains-source-manifest.json'
    if destination.exists():
        raise FileExistsError(destination)
    work.mkdir(parents=True, exist_ok=True)
    previous_path = ROOT / 'assets/reference/current-installed-native-shaders-source-manifest.json'
    previous_raw = previous_path.read_bytes()
    previous = json.loads(previous_raw)
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion/all-assets/windows-shaders'
    cache_path = cache / 'source-manifest.json'
    cache_raw = cache_path.read_bytes()
    converted = json.loads(cache_raw)
    if converted['manifest'] != source.version or not converted['completed'] or converted['unresolved']:
        raise ValueError('Current shader conversion is incomplete')
    mapping = {(r['source']['input'].removeprefix('inputs/DefaultPackage/'), r['source']['path_id']): r
               for r in converted['shaders'] if r['source']['input'].startswith('inputs/DefaultPackage/')}
    targets = {}
    for row in previous['pending']:
        if row['reason'] == 'Update shader keyword/program configuration with this replacement':
            targets.setdefault(row['path'], row['receipt'])
    if len(targets) != 4:
        raise ValueError('Resolve the retained native shader-domain scope')
    inputs = {previous_path.relative_to(ROOT).as_posix(): sha(previous_raw),
              cache_path.relative_to(ROOT).as_posix(): sha(cache_raw),
              'scripts/replace_current_native_shaders.py': sha((ROOT / 'scripts/replace_current_native_shaders.py').read_bytes())}
    plans, bundles = [], {}
    filter_path = ROOT / FILTER
    filter_before = filter_path.read_bytes()
    (work / 'filter-before.cs').write_bytes(filter_before)
    with Apk.current() as apk:
        for name, receipt_name in targets.items():
            receipt_raw = (ROOT / receipt_name).read_bytes()
            receipt = json.loads(receipt_raw)
            installed = receipt.get('installed_output_sha256', receipt.get('installed', {}))
            objects = receipt.get('objects', receipt.get('resources', {}))
            record, = [r for r in objects.values() if r.get('type') == 'Shader' and r.get('output') and name.endswith('/' + r['output'])]
            old = (ROOT / name).read_bytes()
            meta = (ROOT / (name + '.meta')).read_bytes()
            if sha(old) != installed[name] or sha(meta) != installed[name + '.meta']:
                raise ValueError('Retained shader changed: ' + name)
            identity = record['source']
            current = mapping[identity['bundle'], str(identity['path_id'])]
            payload = (cache / current['path']).read_bytes()
            if sha(payload) != current['sha256']:
                raise ValueError('Converted shader changed')
            for program in current['programs']:
                if sha((cache / program['path']).read_bytes()) != program['sha256']:
                    raise ValueError('Current original GPU program changed')
            before, after = program_domains(old), program_domains(payload)
            if len(before) != len(after) or any(a[0] != b[0] for a, b in zip(before, after)):
                raise ValueError('Shader HLSL container format changed; validation required')
            old_counts, new_counts = {len(p[2]) for p in before}, {len(p[2]) for p in after}
            if len(old_counts) != 1 or len(new_counts) != 1 or any(not p[1] for p in after):
                raise ValueError('Shared program filter requires separate pass domains')
            if re.search(rb'\bShader\s+("[^"\r\n]+")\s*\{', old)[1] != re.search(rb'\bShader\s+("[^"\r\n]+")\s*\{', payload)[1]:
                raise ValueError('Shader load identity changed')
            bundle = identity['bundle']
            if bundle not in bundles:
                bundles[bundle] = {str(o.path_id): o for o in apk.objects(bundle)}
            obj = bundles[bundle][identity['path_id']]
            if obj.type.name != 'Shader' or sha(obj.get_raw_data()) != current['source']['object_sha256']:
                raise ValueError('Current shader conversion object identity differs')
            if b'\r\n' in old:
                payload = payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            staged = work / 'staged' / name
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(payload)
            inputs[receipt_name] = sha(receipt_raw)
            plans.append(dict(path=name, previous_sha256=sha(old), sha256=sha(payload), meta_sha256=sha(meta),
                              source=apk.provenance(obj), original_sha256=current['source']['object_sha256'],
                              converted_sha256=current['sha256'], converted_path=(cache / current['path']).relative_to(ROOT).as_posix(),
                              previous_programs_per_pass=next(iter(old_counts)), programs_per_pass=next(iter(new_counts)), pass_count=len(after)))
    filter_after = update_filter(filter_before, plans)
    for name, expected in inputs.items():
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Shader domain input changed: ' + name)
    if filter_path.read_bytes() != filter_before:
        raise ValueError('Shared shader filter changed concurrently')
    for row in plans:
        if sha((ROOT / row['path']).read_bytes()) != row['previous_sha256'] or sha((ROOT / (row['path'] + '.meta')).read_bytes()) != row['meta_sha256']:
            raise ValueError('Shader changed while preparing program domains')
    for row in plans:
        path = ROOT / row['path']
        payload = (work / 'staged' / row['path']).read_bytes()
        if sha(payload) != row['sha256']:
            raise ValueError('Staged shader changed')
        temporary = path.with_name(path.name + '.current.tmp')
        temporary.write_bytes(payload)
        temporary.replace(path)
    filter_path.write_bytes(filter_after)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
                 generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=plans,
                 program_filter=dict(path=FILTER, changed_entries={r['path'].removeprefix('unity/'):r['programs_per_pass'] for r in plans},
                                     gpu_stage_delta=sum(r['pass_count']*(r['programs_per_pass']-r['previous_programs_per_pass'])*2 for r in plans)),
                 replacement_policy='Existing same-format native Windows shader assets; preserve names and metadata, install all current official GPU program combinations and synchronously update exact shared filter counts and affected stage totals. Other sessions\' shader-filter edits are retained. No runtime validation is required for matching shader container formats.')
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Replaced shader domains:', len(plans), 'stage adjustment:', proof['program_filter']['gpu_stage_delta'])


if __name__ == '__main__':
    replace(ROOT / 'output/validation/native-shader-domains-f5497bd7b14a46d5b1c48cdb25df6f2b')
