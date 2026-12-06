"""Stage existing furniture-story UI with the current source in an owned project."""
import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from official_apk import ROOT
from prepare_focused_home_currency_unity import GUID

STORY = 'unity/Assets/Official/Home/Source/furniture-unlock-stories.json'
HISTORY = 'assets/reference/home-furniture-unlock-story-source-manifest.json'
AUDIO = 'assets/reference/home-furniture-unlock-story-audio-source-manifest.json'
DIALOG = 'assets/reference/home-story-dialog-native-source-manifest.json'
SEEDS = ('Assets/Game/Resources/Home/HomeStoryDialogAssets.asset',
    'Assets/Game/Resources/Home/HomeStoryPortraitAssets.asset',
    'Assets/Game/Resources/Home/HomeStoryOptionAssets.asset',
    'Assets/Game/Resources/Home/HomeStoryCharacterAssets.asset',
    'Assets/Game/Resources/Home/story-settings.json',
    'Assets/Official/Home/Source/furniture-unlock-stories.json')
REFERENCES = ('Launch', 'UniTask', 'Unity.ugui', 'Unity.TextMeshPro', 'Zjcs.Official.HomeStoryDialog',
    'Zjcs.Official.HomeStoryOptions', 'Zjcs.Official.HomeStoryCharacter', 'Zjcs.Official.HomeStoryPortrait',
    'Zjcs.Official.StoryPlayables', 'Zjcs.Official.StoryBubbles', 'Zjcs.Official.HomeHudUI',
    'Zjcs.Official.WorldUI', 'Zjcs.Official.ProfessionUI', 'Zjcs.Offline.HomeUI', 'Zjcs.Offline.HomeHudUI',
    'Zjcs.Offline.HomeStory', 'Zjcs.Offline.Story', 'Unity.Newtonsoft.Json', 'Zjcs.Offline.HomeStoryDialog')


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
    assert project.is_dir()
    staged, proof_path = work / 'furniture-unlock-stories.json', work / 'furniture-unlock-stories-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    assert proof['manifest'] == '911_156995' and sha(staged) == proof['output']['sha256']
    for path, digest in proof['sources'].items():
        assert sha(ROOT / path) == digest, ('Official source changed', path)
    history = json.loads((ROOT / HISTORY).read_bytes())
    assert history['manifest'] == '884_156692' and sha(ROOT / STORY) == history['output']['sha256']
    assert sha(ROOT / (STORY + '.meta')) == history['output']['meta_sha256']
    guid_map = {}
    with (currency_work / 'snapshot-guid-index.txt').open(encoding='utf8') as stream:
        for line in stream:
            path, guid = line.rstrip('\n\r').rsplit(':guid: ', 1)
            guid_map[guid] = path[:-5].replace('\\', '/')
    asm_paths = subprocess.check_output(['rg', '--files', '--no-ignore', 'Assets', '-g', '*.asmdef'], cwd=source).decode().splitlines()
    assemblies, directories = {}, set()
    for raw in asm_paths:
        path = raw.replace('\\', '/')
        record = json.loads((source / path).read_text('utf-8-sig'))
        assemblies[record['name']] = (path, record)
        directories.add(str(Path(path).parent).replace('\\', '/'))
    selected, missing, pending = set(), set(), list(REFERENCES)
    while pending:
        name = pending.pop()
        if name in selected or name in missing:
            continue
        if name not in assemblies:
            missing.add(name)
            continue
        selected.add(name)
        pending.extend(assemblies[name][1].get('references', []))
    assert not any(name.startswith('Zjcs.') for name in missing), sorted(missing)
    scripts = set()
    for name in selected:
        path, _ = assemblies[name]
        scripts.add(path)
        base = source / Path(path).parent
        for script in base.rglob('*.cs'):
            parent = script.parent
            while parent != base and str(parent.relative_to(source)).replace('\\', '/') not in directories:
                parent = parent.parent
            if parent == base:
                scripts.add(script.relative_to(source).as_posix())
    for raw in subprocess.check_output(['rg', '--files', '--no-ignore', 'Assets', '-g', '*.asmref'], cwd=source).decode().splitlines():
        path = raw.replace('\\', '/')
        reference = json.loads((source / path).read_text('utf-8-sig'))['reference']
        assert reference.startswith('GUID:') and reference[5:] in guid_map
        asm = source / guid_map[reference[5:]]
        if json.loads(asm.read_text('utf-8-sig'))['name'] in selected:
            scripts.add(path)
            scripts.update(p.relative_to(source).as_posix() for p in (source / path).parent.rglob('*.cs'))
    added, different = {}, {}
    for relative in sorted(scripts):
        src, dst = source / relative, project / relative
        if dst.exists():
            if not equivalent(src.read_bytes(), dst.read_bytes()):
                different[relative] = dict(snapshot=sha(src), existing=sha(dst))
            continue
        current = ROOT / 'unity' / relative
        assert current.is_file() and equivalent(current.read_bytes(), src.read_bytes()), ('Code changed', relative)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        meta = Path(str(src) + '.meta')
        if meta.is_file(): shutil.copy2(meta, Path(str(dst) + '.meta'))
        added[relative] = sha(dst)
    pending = deque(SEEDS)
    visited = set()
    while pending:
        relative = pending.popleft().replace('\\', '/')
        if relative in visited:
            continue
        visited.add(relative)
        src = source / relative
        if not src.is_file() or relative.endswith(('.cs', '.asmdef')):
            continue
        raw = src.read_bytes()
        for guid in GUID.findall(raw):
            key = guid.decode()
            if key in guid_map: pending.append(guid_map[key])
        dst = project / relative
        if dst.exists():
            if not equivalent(dst.read_bytes(), raw):
                different[relative] = dict(snapshot=sha(src), existing=sha(dst))
            continue
        current = ROOT / 'unity' / relative
        assert current.is_file() and equivalent(current.read_bytes(), raw), ('Asset changed', relative)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        meta = Path(str(src) + '.meta')
        if meta.is_file(): shutil.copy2(meta, Path(str(dst) + '.meta'))
        added[relative] = sha(dst)
    target = project / Path(STORY).relative_to('unity')
    assert sha(target) == history['output']['sha256']
    shutil.copy2(staged, target)
    dialog = json.loads((ROOT / DIALOG).read_bytes())
    audio = json.loads((ROOT / AUDIO).read_bytes())
    stories = json.loads(staged.read_bytes())
    game = json.loads((ROOT / 'unity/Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-rules.json').read_bytes())
    payload = dict(dialogs=stories['dialogues']['SenSenHomeStore']['0'], roles=stories['dialogRoles'],
        options=stories['storyOptions'], texts=[dict(key=k, value=v) for k, v in stories['localization'].items()],
        voices=[dict(key=row['eventKey'], path=row['clip']) for row in audio['entries']],
        playerRoleId=game['tables']['game_settings']['DialogSetting']['PlayerRoleId'])
    (work / 'dialog-test-data.json').write_text(json.dumps(payload, ensure_ascii=False), encoding='utf8', newline='\n')
    editor = project / 'Assets/Editor/HomeStoryDialogValidation'
    assert not editor.exists()
    editor.mkdir(parents=True)
    fixture = (ROOT / 'scripts/fixtures/home_story_dialog_validation.cs').read_text('utf8').replace('__PREFAB_GUID__', dialog['root']['guid'])
    (editor / 'HomeStoryDialogValidation.cs').write_text(fixture, encoding='utf8', newline='\n')
    shutil.copy2(ROOT / 'scripts/fixtures/home_story_graph_validation.cs', editor / 'HomeStoryGraphValidation.cs')
    frame = (ROOT / 'scripts/fixtures/home_income_formula_validation.cs').read_text('utf8').split('public sealed partial class HomeIncomeFormulaHostRunner')[0]
    frame = frame[frame.index('public static partial class HomeIncomeFormulaValidation'):]
    frame = 'using System;\nusing System.Reflection;\nusing UnityEngine;\n' + frame.replace('HomeIncomeFormulaValidation', 'HomeStoryDialogValidation')
    (editor / 'NativeFrame.cs').write_text(frame, encoding='utf8', newline='\n')
    (editor / 'HomeStoryDialogValidation.asmdef').write_text(json.dumps(dict(name='HomeStoryDialogValidation',
        includePlatforms=['Editor'], references=list(REFERENCES)), indent=2) + '\n', encoding='utf8', newline='\n')
    record = dict(proof_sha256=sha(proof_path), payload_sha256=sha(staged), project=str(project),
        added=added, existing_differences=different, assemblies=sorted(selected),
        fixture_inputs={p: sha(ROOT / p) for p in ('scripts/fixtures/home_story_dialog_validation.cs',
            'scripts/fixtures/home_story_graph_validation.cs', 'scripts/fixtures/home_income_formula_validation.cs', AUDIO, DIALOG)},
        snapshot_commit=json.loads((snapshot / 'committed-source-snapshot.json').read_bytes())['commit'])
    (work / 'furniture-stories-unity-overlay.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Prepared current existing furniture-story validation:', len(added), 'additional assets;',
          len(different), 'previously changed files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--snapshot', required=True, type=Path)
    parser.add_argument('--currency-work', required=True, type=Path)
    args = parser.parse_args()
    prepare(args.work, args.snapshot, args.currency_work)
