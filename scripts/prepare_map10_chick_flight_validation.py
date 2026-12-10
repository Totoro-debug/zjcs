"""Run the two original chick-flight graphs after the isolated rescue prefix."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_map10_saving_chick_validation import prepare as prepare_rescue


def prepare(work, resume_profile):
    prepare_rescue(work, resume_profile)
    folder = work / 'world-unity/Assets/Editor/OpeningIslandEntryValidation'
    shutil.copy2(ROOT / 'scripts/fixtures/map10_chick_flight_validation.cs', folder / 'Map10ChickFlightValidation.cs')
    assembly = folder / 'OpeningIslandEntryValidation.asmdef'
    definition = json.loads(assembly.read_bytes())
    definition['references'] = sorted(set(definition['references']) | {'Zjcs.Official.EntityContainers'})
    assembly.write_text(json.dumps(definition), 'utf8', newline='\n')
    entry = folder / 'OpeningIslandEntryValidation.cs'
    text = entry.read_text('utf8')
    marker = 'yield return Map10SavingChickValidation.Check(runtime);'
    if text.count(marker) != 1:
        raise ValueError('Review the changed rescue prefix')
    text = text.replace(marker, marker + '\n                    yield return Map10ChickFlightValidation.Check(runtime);')
    marker = 'else Map10SavingChickValidation.VerifyRestored(runtime);'
    if text.count(marker) != 1:
        raise ValueError('Review the changed cold-reopen boundary')
    text = text.replace(marker, 'else { Map10SavingChickValidation.VerifyRestored(runtime); Map10ChickFlightValidation.VerifyRestored(runtime); }')
    entry.write_text(text, 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--resume-profile', required=True, type=Path)
    args = parser.parse_args()
    prepare(args.workspace.resolve(), args.resume_profile.resolve())
