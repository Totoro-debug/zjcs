"""Stage original entity-click guidance with the shared island and native masks."""
import argparse
import shutil
from pathlib import Path

from official_apk import ROOT
from prepare_story_nearest_entity_validation import prepare as prepare_nearest


def prepare(work):
    prepare_nearest(work)
    shutil.copy2(ROOT / 'scripts/fixtures/story_entity_click_runtime_validation.cs',
                 work.resolve() / 'world-unity/Assets/Editor/StoryEntityClickRuntimeValidation.cs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
