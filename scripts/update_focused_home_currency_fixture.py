"""Refresh only the owned native currency fixture after a candidate correction."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from prepare_current_884_home_currency_validation import FIXTURE


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def update(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    focused_path, code_path = work / 'focused-currency-overlay.json', work / 'home-currency-code-overlay.json'
    focused, code = (json.loads(p.read_bytes()) for p in (focused_path, code_path))
    assert focused['plan_sha256'] == code['plan_sha256']
    target = work / 'focused-unity/Assets/HomeCurrencyWindowsNativeValidation/HomeCurrencyWindowsNativeValidation.cs'
    assert sha(target) == focused['fixture_sha256']
    candidate = work / 'candidate-code' / FIXTURE
    assert sha(candidate) == code['outputs'][FIXTURE]['sha256']
    native = json.loads((work / 'home-currency-windows-native-source-manifest.json').read_bytes())
    audio = next(iter(native['audio'].values()))
    content = candidate.read_text('utf8')
    for placeholder, value in (
        ('@QUICK_BUY_PREFAB@', 'Assets/Official/Home/UI/CurrencyWindows/ShopQuickBuyDialog.prefab'),
        ('@PAY_CHANGE_PREFAB@', 'Assets/Official/Home/UI/CurrencyWindows/PayMoneyChangeDialog.prefab'),
        ('@TEXT_PATH@', 'Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-texts.json'),
        ('@RULES_PATH@', 'Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-rules.json'),
        ('@SOUND_GUID@', audio['pointer']['guid']), ('@SOUND_ID@', str(audio['event']['id']))):
        content = content.replace(placeholder, value)
    target.write_text(content, encoding='utf8', newline='\n')
    focused['fixture_sha256'] = sha(target)
    focused['code_overlay_sha256'] = sha(code_path)
    focused_path.write_text(json.dumps(focused, indent=2) + '\n', encoding='utf8')
    print('Refreshed isolated native currency fixture.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    update(parser.parse_args().work)
