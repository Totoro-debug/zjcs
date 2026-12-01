"""Synchronize the shared sparse-shader filter with its installed exact domains."""
import json
import re
from pathlib import Path

from bind_current_materials import sha
from official_apk import ROOT
from replace_current_native_shaders import program_domains


FILTER = 'unity/Assets/Game/Editor/OfficialSparseShaderVariants.cs'


def synchronize(raw):
    text = raw.decode('utf8')
    records, stages, home, theme = [], 0, 0, 0
    entries = re.findall(r'\["([^"\r\n]+\.shader)"\] = (\d+),', text)
    if len(entries) != len({name for name, _ in entries}):
        raise ValueError('Duplicate shader program filter entry')
    for name, old in entries:
        payload = (ROOT / 'unity' / name).read_bytes()
        domains = program_domains(payload)
        counts = {len(domain[2]) for domain in domains}
        if len(counts) != 1 or any(not domain[1] for domain in domains):
            raise ValueError('Shared shader filter requires explicit per-pass domains: ' + name)
        count = next(iter(counts))
        before = '["' + name + '"] = ' + old + ','
        after = '["' + name + '"] = ' + str(count) + ','
        if text.count(before) != 1:
            raise ValueError('Shared shader entry changed: ' + name)
        text = text.replace(before, after)
        current = len(domains) * count * 2
        stages += current
        home += current if name.startswith('Assets/Official/Home/') else 0
        theme += current if name.startswith('Assets/Official/Combat/ThemeUI/') else 0
        records.append(dict(path='unity/' + name, sha256=sha(payload), passes=len(domains),
                            programs_per_pass=count,
                            program_domains_sha256=sha(json.dumps(domains, sort_keys=True).encode('utf8'))))
    def replace_count(pattern, count):
        nonlocal text
        text, replaced = re.subn(pattern, lambda m: m[1] + str(count) + m[3], text, flags=re.S)
        if replaced != 1:
            raise ValueError('Shader program total selector changed: ' + pattern)
    replace_count(r'(if \(stages != )(\d+)(\) throw new BuildFailedException\("Original shader stage domain changed)', stages)
    replace_count(r'(public static void Validate\(\) => ValidatePrograms\(originalPrograms, )(\d+)(\);)', stages)
    for method, total in [('ValidateHomeFurnitureShaders', home), ('ValidateBattleThemeUi', theme)]:
        replace_count(r'(public static void ' + method + r'\(\).*?\.ToDictionary\(row => row.Key, row => row.Value\), )(\d+)([,\)])', total)
    return text.encode('utf8'), dict(path=FILTER, gpu_stages=stages, home_gpu_stages=home,
                                    theme_ui_gpu_stages=theme, shader_payloads=records)


def apply(index_source, work):
    destination = ROOT / 'assets/reference/current-shader-program-filter-source-manifest.json'
    if destination.exists():
        raise FileExistsError(destination)
    if not work.resolve().is_relative_to((ROOT / 'output/validation').resolve()):
        raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True, exist_ok=True)
    path = ROOT / FILTER
    before = path.read_bytes()
    index_raw = index_source.read_bytes()
    installed, _ = synchronize(before)
    staged, config = synchronize(index_raw)
    for row in config['shader_payloads']:
        if sha((ROOT / row['path']).read_bytes()) != row['sha256']:
            raise ValueError('Shader domain changed during synchronization: ' + row['path'])
    if path.read_bytes() != before:
        raise ValueError('Shared shader filter changed concurrently')
    (work / 'filter-before-sync.cs').write_bytes(before)
    (work / 'filter-index.cs').write_bytes(staged)
    path.write_bytes(installed)
    proof = dict(generator_sha256=sha(Path(__file__).read_bytes()),
                 domain_reader=dict(path='scripts/replace_current_native_shaders.py',
                                    sha256=sha((ROOT / 'scripts/replace_current_native_shaders.py').read_bytes())),
                 configuration=config, committed_configuration_sha256=sha(staged),
                 policy='Program counts and GPU stage totals are derived from the exact installed shader branches. The recorded committed view excludes other sessions\' unstaged additions; those edits remain in the working file with independently derived totals. This configuration synchronization does not claim migration of unrelated shader payloads.')
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Synchronized shader filter:', len(config['shader_payloads']), 'assets;', config['gpu_stages'], 'stages')
