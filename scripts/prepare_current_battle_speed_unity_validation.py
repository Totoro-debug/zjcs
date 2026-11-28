"""Compatibility entry for the current native HUD/controller validation."""
import argparse
from pathlib import Path
from prepare_current_hud_validation_scope import prepare as prepare_current


def prepare(work):
    # The former reconstructed speed renderer was deleted with its old resources.
    # Keep the tool entry while executing the complete current native module.
    prepare_current(work)
    editor = work / 'movement-effects-unity/Assets/Editor'
    (editor / 'CurrentBattleSpeedUnityValidation.cs').write_text(
        'public static class CurrentBattleSpeedUnityValidation { public static void Run() => CurrentHudValidationScopeValidation.Run(); }\n',
        encoding='utf-8')
    target = work / 'movement-effects-unity/Assets/Game/Validation/CurrentSpeed/CurrentBattleSpeedUnityValidationRunner.cs'
    for candidate in (target, Path(str(target)+'.meta')):
        if candidate.is_file():
            candidate.unlink()
    return work / 'movement-effects-unity'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work.resolve())
