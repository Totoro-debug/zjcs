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
    source = ROOT / 'scripts/fixtures/map10_chick_flight_validation.cs'
    duplicate = folder / 'Map10ChickFlightValidation.cs'
    if duplicate.is_file():
        if duplicate.is_symlink() or duplicate.read_bytes() != source.read_bytes():
            raise ValueError('Preserve a different staged chick-flight fixture')
        duplicate.unlink()
        duplicate_meta = Path(str(duplicate) + '.meta')
        if duplicate_meta.is_file() and not duplicate_meta.is_symlink():
            duplicate_meta.unlink()
    shutil.copy2(source, folder / 'map10_chick_flight_validation.cs')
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
    if resume_profile is not None:
        marker = 'else Map10SavingChickValidation.VerifyRestored(runtime);'
        replacement = 'else { Map10SavingChickValidation.VerifyRestored(runtime); Map10ChickFlightValidation.VerifyRestored(runtime); }'
    else:
        marker = 'Map10SavingChickValidation.VerifyRestored(reopened);'
        replacement = marker + '\n            Map10ChickFlightValidation.VerifyRestored(reopened);'
    if text.count(marker) != 1:
        raise ValueError('Review the changed cold-reopen boundary')
    text = text.replace(marker, replacement)
    entry.write_text(text, 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--resume-profile', type=Path)
    args = parser.parse_args()
    prepare(args.workspace.resolve(), args.resume_profile.resolve() if args.resume_profile else None)
