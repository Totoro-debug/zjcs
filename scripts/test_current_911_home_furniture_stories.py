"""Run the existing story branch and dialogue checks against the staged source."""
from official_source import current_version
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from official_apk import ROOT


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    proof_path, payload = work / 'furniture-unlock-stories-manifest.json', work / 'furniture-unlock-stories.json'
    proof = json.loads(proof_path.read_bytes())
    assert proof['manifest'] == current_version() and sha(payload) == proof['output']['sha256']
    test_file = ROOT / 'scripts/test_current_home_furniture_stories.py'
    audio = ROOT / 'assets/reference/home-furniture-unlock-story-audio-source-manifest.json'
    environment = dict(os.environ, ZJCS_HOME_STORY_SOURCE=str(payload))
    options = dict(cwd=ROOT, env=environment, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    result = subprocess.run([sys.executable, str(test_file)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding='utf8', check=True, **options)
    assert 'Ran 3 tests' in result.stdout and 'OK' in result.stdout
    receipt = dict(source_sha256=sha(payload), proof_sha256=sha(proof_path), test_sha256=sha(test_file),
        audio_receipt_sha256=sha(audio), result='Existing dialogue, voice-key closure and both graph branches passed')
    (work / 'furniture-stories-graph-result.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf8', newline='\n')
    print(receipt['result'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    test(parser.parse_args().work)
