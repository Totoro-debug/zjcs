"""Exercise the three placed chick talks and their original repeat branches."""
import argparse
import json
from pathlib import Path
import shutil
from official_apk import ROOT
from prepare_opening_island_entry_validation import prepare as prepare_entry
from prepare_map10_saving_chick_validation import prepare as prepare_rescue
from validation_assemblies import stage_runtime_modules


def prepare(work, resume_profile=None):
    if not (work / 'world-unity/Assets/Editor/OpeningIslandEntryValidation').is_dir():
        prepare_entry(work)
    prepare_rescue(work, resume_profile)
    stage_runtime_modules(work / 'world-unity', ROOT / 'unity/Assets/Game/Runtime', ['Zjcs.Presentation.World'])
    folder = work / 'world-unity/Assets/Editor/OpeningIslandEntryValidation'
    assembly = folder / 'OpeningIslandEntryValidation.asmdef'
    definition = json.loads(assembly.read_bytes())
    definition['references'] = sorted(set(definition['references']) | {
        'Zjcs.Offline.World.NativeMap14SharedEntities', 'Zjcs.Official.EntityContainers',
        'Zjcs.Official.StoryPlayables', 'Zjcs.Offline.Equipment', 'Zjcs.Offline.Skills'})
    assembly.write_text(json.dumps(definition), 'utf8', newline='\n')
    for name in ('map10_chick_talk_validation', 'map10_chick_flight_validation'):
        shutil.copy2(ROOT / 'scripts/fixtures' / (name + '.cs'), folder / (name + '.cs'))
    entry = folder / 'OpeningIslandEntryValidation.cs'
    text = entry.read_text('utf8')
    marker = 'yield return Map10SavingChickValidation.Check(runtime);'
    if text.count(marker) != 1:
        raise ValueError('Review the rescue completion boundary before checking placed talks')
    completed_rescue = False
    if resume_profile:
        progress, = list(resume_profile.glob('saves/*/city-save.json'))
        records = {row['Key']: row for row in json.loads(progress.read_bytes())['Player']['Stories']}
        completed_rescue = records.get('SavingChick', {}).get('Count', 0) == 1
        if completed_rescue and any(records.get(key, {}).get('Count', 0) for key in ('ChickYell', 'ChickYell2', 'ChickChat')):
            raise ValueError('Resume the complete first/repeat dialogue scenario only before its first talk has completed')
    text = text.replace(marker, ('' if completed_rescue else marker) + '\n                    yield return Map10ChickTalkValidation.Check(runtime);')
    marker = 'Map10SavingChickValidation.VerifyRestored(' + ('runtime' if resume_profile else 'reopened') + ');'
    if text.count(marker) != 1:
        raise ValueError('Review the restored rescue boundary before checking talk persistence')
    if resume_profile:
        text = text.replace('else ' + marker, 'else { ' + ('' if completed_rescue else marker) + ' Map10ChickTalkValidation.VerifyRestored(runtime); }')
    else:
        text = text.replace(marker, marker + '\n            Map10ChickTalkValidation.VerifyRestored(reopened);')
    entry.write_text(text, 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--resume-profile', type=Path)
    args = parser.parse_args()
    prepare(args.workspace.resolve(), args.resume_profile.resolve() if args.resume_profile else None)
