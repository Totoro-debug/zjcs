"""Compare shared animation playback against the committed NPC and formal player producers."""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from official_apk import ROOT
from validation_workspace import validation_directory

BASELINE = 'a6eec24b18d54f5666065160657793e10fca3430'
POSE = 'unity/Assets/Game/Runtime/Offline/PartnersUI/'

def stage(work, project):
    work, project = work.resolve(), project.resolve()
    if not work.is_relative_to(validation_directory().resolve()) or project != work/'source/unity' or not (work/'committed-source-snapshot.json').is_file():
        raise ValueError('Use the owned complete independent source project')
    folder = project/'Assets/Editor/NativeUiAnimationPoseValidation'
    folder.mkdir(parents=True, exist_ok=True)
    inputs = {}
    for name in ('NativeUiAnimationPose.cs', 'NativeUiAnimationPose.cs.meta', 'PartnerNativeUiPose.cs'):
        source = ROOT/(POSE+name)
        shutil.copyfile(source, project/source.relative_to(ROOT/'unity'))
        inputs[source.relative_to(ROOT).as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()
    original = subprocess.check_output(['git', 'show', BASELINE+':'+POSE+'PartnerNativeUiPose.cs'], cwd=ROOT)
    legacy = original.decode('utf8').replace('PartnerNativeUiPose', 'LegacyPartnerNativeUiPose')
    (folder/'LegacyPartnerNativeUiPose.cs').write_text(legacy, 'utf8')
    fixture = ROOT/'scripts/fixtures/native_ui_animation_pose_validation.cs'
    shutil.copyfile(fixture, folder/'NativeUiAnimationPoseValidation.cs')
    (folder/'NativeUiAnimationPoseValidation.asmdef').write_text(json.dumps(dict(
        name='Zjcs.Validation.NativeUiAnimationPose', includePlatforms=['Editor'], references=[
            'Zjcs.Offline.PartnersUI','Zjcs.Offline.ProfessionUI','Zjcs.Official.PartnersUI',
            'Zjcs.Official.PartnerDetailUI','Zjcs.Official.ProfessionUI','Unity.ugui']))+'\n', 'utf8')
    for source in (fixture, Path(__file__)):
        inputs[source.relative_to(ROOT).as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()
    (work/'native-ui-pose-inputs.json').write_text(json.dumps(dict(inputs=inputs, baseline_commit=BASELINE,
        baseline_sha256=hashlib.sha256(original).hexdigest(), scope='Component pose/event regression; not full building/UI acceptance.'), indent=2)+'\n', 'utf8')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    args = parser.parse_args()
    stage(args.work, args.project)
