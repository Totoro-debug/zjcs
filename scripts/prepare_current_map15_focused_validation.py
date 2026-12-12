"""Prepare a small Unity project with the exact Map15 loader and group resources.

This is an additional focused check; it does not replace full-project import.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_apk import ROOT

LOADER = 'unity/Assets/Game/Runtime/Presentation/World/OfficialMap15GroupDataCatalog.cs'
GROUP = 'unity/Assets/Game/Resources/Map15/Group'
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
    source = work / 'source'
    snapshot = json.loads((work / 'committed-source-snapshot.json').read_bytes())
    overlay = json.loads((work / 'map15-template-overlay.json').read_bytes())
    plan = json.loads((work / 'map15-template-plan.json').read_bytes())
    assert overlay['plan_sha256'] == sha((work / 'map15-template-plan.json').read_bytes())
    loader = (source / LOADER).read_bytes()
    assert sha(loader) == overlay['loader']['sha256']
    fixture = (ROOT / FIXTURE).read_bytes()
    assert sha(fixture) == overlay['fixture']['sha256']
    project, result = work / 'focused-unity', work / 'focused-result'
    assert not project.exists() and not result.exists()
    (project / 'Assets/Runtime').mkdir(parents=True)
    (project / 'Assets/Editor').mkdir(parents=True)
    (project / 'ProjectSettings').mkdir()
    (project / 'Packages').mkdir()
    (project / 'Assets/Runtime/OfficialMap15GroupDataCatalog.cs').write_bytes(loader)
    (project / 'Assets/Editor/CurrentMap15GroupTemplateValidation.cs').write_bytes(fixture)
    version = (source / 'unity/ProjectSettings/ProjectVersion.txt').read_bytes()
    assert blob(version) == snapshot['files']['unity/ProjectSettings/ProjectVersion.txt']['oid']
    (project / 'ProjectSettings/ProjectVersion.txt').write_bytes(version)
    (project / 'Packages/manifest.json').write_text(json.dumps({'dependencies': {
        'com.unity.modules.jsonserialize': '1.0.0', 'com.unity.modules.assetbundle': '1.0.0'}}), encoding='utf8')
    destination = project / 'Assets/Resources/Map15/Group'
    destination.parent.mkdir(parents=True)
    shutil.copytree(source / GROUP, destination)
    copied = {}
    for path in destination.rglob('*'):
        if not path.is_file():
            continue
        rel = path.relative_to(destination).as_posix()
        source_path = GROUP + '/' + rel
        raw = path.read_bytes()
        if source_path == plan['output']['path']:
            assert sha(raw) == plan['output']['sha256']
        else:
            assert source_path in snapshot['files'] and blob(raw) == snapshot['files'][source_path]['oid'], source_path
        copied[source_path] = sha(raw)
    assert len([p for p in copied if '/maps/' in p and p.endswith('.json')]) == 60
    result.mkdir()
    (result / 'expected-template-sha256.txt').write_text(plan['output']['sha256'] + '\n', encoding='utf8')
    record = dict(plan_sha256=overlay['plan_sha256'], snapshot_commit=snapshot['commit'],
        loader_sha256=sha(loader), fixture_sha256=sha(fixture), project_version_sha256=sha(version), files=copied,
        limits='Only the real group loader and Resources are present; full project import is checked separately.')
    (work / 'map15-focused-overlay.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf8')
    print('Prepared focused Unity project with 60 existing maps and the actual staged loader', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
