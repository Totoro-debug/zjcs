"""Stage the existing acceleration UI and current rules in an owned Unity project."""
import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import re
import shutil

from official_apk import ROOT
from prepare_focused_home_currency_unity import GUID, walk_guids
from stage_current_884_home_fast_hangup_rules import HISTORY, TARGET, TEXTS

CATALOG = 'unity/Assets/Game/Resources/Home/OfficialHomeFastHangUpAssetCatalog.asset'
FIXTURE = 'scripts/fixtures/home_fast_hangup_native_validation.cs'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def equivalent(a, b):
    return a == b or a.replace(b'\r\n', b'\n') == b.replace(b'\r\n', b'\n')


def prepare(work, snapshot, currency_work):
    work, snapshot, currency_work = (p.resolve() for p in (work, snapshot, currency_work))
    assert work.parent == snapshot.parent == currency_work.parent == (ROOT / 'output/validation').resolve()
    for directory in (work, snapshot, currency_work):
        marker = json.loads((directory / '.zjcs-validation.json').read_text('utf-8-sig'))
        assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    source, project = snapshot / 'source/unity', work / 'focused-unity'
    prior = json.loads((currency_work / 'focused-currency-overlay.json').read_bytes())
    assert project.is_dir() and prior['asset_count'] > 0
    plan_path = work / 'home-fast-hangup-plan.json'
    plan = json.loads(plan_path.read_bytes())
    assert plan['validation_required'] and not plan['installed']
    for path, digest in {**plan['inputs'], **plan['code_inputs']}.items():
        assert sha(ROOT / path) == digest, ('Source changed', path)
    native = json.loads((ROOT / HISTORY).read_bytes())
    expected = native['installed_output_sha256']
    assert sha(ROOT / CATALOG) == expected[CATALOG]
    required = ('Zjcs.Official.HomeFastHangUpUI', 'Zjcs.Official.HomeHangUpWindowsUI',
        'Zjcs.Official.HomeHangUpTips', 'Zjcs.Official.HomeSceneUiControls', 'Zjcs.Official.HomeUI')
    assert set(required) <= set(prior['assemblies'])
    guid_map = {}
    with (currency_work / 'snapshot-guid-index.txt').open(encoding='utf8') as stream:
        for line in stream:
            path, guid = line.rstrip('\n\r').rsplit(':guid: ', 1)
            guid_map[guid] = path[:-5].replace('\\', '/')
    pending = deque((str(Path(CATALOG).relative_to('unity')).replace('\\', '/'),
                     str(Path(TARGET).relative_to('unity')).replace('\\', '/'),
                     str(Path(TEXTS).relative_to('unity')).replace('\\', '/')))
    for guid in walk_guids(native):
        if guid in guid_map:
            pending.append(guid_map[guid])
    visited, added, changed = set(), {}, {}
    while pending:
        relative = pending.popleft().replace('\\', '/')
        if relative in visited:
            continue
        visited.add(relative)
        src = source / relative
        if not src.is_file() or relative.endswith('.cs') or relative.endswith('.asmdef'):
            continue
        raw = src.read_bytes()
        for value in GUID.findall(raw):
            guid = value.decode()
            if guid in guid_map:
                pending.append(guid_map[guid])
        dst = project / relative
        if dst.exists():
            if not equivalent(dst.read_bytes(), raw):
                changed[relative] = dict(snapshot=sha(src), existing=sha(dst))
            continue
        current = ROOT / 'unity' / relative
        assert current.is_file() and equivalent(current.read_bytes(), raw), ('Snapshot dependency changed', relative)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        meta = Path(str(src) + '.meta')
        if meta.is_file():
            shutil.copy2(meta, Path(str(dst) + '.meta'))
        added[relative] = sha(dst)
    target = project / Path(TARGET).relative_to('unity')
    assert sha(target) == plan['output']['previous_sha256']
    assert sha(ROOT / plan['staged']['path']) == plan['output']['sha256']
    shutil.copy2(ROOT / plan['staged']['path'], target)
    folder = project / 'Assets/HomeFastHangUpNativeValidation'
    assert not folder.exists()
    folder.mkdir()
    fixture_source = (ROOT / FIXTURE).read_text('utf8')
    alias_anchor = 'using PropType = Zjcs.Official.ProfessionUI.ProfessionPropertyType;'
    assert fixture_source.count(alias_anchor) == 1
    fixture = fixture_source.replace(alias_anchor,
        alias_anchor + '\nusing SetUseCountSlider = Zjcs.Official.HomeFastHangUpUI.SetUseCountSlider;')
    (work / 'home-fast-hangup-native-validation.cs').write_text(fixture, encoding='utf8', newline='\n')
    (folder / 'HomeFastHangUpNativeValidation.cs').write_text(fixture, encoding='utf8', newline='\n')
    (folder / 'fixture.json').write_text(json.dumps(native, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    references = ['Unity.ugui', 'Unity.TextMeshPro', 'Unity.Newtonsoft.Json',
        'Zjcs.Official.HomeFastHangUpUI', 'Zjcs.Official.HomeHangUpWindowsUI', 'Zjcs.Official.HomeHangUpTips',
        'Zjcs.Official.HomeCountControlsUI', 'Zjcs.Official.HomeScreenUI', 'Zjcs.Official.HomeSceneUiControls',
        'Zjcs.Official.HomeUI', 'Zjcs.Official.ProfessionUI', 'Zjcs.Official.WorldUI', 'Zjcs.Official.World.NativeLabelUI',
        'Zjcs.Offline.HomeHudUI', 'Zjcs.Offline.HomeCurrencyUI', 'Zjcs.Offline.PartnersUI',
        'Zjcs.Offline.ProfessionUI', 'Zjcs.Presentation.World']
    (folder / 'Zjcs.HomeFastHangUpNativeValidation.asmdef').write_text(json.dumps(dict(
        name='Zjcs.HomeFastHangUpNativeValidation', includePlatforms=['Editor'], references=references), indent=2) + '\n', encoding='utf8', newline='\n')
    record = dict(plan_sha256=sha(plan_path), project=str(project), added=added, existing_differences=changed,
        fixture_source_sha256=sha(ROOT / FIXTURE), fixture_sha256=sha(work / 'home-fast-hangup-native-validation.cs'),
        fixture_copy_sha256=sha(folder / 'HomeFastHangUpNativeValidation.cs'),
        payload_sha256=sha(target), prior_currency_overlay_sha256=sha(currency_work / 'focused-currency-overlay.json'),
        snapshot_commit=json.loads((snapshot / 'committed-source-snapshot.json').read_bytes())['commit'],
        limits='Native fast-hang-up fixture uses original UI with controlled services; gameplay profile remains separately owned.')
    (work / 'fast-hangup-unity-overlay.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Prepared current acceleration native UI:', len(added), 'additional existing assets;',
        len(changed), 'previously updated or differing existing assets', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--snapshot', required=True, type=Path)
    parser.add_argument('--currency-work', required=True, type=Path)
    args = parser.parse_args()
    prepare(args.work, args.snapshot, args.currency_work)
