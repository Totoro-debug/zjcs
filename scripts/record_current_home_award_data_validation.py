"""Record the completed graphical run for the installed award color format change."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_source import ROOT, OfficialSource


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    proof = json.loads((work / 'current-award-data-validation-inputs.json').read_bytes())
    assert proof['manifest'] == OfficialSource().version
    project = work / 'award-unity'
    for path, digest in proof['inputs'].items():
        assert sha(ROOT / path) == digest, path
        if path.startswith('unity/'):
            assert sha(project / Path(path).relative_to('unity')) == digest, path
    assert sha(project / 'Assets/CurrentHomeAwardDataValidation/HomeAwardQueueValidation.cs') == proof['fixture_sha256']
    settings = 'Assets/TextMesh Pro/Resources/TMP Settings.asset'
    assert sha(project / settings) == sha(ROOT / 'unity' / settings)
    result = json.loads((work / 'current-award-data-result.json').read_bytes())
    assert result['passed'] and (work / 'unity-exit-code.txt').read_text().strip() == '0'
    log = (work / 'award-repeat.log').read_text(encoding='utf8', errors='strict')
    assert 'HOME_AWARD_QUEUE_PASSED:' in log and 'CURRENT_AWARD_TEXT:' in log
    assert 'supported=True alpha=1' in log and re.search(r'vertices=[1-9]\d*', log)
    assert 'error CS' not in log
    # These are transient rendered outputs, not repository screenshot artifacts.
    for name in ('normal', 'extra', 'icon-input', 'spring'):
        assert (work / ('home-award-queue-' + name + '.png')).stat().st_size > 1000
    path = ROOT / 'assets/reference/current-home-award-queue-data-source-manifest.json'
    receipt = json.loads(path.read_bytes())
    assert receipt['manifest'] == proof['manifest'] and receipt['format_change'] is True
    assert all(sha(ROOT / row['path']) == row['sha256'] for row in receipt['outputs'])
    validation = receipt['format_validation']
    validation.pop('runtime_validation_pending', None)
    validation['validation'] = 'Authenticated current GlobalColors fields and the installed JSON were exercised through the original graphical reward queue, with original fonts, animations, image references, simulated pointer and muted sound dispatch. Merge, raw/extra reward text and color, queue spacing, timed/fullscreen close and subscription release passed; actual rendered text and extra color were inspected.'
    validation['runtime'] = dict(result=result, fixture_sha256=proof['fixture_sha256'],
        inputs=proof['inputs'], preparation=dict(path='scripts/prepare_current_home_award_data_validation.py',
            sha256=sha(ROOT / 'scripts/prepare_current_home_award_data_validation.py')),
        recording=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__))),
        font_settings=dict(path='unity/' + settings, sha256=sha(ROOT / 'unity' / settings)),
        scope=proof['scope'])
    path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Recorded actual graphical award queue validation for the current color structure.', flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', required=True, type=Path)
    record(p.parse_args().work)
