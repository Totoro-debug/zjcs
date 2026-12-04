"""Add complete source effect checks to the owned character validation project."""
import argparse
import json
import shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_map_character_validation import prepare as prepare_character
from validation_assemblies import stage_runtime_modules


def prepare(work):
    prepare_character(work)
    project = work.resolve() / 'world-unity'
    folder = project / 'Assets/Editor/IslandNpcViewsValidation'
    definition_path = folder / 'Zjcs.Validation.IslandNpcViews.asmdef'
    definition = json.loads(definition_path.read_bytes())
    roots = set(definition['references']) | {'Zjcs.Official.MapCharacterEffects', 'Zjcs.Offline.World.MainlineStoryPlayables'}
    definition['references'] = sorted(roots | stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', roots))
    definition_path.write_text(json.dumps(definition, indent=2)+'\n', 'utf8', newline='\n')
    shutil.copy2(ROOT / 'scripts/fixtures/map_character_effect_checks.cs', folder / 'MapCharacterEffectChecks.cs')
    fixture = folder / 'NativeMapCharacterValidation.cs'
    text = fixture.read_text('utf8')
    anchor = 'Application.runInBackground = true; AudioListener.volume = 0;'
    assert text.count(anchor) == 1
    text = text.replace(anchor, anchor + '\n        yield return MapCharacterEffectChecks.Verify();')
    text = text.replace('NATIVE_MAP_CHARACTER_PASSED', 'NATIVE_MAP_CHARACTER_EFFECTS_PASSED')
    fixture.write_text(text, 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
