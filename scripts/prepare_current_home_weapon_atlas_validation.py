"""Stage installed current weapon assets for the changed atlas dependency flow."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from validation_assemblies import stage_runtime_modules


def prepare(project):
    project = project.resolve()
    assert project.parent.parent == ROOT / 'output/validation'
    marker = json.loads((project.parent / '.zjcs-validation.json').read_bytes())
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    proof = json.loads((ROOT / 'assets/reference/home-weapon-parts-source-manifest.json').read_bytes())
    assert proof['manifest'] == current_version()
    for ordinal, (relative, digest) in enumerate(proof['outputs'].items(), 1):
        source = ROOT / relative
        raw = source.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == digest, relative
        target = project / source.relative_to(ROOT / 'unity')
        if not target.is_file() or target.stat().st_size != len(raw) or target.read_bytes() != raw:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        if ordinal % 2048 == 0:
            print('Staged current weapon dependency outputs:', ordinal, flush=True)
    modules = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime',
        ['Zjcs.Offline.NativeSpine', 'Zjcs.Official.HomeFurniture'])
    definition = project / 'Assets/Editor/ConquerorCheck.asmdef'
    assembly = json.loads(definition.read_bytes())
    assembly['references'] = sorted(set(assembly['references']) | modules | {'spine-unity', 'spine-csharp'})
    definition.write_bytes((json.dumps(assembly, indent=2) + '\n').encode())
    shutil.copy2(ROOT / 'scripts/fixtures/current_home_weapon_atlas_render_validation.cs',
                 project / 'Assets/Editor/CurrentHomeWeaponAtlasRenderValidation.cs')
    print('Current weapon atlas dependency flow staged', flush=True)


def record(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and not work.is_junction()
    marker = json.loads((work / '.zjcs-validation.json').read_bytes())
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    path = ROOT / 'assets/reference/home-weapon-parts-source-manifest.json'
    before = path.read_bytes()
    proof = json.loads(before)
    assert proof['manifest'] == current_version()
    result = json.loads((work / 'current-home-weapon-atlas-render-result.json').read_bytes())
    assert result == dict(passed=True, cases=2)
    cases = {}
    for name in ('pWeapon_100_G_007', 'sWeapon_22_015'):
        case = json.loads((work / ('current-atlas-' + name + '-result.json')).read_bytes())
        assert case['passed'] and case['vertices'] > 0 and case['textureRequests'] > 0 and case['visiblePixels'] > 100
        cases[name] = case
    native = json.loads((work / 'home-weapon-native-format-comparison.json').read_bytes())
    assert all(not value['added_fields'] and not value['removed_fields'] and not value['changed_versions']
               for value in native['types'].values())
    text = json.loads((work / 'home-weapon-text-format-preflight.json').read_bytes())
    assert not text['changed'] and not text['unmatched_current_export_paths']
    proof['format_compatibility'] = dict(
        unchanged_prefab_component_schemas=native['types'],
        spine_binary_and_atlas_formats=text,
        same_format_policy='Replace without redundant runtime validation.',
        changed_dependency='Original AppearanceSystem.Runtime.AppearanceAtlasAsset with its explicit local source binding.',
        changed_dependency_validation=dict(passed=True, cases=cases,
            checks=['original proxy and local atlas identity', 'original skeleton skin and real SDK mesh',
                    'requested high-resolution textures and supported shader', 'offscreen rendering',
                    'zero asset and texture handles after destruction']))
    for filename in ('prepare_current_home_weapon_atlas_validation.py',
                     'fixtures/current_home_weapon_atlas_render_validation.cs',
                     'current_home_furniture_install.py'):
        source = ROOT / 'scripts' / filename
        proof['inputs'][source.relative_to(ROOT).as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()
    normalization = json.loads((work / 'home-weapon-runtime-git-identities.json').read_bytes())
    for entry in normalization:
        if not entry['committed']:
            continue
        assert entry['newline_only'], entry
        binding = proof['native_scripts'][entry['type']]
        meta = entry['path'].endswith('.meta')
        raw_source = (ROOT / entry['path']).read_bytes()
        assert hashlib.sha256(raw_source).hexdigest() == binding['meta_sha256' if meta else 'sha256']
        binding['repository_meta_sha256' if meta else 'repository_sha256'] = hashlib.sha256(raw_source.replace(b'\r\n', b'\n')).hexdigest()
    proof['native_script_byte_convention'] = 'Source hashes preserve captured working bytes; repository hashes additionally identify Git-normalized bytes when line endings differ. PackageCache scripts retain their package input identities.'
    temporary = work / 'validated-home-weapon-source-manifest.json'
    temporary.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf8'))
    assert path.read_bytes() == before
    temporary.replace(path)
    print('Recorded current weapon changed-dependency validation:', len(cases), 'cases', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--project', type=Path)
    action.add_argument('--record', type=Path)
    args = parser.parse_args()
    if args.project:
        prepare(args.project)
    else:
        record(args.record)
