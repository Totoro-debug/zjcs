"""Prepare a dependency-limited Unity project from the owned source snapshot."""
import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

from official_apk import ROOT
from prepare_current_884_home_currency_validation import CATALOG, FIXTURE
from prepare_home_currency_windows_validation import stage_fixture

ASSEMBLIES = (
    'Zjcs.Official.HomeCurrencyWindowsUI', 'Zjcs.Official.WorldUI', 'Zjcs.Official.World.NativeLabelUI',
    'Zjcs.Official.ProfessionUI', 'Zjcs.Offline.HomeHudUI', 'Zjcs.Offline.PartnersUI',
    'Zjcs.Offline.ProfessionUI', 'Zjcs.Official.HomeCountControlsUI', 'Zjcs.Offline.HomeCurrencyUI',
    'Zjcs.Offline.HomeUI', 'Zjcs.Official.HomeScreenUI', 'Zjcs.Official.HomeHudUI',
    'Zjcs.Presentation.World', 'Zjcs.Offline.CharacterCreation', 'Zjcs.Offline.Progression',
    'Zjcs.Offline.State', 'Zjcs.Official.HomeCurrencyUI', 'Zjcs.Official.Partners',
    'Zjcs.Official.HomeConditions', 'Zjcs.Official.HomeCurrencyActionsUI')
SEEDS = (
    'Assets/Game/Resources/Home/OfflineHomeHudAssets.asset',
    'Assets/Game/Resources/Home/OfficialHomeTopBarAssetCatalog.asset',
    'Assets/Game/Resources/Home/OfficialCurrentHomeRuleAssetCatalog.asset',
    'Assets/Game/Resources/Partners/OfficialPartnerAssetCatalog.asset',
    'Assets/Game/Resources/Partners/OfficialPartnerFriendshipWindowAssetCatalog.asset',
    'Assets/Game/Resources/Partners/OfficialPartnerConfirmAssetCatalog.asset',
    'Assets/Game/Resources/CharacterCreation/OfficialCharacterCreationAssetCatalog.asset',
    'Assets/Game/Resources/Character/OfficialCharacterAssetCatalog.asset',
    'Assets/Game/Resources/Combat/passive-property-packs.json',
    'Assets/Game/Resources/Home/item-auto-increase.json',
    'Assets/Game/Resources/Map14/world-alone-preparation.json',
    'Assets/Game/Resources/Map16/world-alone-configuration.json',
    'Assets/Game/Resources/Treasure/treasure-task-data.json',
    'Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-rules.json',
    'Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-texts.json',
)
GUID = re.compile(rb'guid:\s*([0-9a-f]{32})')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def walk_guids(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key == 'guid' and isinstance(item, str) and re.fullmatch('[0-9a-f]{32}', item):
                yield item
            yield from walk_guids(item)
    elif isinstance(value, list):
        for item in value:
            yield from walk_guids(item)


def prepare(work, snapshot):
    work, snapshot = work.resolve(), snapshot.resolve()
    root = (ROOT / 'output/validation').resolve()
    assert work.parent == snapshot.parent == root and work != snapshot
    for directory in (work, snapshot):
        marker = json.loads((directory / '.zjcs-validation.json').read_text('utf-8-sig'))
        assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    source = snapshot / 'source/unity'
    assert (snapshot / 'committed-source-snapshot.json').exists()
    plan_path, overlay_path = work / 'home-currency-plan.json', work / 'home-currency-code-overlay.json'
    plan, overlay = (json.loads(path.read_bytes()) for path in (plan_path, overlay_path))
    assert sha(plan_path) == overlay['plan_sha256'] and plan['validation_required'] and not plan['installed']
    for path, digest in plan['inputs'].items():
        assert sha(ROOT / path) == digest, path
    for path, record in overlay['outputs'].items():
        assert sha(ROOT / path) == record['before'] and sha(work / 'candidate-code' / path) == record['sha256'], path
    proof = json.loads((ROOT / 'assets/reference/home-currency-windows-native-source-manifest.json').read_bytes())
    project = work / 'focused-unity'
    assert not project.exists()
    guid_map = {}
    with (work / 'snapshot-guid-index.txt').open(encoding='utf8') as stream:
        for line in stream:
            path, guid = line.rstrip('\n\r').rsplit(':guid: ', 1)
            assert guid not in guid_map
            guid_map[guid] = path[:-5].replace('\\', '/')
    asm_paths = subprocess.check_output(['rg', '--files', '--no-ignore', 'Assets', '-g', '*.asmdef'], cwd=source).decode().splitlines()
    assemblies, directories = {}, set()
    for path in asm_paths:
        path = path.replace('\\', '/')
        record = json.loads((source / path).read_text('utf-8-sig'))
        assert record['name'] not in assemblies, record['name']
        assemblies[record['name']] = (path, record)
        directories.add(str(Path(path).parent).replace('\\', '/'))
    selected, pending, outside = set(), list(ASSEMBLIES), set()
    while pending:
        name = pending.pop()
        if name in selected or name in outside:
            continue
        if name not in assemblies:
            outside.add(name)
            continue
        selected.add(name)
        pending.extend(assemblies[name][1].get('references', []))
    assert not any(n.startswith('Zjcs.') for n in outside), sorted(outside)
    paths = set(SEEDS)
    for item in (source / 'Assets/TextMesh Pro/Resources').rglob('*'):
        if item.is_file() and not item.name.endswith('.meta'):
            paths.add(item.relative_to(source).as_posix())
    passive_index = json.loads((source / 'Assets/Game/Resources/Combat/passive-property-packs.json').read_bytes())
    for resource in passive_index['resources']:
        for suffix in ('', '-source-manifest'):
            paths.add('Assets/Game/Resources/' + resource + suffix + '.json')
    for name in selected:
        path, _ = assemblies[name]
        paths.add(path)
        base = source / Path(path).parent
        for script in base.rglob('*.cs'):
            parent = script.parent
            while parent != base and str(parent.relative_to(source)).replace('\\', '/') not in directories:
                parent = parent.parent
            if parent == base:
                paths.add(script.relative_to(source).as_posix())
    # Unity also attaches source directories through .asmref, including the
    # offline combat implementation used by the selected official assembly.
    asmref_paths = subprocess.check_output(['rg', '--files', '--no-ignore', 'Assets', '-g', '*.asmref'], cwd=source).decode().splitlines()
    for raw_path in asmref_paths:
        path = raw_path.replace('\\', '/')
        reference = json.loads((source / path).read_text('utf-8-sig'))['reference']
        assert reference.startswith('GUID:') and reference[5:] in guid_map, path
        assembly_path = guid_map[reference[5:]]
        assembly_name = json.loads((source / assembly_path).read_text('utf-8-sig'))['name']
        if assembly_name not in selected:
            continue
        paths.add(path)
        base = (source / path).parent
        for script in base.rglob('*.cs'):
            paths.add(script.relative_to(source).as_posix())
    # Explicitly include existing plug-ins; their import settings constrain the platform.
    for path in subprocess.check_output(['rg', '--files', '--no-ignore', 'Assets', '-g', '*.dll'], cwd=source).decode().splitlines():
        paths.add(path.replace('\\', '/'))
    # Shader includes are textual paths rather than serialized GUID references.
    for path in subprocess.check_output(['rg', '--files', '--no-ignore', 'Assets', '-g', '*.cginc',
        '-g', '*.hlsl', '-g', '*.glslinc'], cwd=source).decode().splitlines():
        paths.add(path.replace('\\', '/'))
    queue = deque(paths)
    for guid in walk_guids(proof):
        if guid in guid_map:
            queue.append(guid_map[guid])
    missing, visited = set(), set()
    while queue:
        relative = queue.popleft().replace('\\', '/')
        if relative in visited:
            continue
        visited.add(relative)
        path = source / relative
        if not path.is_file():
            missing.add(relative)
            continue
        # The selected C# assemblies provide scripts; skip unrelated MonoBehaviours.
        if relative.endswith('.cs') and relative not in paths:
            continue
        paths.add(relative)
        raw = path.read_bytes()
        for match in GUID.finditer(raw):
            guid = match.group(1).decode()
            if guid in guid_map:
                queue.append(guid_map[guid])
    assert not missing, sorted(missing)[:10]
    (project / 'Assets').mkdir(parents=True)
    shutil.copytree(source / 'Packages', project / 'Packages')
    (project / 'ProjectSettings').mkdir()
    shutil.copy2(source / 'ProjectSettings/ProjectVersion.txt', project / 'ProjectSettings/ProjectVersion.txt')
    for relative in sorted(paths):
        path = source / relative
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        meta = Path(str(path) + '.meta')
        if meta.is_file():
            shutil.copy2(meta, Path(str(target) + '.meta'))
    # Overlay precisely the adapter and already installed currency selection.
    target_catalog = project / Path(CATALOG).relative_to('unity')
    assert sha(target_catalog) == overlay['outputs'][CATALOG]['before']
    shutil.copy2(work / 'candidate-code' / CATALOG, target_catalog)
    target_rules = project / Path(plan['output']['path']).relative_to('unity')
    assert sha(target_rules) == plan['output']['previous_sha256']
    shutil.copy2(ROOT / plan['staged']['path'], target_rules)
    proof_path = work / 'home-currency-windows-native-source-manifest.json'
    assert not proof_path.exists()
    shutil.copy2(ROOT / 'assets/reference/home-currency-windows-native-source-manifest.json', proof_path)
    stage_fixture(work, project)
    fixture = project / 'Assets/HomeCurrencyWindowsNativeValidation/HomeCurrencyWindowsNativeValidation.cs'
    staged_fixture = fixture.read_text('utf8')
    original_fixture = (ROOT / FIXTURE).read_text('utf8')
    candidate_fixture = (work / 'candidate-code' / FIXTURE).read_text('utf8')
    # Derive the standard fixture substitutions from the existing staging helper.
    for placeholder, value in (
        ('@QUICK_BUY_PREFAB@', 'Assets/Official/Home/UI/CurrencyWindows/ShopQuickBuyDialog.prefab'),
        ('@PAY_CHANGE_PREFAB@', 'Assets/Official/Home/UI/CurrencyWindows/PayMoneyChangeDialog.prefab'),
        ('@TEXT_PATH@', 'Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-texts.json'),
        ('@RULES_PATH@', 'Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-rules.json'),
        ('@SOUND_GUID@', next(iter(proof['audio'].values()))['pointer']['guid']),
        ('@SOUND_ID@', str(next(iter(proof['audio'].values()))['event']['id']))):
        original_fixture = original_fixture.replace(placeholder, value)
        candidate_fixture = candidate_fixture.replace(placeholder, value)
    assert staged_fixture == original_fixture
    fixture.write_text(candidate_fixture, encoding='utf8', newline='\n')
    record = dict(plan_sha256=sha(plan_path), code_overlay_sha256=sha(overlay_path), project=str(project),
        assemblies=sorted(selected), external_assemblies=sorted(outside), asset_count=len(paths),
        asset_paths=sorted(paths), fixture_sha256=sha(fixture), payload_sha256=sha(target_rules),
        limits='Focused actual UI, shared runtime and isolated profile; full production HUD import remains separate.')
    (work / 'focused-currency-overlay.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf8')
    print('Prepared focused home currency project:', len(selected), 'assemblies,', len(paths), 'assets', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--snapshot', required=True, type=Path)
    args = parser.parse_args()
    prepare(args.work, args.snapshot)
