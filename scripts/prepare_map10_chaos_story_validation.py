"""Stage the current native first-chaos encounter and its original sequel."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from official_apk import ROOT
from prepare_map10_region_play_validation import prepare as prepare_region


def prepare(work, resume_profile=None):
    prepare_region(work, 1)
    project = work / 'world-unity'
    folder = project / 'Assets/Editor/OpeningIslandEntryValidation'
    shutil.copy2(ROOT / 'scripts/fixtures/map10_chaos_story_validation.cs', folder / 'Map10ChaosStoryValidation.cs')
    proof = json.loads((ROOT / 'assets/reference/official-map/current-island-monster-story-interactions-source-manifest.json').read_bytes())
    source = ROOT / proof['output']['path']
    if proof['manifest'] != current_version() or hashlib.sha256(source.read_bytes()).hexdigest() != proof['output']['sha256']:
        raise ValueError('Current native monster operations differ from their source receipt')
    target = project / source.relative_to(ROOT / 'unity')
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    shutil.copy2(Path(str(source) + '.meta'), Path(str(target) + '.meta'))
    entry = folder / 'OpeningIslandEntryValidation.cs'
    text = entry.read_text('utf8')
    for before, after in (
        ('yield return Map10RegionPlayValidation.Check(runtime, 1);', 'yield return Map10ChaosStoryValidation.Check(runtime);'),
        ('Map10RegionPlayValidation.VerifyRestored(reopened);', 'Map10ChaosStoryValidation.VerifyRestored(reopened);')):
        if text.count(before) != 1:
            raise ValueError('Review the original region scenario boundaries')
        text = text.replace(before, after)
    entry.write_text(text, 'utf8', newline='\n')
    if resume_profile:
        from prepare_map10_story_resume_validation import resume
        resume(work, resume_profile, 'Map10ChaosStoryValidation', ('FirstMeetChaos', 'FirstMeetChaos2', 'SavingChick'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--resume-profile', type=Path)
    args = parser.parse_args()
    prepare(args.workspace.resolve(), args.resume_profile)
