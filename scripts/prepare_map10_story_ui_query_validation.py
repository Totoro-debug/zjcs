"""Stage real island story UI queries in an already isolated entry project."""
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
        raise ValueError('Stage the isolated opening island entry project first')
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', ['Zjcs.Presentation.World'])
    folder = project / 'Assets/Editor/Map10Queries'
    folder.mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'scripts/fixtures/map10_story_ui_query_validation.cs', folder / 'Map10StoryUiQueryValidation.cs')
    (folder / 'Map10Queries.asmdef').write_text(json.dumps(dict(
        name='Zjcs.Validation.Map10Queries', includePlatforms=['Editor'], references=[
            'Zjcs.Presentation.World', 'Zjcs.Official.StoryNodes', 'Zjcs.Official.WorldUI',
            'Unity.Newtonsoft.Json', 'Unity.ugui'])), encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
