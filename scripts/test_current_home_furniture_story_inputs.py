"""Verify the staged story fixture uses the current data and existing bindings."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from prepare_current_home_furniture_stories_validation import AUDIO, DIALOG, STORY


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    overlay_path = work / 'furniture-stories-unity-overlay.json'
    overlay = json.loads(overlay_path.read_bytes())
    project = work / 'focused-unity'
    staged = work / 'furniture-unlock-stories.json'
    assert Path(overlay['project']).resolve() == project and sha(staged) == overlay['payload_sha256']
    assert sha(project / Path(STORY).relative_to('unity')) == overlay['payload_sha256']
    for path, digest in overlay['fixture_inputs'].items():
        assert sha(ROOT / path) == digest, path
    dialog = json.loads((ROOT / DIALOG).read_bytes())
    audio = json.loads((ROOT / AUDIO).read_bytes())
    stories = json.loads(staged.read_bytes())
    currency_path = ROOT / 'unity/Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-rules.json'
    currency = json.loads(currency_path.read_bytes())
    expected = dict(dialogs=stories['dialogues']['SenSenHomeStore']['0'], roles=stories['dialogRoles'],
        options=stories['storyOptions'], texts=[dict(key=k, value=v) for k, v in stories['localization'].items()],
        voices=[dict(key=row['eventKey'], path=row['clip']) for row in audio['entries']],
        playerRoleId=currency['tables']['game_settings']['DialogSetting']['PlayerRoleId'])
    assert json.loads((work / 'dialog-test-data.json').read_bytes()) == expected
    editor = project / 'Assets/Editor/HomeStoryDialogValidation'
    source = (ROOT / 'scripts/fixtures/home_story_dialog_validation.cs').read_text('utf8').replace('__PREFAB_GUID__', dialog['root']['guid'])
    assert (editor / 'HomeStoryDialogValidation.cs').read_text('utf8') == source
    assert sha(editor / 'HomeStoryGraphValidation.cs') == sha(ROOT / 'scripts/fixtures/home_story_graph_validation.cs')
    frame = (ROOT / 'scripts/fixtures/home_income_formula_validation.cs').read_text('utf8').split('public sealed partial class HomeIncomeFormulaHostRunner')[0]
    frame = frame[frame.index('public static partial class HomeIncomeFormulaValidation'):]
    frame = 'using System;\nusing System.Reflection;\nusing UnityEngine;\n' + frame.replace('HomeIncomeFormulaValidation', 'HomeStoryDialogValidation')
    assert (editor / 'NativeFrame.cs').read_text('utf8') == frame
    result = dict(overlay_sha256=sha(overlay_path), payload_sha256=sha(staged),
        currency_sha256=sha(currency_path), test_data_sha256=sha(work / 'dialog-test-data.json'),
        runtime_fixture_sha256=sha(editor / 'HomeStoryDialogValidation.cs'),
        result='Current story source, dialogue fixture, existing voice events and option bindings match')
    (work / 'furniture-stories-input-result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf8', newline='\n')
    print(result['result'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    test(parser.parse_args().work)
