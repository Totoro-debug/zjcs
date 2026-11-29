"""Record verified original rules consumed by the concrete decoration save scope."""
import hashlib
import json
from pathlib import Path

from official_source import OfficialSource, ROOT


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    common = source.prepared_path / 'official-code/common-source/Common'
    inputs = source.verify_code_files([code / (name + '.cs') for name in (
        'ItemNewMarkManager', 'HomeSkinUtils', 'HomeSkinContent', 'HomeSkinFurnitureContent',
        'HomeSkinThemeContent', 'HomeSkinEnvironmentContent', 'HomeSkinPanel', 'HomeViewController')] +
        [source.prepared_path / 'official-code/framework-firstpass-source' / (name + '.cs') for name in ('UIClickSound', 'ButtonSound', 'PopupWindowSound')] + [common / (name + '.cs') for name in (
        'AppearanceDataEx', 'PlayerHomeDecorationDataExt', 'PlayerItemDataWrap', 'PlayerItemParamExpireTimeWrap')])
    for relative in (
        'scripts/record_home_decoration_session_sources.py',
        'assets/reference/home-rules-current-source-manifest.json',
        'unity/Assets/Game/Runtime/Offline/Home/OfflineHomeProgression.cs',
        'unity/Assets/Game/Runtime/Offline/Home/OfflineHomeIncomeSession.cs',
        'unity/Assets/Game/Runtime/Offline/Progression/OfflinePlayerSessionNotifications.cs',
        'unity/Assets/Game/Runtime/Offline/PartnersUI/OfflineUiBindingModule.cs',
        'unity/Assets/Game/Runtime/Official/WorldUI/WorldPopupWindow.cs',
        'unity/Assets/Game/Runtime/Official/ProfessionUI/OfficialWwiseEvent.cs',
        'unity/Assets/Game/Runtime/Official/WorldUI/LoopScroll/LoopScrollSinglePrefabSource.cs',
        'unity/Assets/Game/Runtime/Official/HomeDecorationUI/IHomeDecorationContentServices.cs',
        'unity/Assets/Game/Runtime/Official/HomeDecorationUI/IHomeDecorationItemServices.cs'):
        inputs[relative] = digest(ROOT / relative)
    directory = ROOT / 'unity/Assets/Game/Runtime/Offline/HomeDecorationUI'
    outputs = {path.relative_to(ROOT).as_posix(): digest(path) for path in sorted(directory.iterdir()) if path.is_file()}
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        adaptation='Current table records shared by native lists and saved-selection validation; existing character inventory, home transaction and shared player-session new-item ledger; original wearable eligibility and deferred before/item/after notification phases. Native hierarchy and pooled rows/tabs/attachments bound before activation; actual scene/camera/input services supplied by the owner. Plain offline item stacks have no expire-time parameter.',
        scope='Three-category content/save and native window binding module; scene/camera/actor host integration and rendered interaction remain pending.')
    (ROOT / 'assets/reference/home-decoration-session-source-manifest.json').write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('HOME_DECORATION_SESSION_SOURCES_VERIFIED')


if __name__ == '__main__':
    main()
