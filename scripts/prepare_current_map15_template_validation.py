"""Overlay staged Map15 templates and the actual loader on a committed Unity snapshot."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT

LOADER = 'unity/Assets/Game/Runtime/Presentation/World/OfficialMap15GroupDataCatalog.cs'
FIXTURE = 'scripts/fixtures/current_map15_group_template_validation.cs'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def prepare(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    snapshot = json.loads((work / 'committed-source-snapshot.json').read_bytes())
    root = work / 'source'
    plan_raw = (work / 'map15-template-plan.json').read_bytes()
    plan = json.loads(plan_raw)
    assert plan['validation_required'] and not plan['installed']
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    before = (root / LOADER).read_bytes()
    assert blob(before) == snapshot['files'][LOADER]['oid']
    original = before.decode('utf8')
    source_line = '        private const string Manifest = "854_156383";'
    assert original.count(source_line) == 1
    changed = original.replace(source_line, source_line + '\n        private const string TemplateManifest = "911_156995";')
    old = 'templateFile == null || templateFile.manifest != Manifest || templateFile.templates == null'
    new = 'templateFile == null || templateFile.manifest != TemplateManifest || templateFile.templates == null'
    assert changed.count(old) == 1
    changed = changed.replace(old, new).encode('utf8')
    staged = (ROOT / plan['staged']['path']).read_bytes()
    assert sha(staged) == plan['staged']['sha256'] == plan['output']['sha256']
    output = root / plan['output']['path']
    original_output = output.read_bytes()
    assert blob(original_output) == snapshot['files'][plan['output']['path']]['oid']
    assert sha(original_output) in (plan['output']['previous_sha256'],
        sha((ROOT / plan['output']['path']).read_bytes().replace(b'\r\n', b'\n')))
    fixture = (ROOT / FIXTURE).read_bytes()
    target_fixture = root / 'unity/Assets/Game/Editor/Map15/CurrentMap15GroupTemplateValidation.cs'
    assert not target_fixture.exists()
    (root / LOADER).write_bytes(changed)
    output.write_bytes(staged)
    target_fixture.write_bytes(fixture)
    (work / 'expected-template-sha256.txt').write_text(sha(staged) + '\n', encoding='utf8')
    overlay = dict(plan_sha256=sha(plan_raw), snapshot_commit=snapshot['commit'],
        loader=dict(path=LOADER, before_sha256=sha(before), sha256=sha(changed)),
        output=plan['output'], fixture=dict(path=FIXTURE, sha256=sha(fixture)))
    (work / 'map15-template-overlay.json').write_text(json.dumps(overlay, indent=2) + '\n', encoding='utf8')
    print('Prepared isolated current Map15 template overlay', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work)
