"""Retain original decoration actor graphs and their authored ground anchors."""
import argparse
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from prepare_home_forced_story_actions import build, install
from prepare_current_home_decoration_native import open_recovery
from prepare_unity_map13_sources import encode, sha


OUTPUT = ROOT / 'unity/Assets/Game/Resources/Home/Decoration/actor-actions.json'
RECEIPT = ROOT / 'assets/reference/home-decoration-actor-actions-source-manifest.json'
REQUESTS = (('Player', ('PlayerReset',)), ('Pet', ('EditHomeSkin',)))


def prepare(work):
    work = work.resolve()
    recovery, recovered = open_recovery(work)
    try:
        selected, = [row for row in recovered['prefabs'] if row['name'] == 'HomeSkinPanel']
        path = work / 'current-home-decoration-native' / selected['output']
        if sha(path.read_bytes()) != selected['output_sha256']:
            raise ValueError('The recovered original decoration panel changed')
        data = json.loads(path.read_bytes())
        script, = [row for row in data['scripts'] if row['type'] == 'HomeSkinPanel']
        recovery.apk.objects('defaultpackage_assets_prefabs_ui_home.bundle')
        cab, path_id = script['original'].rsplit(':', 1)
        obj = recovery.apk.env.get_cab(cab).objects[int(path_id)]
        fields = recovery.fields(obj)
        actual = (('Player', (fields['PlayerBehaviour'],)), ('Pet', (fields['mPetBehaviour'],)))
        if actual != REQUESTS:
            raise ValueError('Review the original decoration panel actor behaviours: ' + repr(actual))
        panel = dict(source=recovery.apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
            player=fields['PlayerBehaviour'], pet=fields['mPetBehaviour'])
    finally:
        recovery.apk.close()
    build(work, requests=REQUESTS, output=OUTPUT, receipt_path=RECEIPT)
    receipt_path = work / RECEIPT.name
    receipt = json.loads(receipt_path.read_bytes())
    code = OfficialSource().prepared_path / 'official-code/client-source'
    receipt['sources'].update(OfficialSource().verify_code_files([code / path for path in (
        'Home/HomePlayerBehaviour.cs', 'Home.ActorBehaviour/HomeActorMoveRuntime.cs',
        'Home.ActorBehaviour/IHomeActorExecutionRuntimeContext.cs', 'Home.ActorBehaviour/HorizontalDir.cs')]))
    for path in (Path(__file__), ROOT / 'scripts/prepare_current_home_decoration_native.py',
                 ROOT / 'unity/Assets/Game/Runtime/Presentation/Home/HomeForcedStoryActionPlayer.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Presentation/Home/HomePlayerActorView.cs'):
        receipt['sources'][path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    receipt['panel_behaviours'] = panel
    receipt['scope'] = 'Original decoration actor graphs/config/anchors, shared planned/sustain wait/finish and conflict-checked catalog composition; player host binds original direction/clip/anchor operations. Native scene/window/actor rendered acceptance remains pending.'
    receipt_path.write_bytes(encode(receipt))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.workspace, output=OUTPUT, receipt_path=RECEIPT) if args.install else prepare(args.workspace)
