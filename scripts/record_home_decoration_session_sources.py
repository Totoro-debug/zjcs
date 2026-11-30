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
        'HomeSkinThemeContent', 'HomeSkinEnvironmentContent', 'HomeSkinPanel', 'HomeViewController',
        'HomeEntityManagerMono', 'ItemIconHelper', 'UIRootManager', 'PublicPlayerInfoUI')] +
        [source.prepared_path / 'official-code/framework-firstpass-source' / (name + '.cs') for name in ('UIClickSound', 'ButtonSound', 'PopupWindowSound')] + [common / (name + '.cs') for name in (
        'AppearanceDataEx', 'PlayerHomeDecorationDataExt', 'PlayerItemDataWrap', 'PlayerItemParamExpireTimeWrap')] +
        [source.prepared_path / 'official-code/framework-firstpass-source/Framework/RightSubstringArg.cs'])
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
    for directory, names in (
        ('unity/Assets/Game/Runtime/Presentation/Home', ('HomeDecorationCameraScope', 'HomeFeatureRuntime.Decoration',
            'HomeFeatureRuntime.DecorationPreview', 'HomeFeatureRuntime.NativeStorage', 'HomeSkinScreenController',
            'HomeSkinScreenLifetime', 'HomeHudView.Skins', 'HomeNativeSnowEffectView')),
        ('unity/Assets/Game/Runtime/Offline/HomeSceneInput', ('OfflineHomeSceneInput',))):
        for name in names:
            for suffix in ('.cs', '.cs.meta'):
                path = ROOT / directory / (name + suffix)
                outputs[path.relative_to(ROOT).as_posix()] = digest(path)
    for relative in ('unity/Assets/Game/Editor/HomeDecoration/HomeDecorationEntryValidation.cs',
                     'unity/Assets/Game/Editor/HomeDecoration/Zjcs.Editor.HomeDecoration.asmdef',
                     'unity/Assets/Game/Validation/HomeCommon/HomeValidationInput.cs',
                     'unity/Assets/Game/Validation/HomeCommon/Zjcs.Validation.HomeCommon.asmdef',
                     'unity/Assets/Game/Validation/HomeBed/HomeBedRuntimeValidation.cs',
                     'unity/Assets/Game/Validation/HomeBed/Zjcs.Validation.HomeBed.asmdef'):
        inputs[relative] = digest(ROOT / relative)
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        adaptation='Current table records shared by native lists and saved-selection validation; existing character inventory, home transaction and shared player-session new-item ledger; original wearable eligibility and deferred before/item/after notification phases. Native hierarchy and pooled rows/tabs/attachments bound before activation. Production home entry borrows actual player, scene input token, conditions, tips, sound and render camera. A native editing-camera scope restores the retained city camera on close. Preview is a display-only projection; original creators handle supported furniture and snow, retained extracted layers display remaining scene themes. Plain offline item stacks have no expire-time parameter.',
        scope='Production decoration entry, original window, actual player reset, inventory/save and supported original furniture previews. Full native city theme/entity migration, active home pet, all scene combinations and Windows Player acceptance remain pending.')
    (ROOT / 'assets/reference/home-decoration-session-source-manifest.json').write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('HOME_DECORATION_SESSION_SOURCES_VERIFIED')


if __name__ == '__main__':
    main()
