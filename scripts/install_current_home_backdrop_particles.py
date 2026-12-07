"""Install the staged, same-format home backdrop particle update."""
import argparse
import json
from pathlib import Path
import subprocess

from official_source import ROOT, OfficialSource
from refresh_current_home_tip_source_objects import encode, sha

RECEIPT = 'assets/reference/current-home-backdrop-particles-source-manifest.json'


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    plan = json.loads((work / 'home-backdrop-particles-plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    assert sha((ROOT / plan['generator']['path']).read_bytes()) == plan['generator']['sha256']
    target = ROOT / plan['target']
    assert sha(target.read_bytes()) == plan['previous_sha256']
    assert sha((ROOT / (plan['target'] + '.meta')).read_bytes()) == plan['meta_sha256']
    staged = (work / 'home-backdrop-particles.prefab').read_bytes()
    assert sha(staged) == plan['staged_sha256']
    target.write_bytes(staged)
    plan['installed'] = True
    plan['installer'] = dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes()))
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed 10 current backdrop particle field sets.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work)
