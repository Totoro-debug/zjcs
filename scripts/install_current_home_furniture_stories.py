"""Install the two existing furniture stories after validating the current source."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
from prepare_current_home_furniture_stories_validation import AUDIO, HISTORY, STORY

RECEIPT = ROOT / 'assets/reference/current-home-furniture-stories-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = load(work / '.zjcs-validation.json')
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    payload = work / 'furniture-unlock-stories.json'
    proof_path = work / 'furniture-unlock-stories-manifest.json'
    proof = load(proof_path)
    assert proof['manifest'] == '911_156995' and proof['output']['path'] == STORY
    assert sha(payload) == proof['output']['sha256']
    for path, digest in proof['sources'].items():
        assert sha(ROOT / path) == digest, path
    story = ROOT / STORY
    history = load(ROOT / HISTORY)
    assert history['manifest'] == '884_156692' and sha(story) == history['output']['sha256']
    assert sha(Path(str(story) + '.meta')) == history['output']['meta_sha256']
    assert not RECEIPT.exists()
    assert not subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '--', STORY], cwd=ROOT).strip()
    old, new = load(story), load(payload)
    assert set(old['graphs']) == set(new['graphs']) == {'UnlockCommunication', 'SenSenHomeStore'}
    assert 'manifest' in old and 'manifest' not in new
    graph = load(work / 'furniture-stories-graph-result.json')
    assert graph['source_sha256'] == sha(payload) and graph['proof_sha256'] == sha(proof_path)
    assert graph['test_sha256'] == sha(ROOT / 'scripts/test_current_home_furniture_stories.py')
    assert graph['audio_receipt_sha256'] == sha(ROOT / AUDIO)
    overlay_path = work / 'furniture-stories-unity-overlay.json'
    overlay = load(overlay_path)
    assert overlay['proof_sha256'] == sha(proof_path) and overlay['payload_sha256'] == sha(payload)
    assert Path(overlay['project']).resolve() == work / 'focused-unity'
    for path, digest in overlay['fixture_inputs'].items():
        assert sha(ROOT / path) == digest, path
    assert sha(work / 'focused-unity' / Path(STORY).relative_to('unity')) == sha(payload)
    inputs = load(work / 'furniture-stories-input-result.json')
    assert inputs['overlay_sha256'] == sha(overlay_path) and inputs['payload_sha256'] == sha(payload)
    assert inputs['currency_sha256'] == sha(ROOT / 'unity/Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-rules.json')
    assert inputs['test_data_sha256'] == sha(work / 'dialog-test-data.json')
    assert inputs['runtime_fixture_sha256'] == sha(work / 'focused-unity/Assets/Editor/HomeStoryDialogValidation/HomeStoryDialogValidation.cs')
    result = load(work / 'furniture-stories-unity-exit.json')
    assert result['exit_code'] == 0 and Path(result['project']).resolve() == work / 'focused-unity'
    log = (work / 'furniture-stories-unity.log').read_text(encoding='utf8', errors='replace')
    assert 'HOME_STORY_GRAPH_PASSED' in log and 'HOME_STORY_DIALOG_PASSED' in log and 'Shader error' not in log
    visual = load(work / 'furniture-stories-visual-inspection.json')
    assert visual['reviewed'] and len(visual['screenshots']) == 2
    for path, digest in visual['screenshots'].items():
        assert Path(path).parent == work and sha(Path(path)) == digest
    audio = load(ROOT / 'assets/reference/current-furniture-story-audio-source-manifest.json')
    assert audio['manifest'] == '911_156995' and audio['conversion']['sha256'] == sha(ROOT / AUDIO)
    for row in audio['outputs']:
        assert sha(ROOT / row['path']) == row['sha256'], row['path']
    tools = ['scripts/install_current_home_furniture_stories.py',
        'scripts/test_current_home_furniture_stories.py', 'scripts/test_current_911_home_furniture_stories.py',
        'scripts/test_current_home_furniture_story_inputs.py', 'scripts/prepare_current_home_furniture_stories_validation.py',
        'scripts/test_current_home_furniture_stories_unity.ps1', 'scripts/run_on_validation_desktop.py']
    proof['historical_receipt'] = dict(path=HISTORY, sha256=sha(ROOT / HISTORY))
    proof['output']['previous_sha256'] = sha(story)
    proof['output']['meta_sha256'] = sha(Path(str(story) + '.meta'))
    proof['validation'] = dict(scope='Existing graphs, dialogue, options and voice bindings; isolated Unity native UI and graph execution',
        graph=graph['result'], input=inputs['result'], visual=visual['observations'],
        audio_receipt='assets/reference/current-furniture-story-audio-source-manifest.json',
        tools={path: sha(ROOT / path) for path in tools})
    proof['scope'] = 'Current source for the two existing furniture stories; native UI and audio maintain separate receipts.'
    story.write_bytes(payload.read_bytes())
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Installed current furniture stories; preserved existing meta and audio', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work)
