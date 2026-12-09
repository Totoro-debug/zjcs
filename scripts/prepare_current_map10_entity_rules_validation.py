"""Stage current island entity-rule assertions into an owned entry project."""
import argparse
import json
import shutil
from pathlib import Path

from official_apk import ROOT
from validation_assemblies import stage_runtime_modules


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    project = work / 'world-unity'
    if not (project / 'Assets/Resources/StoryCameraValidation/island-stories.json').is_file():
        raise ValueError('Stage the isolated opening island entry first')
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', ['Zjcs.Presentation.World'])
    source = ROOT / 'unity/Assets/Official/World/Map/10/Source/entity-rules.json'
    runtime = ROOT / 'unity/Assets/Official/World/Map/10/Resources/Map10/entity-rules.json'
    proof = json.loads((ROOT / 'assets/reference/official-map/current-map10-entity-rules-source-manifest.json').read_bytes())
    from hashlib import sha256
    for path in (source, runtime):
        record = next(row for row in proof['outputs'] if row['path'] == path.relative_to(ROOT).as_posix())
        if sha256(path.read_bytes()).hexdigest() != record['sha256']:
            raise ValueError('Current island entity rule payload differs from its receipt')
    target = project / 'Assets/Resources/StoryCameraValidation/map10-entity-rules.json'
    for suffix in ('', '.meta'):
        shutil.copy2(str(source) + suffix, str(target) + suffix)
        destination = project / runtime.relative_to(ROOT / 'unity')
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(runtime) + suffix, str(destination) + suffix)
    folder = project / 'Assets/Editor/Map10EntityRules'
    folder.mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'scripts/fixtures/map10_entity_rules_validation.cs', folder / 'Map10EntityRulesValidation.cs')
    (folder / 'Map10EntityRules.asmdef').write_text(json.dumps(dict(
        name='Zjcs.Validation.Map10EntityRules', includePlatforms=['Editor'], references=[
            'Zjcs.Presentation.World', 'Unity.Newtonsoft.Json'])), encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
