"""Convert complete official skill/hit entities and their original graph closure."""
import json
from pathlib import Path

from official_apk import ROOT
from prepare_battle_cast_assets import EVENT_ASSET
from prepare_battle_status_orbit_assets import SCRIPTS
DEST = ROOT / 'unity/Assets/Official/Combat/SkillGraphRuntime/Resources/Combat/SkillGraphs'
DATA = ROOT / 'unity/Assets/Game/Resources/Combat/skill-native-graphs.json'
RECEIPT = ROOT / 'assets/reference/battle-animation/skill-native-graph-assets-source-manifest.json'


def native_script_bindings():
    from battle_skill_entity_prefabs import skill_entity_scripts
    mapped = dict(SCRIPTS)
    mapped.update({498949265: ('BattleAnimationPlayables', 'MyPlayableAnimationControllerPause'), 1574993081: ('BattleMaterialPlayables', 'MyPlayableMaterialProperty'), 1389507314: ('StoryFollowBone', 'MyEffectFadeOut')})
    mapped.update({-822603460: ('StoryPlayables', 'ApplyBySource'), -94696243: ('StoryAnimation', 'MyPlayableOverrideAnimator'), 205640859: ('StoryAnimation', 'MyPlayableAnimator'), 1616130977: ('BattleSkillPlayables', 'AppearanceCombineSkin'), -424924989: ('BattleSkillPlayables', 'LinkEffect'), 1913273902: ('BattleSkillPlayables', 'LinkEffectActiveConditionBase'), -383121192: ('BattleSkillPlayables', 'LinkEffectActiveConditionOnPlayablePlay'), -644764131: ('BattleSkillPlayables', 'MyPlayableCharacterPartVisibility'), 1391534298: ('BattleSpinePlayables', 'MyPlayableFollowSpinePart'), -1421533442: ('BattleSpinePlayables', 'AttachmentFollower'), 696733366: ('BattleSkillPlayables', 'MyPlayableCameraMove'), -1211289337: ('StoryFollowBone', 'ApplyOnStop'), -61675510: ('BattleSkillPlayables', 'MyPlayableFightCameraFollowerWeightModifier'), -782967297: ('BattleSkillPlayables', 'MyPlayableSpineBoneLookAt'), 1382981218: ('BattleSkillPlayables', 'MyPlayableSpineClone'), -1957709185: ('BattleSkillPlayables', 'PlayableSpinePlayerCloneInit'), 1122795596: ('StoryFollowBone', 'ApplyOnStopCheckSourceDie'), -1860136715: ('ProfessionUI', 'AppearanceAnimationPartHandler'), -713493980: ('BattleSkillPlayables', 'MyPlayableAfterimage'), -547320074: ('BattleSkillPlayables', 'MyPlayableFightCameraPerformance'), 100375930: ('BattleStatusPlayables', 'ApplyOverrideToMaster'), 2012015779: ('StoryAttachment', 'MyPlayableAttachToBone'), -1858338532: ('StoryAttachment', 'MyPlayableActiveBone'), 1513771027: ('ProfessionUI', 'SkeletonRendererFollower'), 495083993: ('StoryPlayables', 'MyPlayableLookAt'), 666328883: ('World/Map13TreePlayables', 'ApplyByBone'), 1640720687: ('StorySounds', 'MyPlayableSound'), -741389653: ('BattleTrackPlayables', 'MyPlayableTrack'), 602813528: ('BattleTrackPlayables', 'MyTrack'), 1801709843: ('BattleTrackPlayables', 'MyCurveTrack'), 180732079: ('BattleTrackPlayables', 'AnimationTrack'), 116049708: ('BattleTrackPlayables', 'ParabolicTrack')})
    return dict(MAPPED=mapped,
        reference_scripts={-210918009: dict(name='WwiseEventReference', native_asset=EVENT_ASSET, runtime='unity/Assets/Game/Runtime/Official/ProfessionUI/WwiseEventReference.cs', receipt='assets/reference/profession-ui/audio-source-manifest.json'), -1752031980: dict(name='AkEvent', native_asset='Prefabs/EcEntity/Fight/FightSkill/11030/playable11031.prefab', runtime='unity/Assets/Game/Runtime/Official/ProfessionUI/AkEvent.cs', receipt='assets/reference/profession-ui/audio-source-manifest.json'), -130519023: dict(name='AkGameObj', native_asset='Prefabs/EcEntity/Fight/FightSkill/11030/playable11031.prefab', runtime='unity/Assets/Game/Runtime/Official/ProfessionUI/AkGameObj.cs', receipt='assets/reference/profession-ui/audio-source-manifest.json')},
        external_scripts={354902358: dict(name='SkeletonAnimation', namespace='Spine.Unity', native_meta='Plugins/spine-unity.dll.meta', runtime='unity/Assets/Spine/Runtime/spine-unity/Components/SkeletonAnimation.cs', source='unity/Assets/Spine/Runtime/spine-unity/Components/SkeletonAnimation.cs'), 1791324088: dict(name='SkeletonMecanim', namespace='Spine.Unity', native_meta='Plugins/spine-unity.dll.meta', runtime='unity/Assets/Spine/Runtime/spine-unity/Components/SkeletonMecanim.cs', source='unity/Assets/Spine/Runtime/spine-unity/Components/SkeletonMecanim.cs', verify_file_id_hash=True), 337831424: dict(name='TimelineAsset', namespace='UnityEngine.Timeline', native_meta='Plugins/Unity.Timeline.dll.meta', runtime='unity/Packages/com.unity.timeline/Runtime/TimelineAsset.cs', source='unity/Packages/com.unity.timeline/Runtime/TimelineAsset.cs', verify_file_id_hash=True), 106799970: dict(name='SkeletonDataAsset', namespace='Spine.Unity', native_meta='Plugins/spine-unity.dll.meta', runtime='unity/Assets/Spine/Runtime/spine-unity/Asset Types/SkeletonDataAsset.cs', source='unity/Assets/Spine/Runtime/spine-unity/Asset Types/SkeletonDataAsset.cs'), 1497261852: dict(name='SpineAtlasAsset', namespace='Spine.Unity', native_meta='Plugins/spine-unity.dll.meta', runtime='unity/Assets/Spine/Runtime/spine-unity/Asset Types/SpineAtlasAsset.cs', source='unity/Assets/Spine/Runtime/spine-unity/Asset Types/SpineAtlasAsset.cs'), 1339610166: dict(name='SkeletonPartsRenderer', namespace='Spine.Unity', native_meta='Plugins/spine-unity.dll.meta', runtime='unity/Assets/Spine/Runtime/spine-unity/Components/SkeletonRenderSeparator/SkeletonPartsRenderer.cs', source='unity/Assets/Spine/Runtime/spine-unity/Components/SkeletonRenderSeparator/SkeletonPartsRenderer.cs'), 502961096: dict(name='SkeletonRendererHighTexturePreview', namespace='', native_meta='Plugins/spine-unity.dll.meta', runtime='unity/Assets/Game/Runtime/Official/BattleSkillPlayables/SkeletonRendererHighTexturePreview.cs', source='unity/Assets/Game/Runtime/Official/BattleSkillPlayables/SkeletonRendererHighTexturePreview.cs', verify_file_id_hash=True)},
        source_scripts={**hit_entity_scripts(), **skill_entity_scripts(), **action_entity_scripts(), **damage_entity_scripts(), 1126251125: dict(name='MyPtSubPlayable', namespace='GameFramework', source_root='game-framework-source/GameFramework', source='MyPtSubPlayable.cs', target_namespace='Zjcs.Official.StoryPlayableManager', runtime='unity/Assets/Game/Runtime/Official/StoryPlayableManager/MyPtSubPlayable.cs'), 2132115665: dict(name='MyPtStopPlayable', namespace='GameFramework', source_root='game-framework-source/GameFramework', source='MyPtStopPlayable.cs', target_namespace='Zjcs.Official.StoryPlayableManager', runtime='unity/Assets/Game/Runtime/Official/StoryPlayableManager/MyPtStopPlayable.cs'), 34885126: dict(name='AppearanceRendererLite', namespace='AppearanceSystem', source='AppearanceSystem/AppearanceRendererLite.cs', target_namespace='Zjcs.Official.ProfessionUI', runtime='unity/Assets/Game/Runtime/Official/ProfessionUI/AppearanceRendererLite.cs'), 1708465776: dict(name='DynamicSkeletonRenderSeparator', namespace='AppearanceSystem.SpineExt', source='AppearanceSystem.SpineExt/DynamicSkeletonRenderSeparator.cs', runtime='unity/Assets/Game/Runtime/Official/BattleSkillPlayables/DynamicSkeletonRenderSeparator.cs'), 2111475641: dict(name='AppearanceCharacter', namespace='AppearanceSystem.Runtime', target_namespace='Zjcs.Official.CombatAppearance', source='AppearanceSystem.Runtime/AppearanceCharacter.cs', runtime='unity/Assets/Game/Runtime/Official/CombatAppearance/AppearanceCharacter.cs'), -1254263949: dict(name='AppearanceAnimation', namespace='AppearanceSystem.Runtime', target_namespace='', source='AppearanceSystem.Runtime/AppearanceAnimation.cs', runtime='unity/Assets/Game/Runtime/Official/BattleSkillPlayables/AppearanceAnimation.cs'), 2084312037: dict(name='PreviewTool', namespace='', source_root='framework-source', source='PreviewTool.cs', runtime='unity/Assets/Game/Runtime/Official/BattleSkillPlayables/PreviewTool.cs'), -1369127073: dict(name='YooAssetTextureLoader', namespace='AppearanceSystem.Runtime', target_namespace='Zjcs.Official.ProfessionUI', source='AppearanceSystem.Runtime/YooAssetTextureLoader.cs', runtime='unity/Assets/Game/Runtime/Official/ProfessionUI/YooAssetTextureLoader.cs'), -624567827: dict(name='MyPlayableGroundEffect', namespace='', source='MyPlayableGroundEffect.cs', runtime='unity/Assets/Game/Runtime/Official/BattleSkillPlayables/MyPlayableGroundEffect.cs'), -194148604: dict(name='MyPlayableApplyObj', namespace='GameFramework', source_root='game-framework-source/GameFramework', source='MyPlayableApplyObj.cs', target_namespace='Zjcs.Official.StoryPlayables', runtime='unity/Assets/Game/Runtime/Official/StoryPlayables/MyPlayableApplyObj.cs'), 2062756666: dict(name='ApplyByCustom', namespace='GameFramework', source_root='game-framework-source/GameFramework', source='ApplyByCustom.cs', target_namespace='Zjcs.Official.StoryPlayables', runtime='unity/Assets/Game/Runtime/Official/StoryPlayables/ApplyByCustom.cs'), 1420873720: dict(name='TargetSourceInitByGameCamera', namespace='', source='TargetSourceInitByGameCamera.cs', runtime='unity/Assets/Game/Runtime/Official/BattleSkillPlayables/TargetSourceInitByGameCamera.cs'), -1154579867: dict(name='SpineBoneAfterimageRTParamsProvider', namespace='', source='SpineBoneAfterimageRTParamsProvider.cs', runtime='unity/Assets/Game/Runtime/Official/BattleSkillPlayables/SpineBoneAfterimageRTParamsProvider.cs'), -1055498065: dict(name='RTRenderer', namespace='', source='RTRenderer.cs', runtime='unity/Assets/Game/Runtime/Official/BattleSkillPlayables/RTRenderer.cs'), -2038699262: dict(name='GrapplingLineCtrl', namespace='', source='GrapplingLineCtrl.cs', runtime='unity/Assets/Game/Runtime/Official/BattleSkillPlayables/GrapplingLineCtrl.cs'), 1371266483: dict(name='MyPlayableGrapplingLine', namespace='', source='MyPlayableGrapplingLine.cs', runtime='unity/Assets/Game/Runtime/Official/BattleSkillPlayables/MyPlayableGrapplingLine.cs')})


def main(reviewed_views=None, basis_catalog=None, basis_receipt=None, resume_native=False):
    # Historical catalog rows retain the complete installed entity selection;
    # their current native objects provide all fields and resource bindings.
    from current_battle_native_skill_graphs import build_current_skill_graphs, verified_noise_mask_binding
    from official_source import OfficialSource
    source = OfficialSource()
    catalog = json.loads((basis_catalog or DATA).read_bytes())
    definitions = {
        'skills': ('skill_entity_id', 'MyFightSkill'),
        'hits': ('hit_entity_id', None),
        'moves': ('action_entity_id', 'MyFightActionSkillMove'),
        'damages': ('damage_entity_id', 'MyFightDamage'),
    }
    groups = {group: (key, kind, [row[key] for row in catalog[group]])
              for group, (key, kind) in definitions.items()}
    cache = source.prepared_path / 'native-conversion'
    build_current_skill_graphs(DEST=DEST, DATA=DATA, RECEIPT=RECEIPT, GROUPS=groups,
        family='SkillGraphs', cache_name='native-conversion', generator=Path(__file__),
        external_assets=verified_noise_mask_binding(cache), restore_current_views=True, reviewed_views=reviewed_views,
        basis_catalog=basis_catalog, basis_receipt=basis_receipt, resume_native=resume_native)
    from prepare_battle_legacy_animation_bindings import prepare as restore_legacy_bindings
    restore_legacy_bindings()
    print('Current complete native skill graph family replaced.', flush=True)


def hit_entity_scripts():
    from inspect_battle_hit_graph_bindings import MD4
    import struct
    names = {
        'EntityLifecycle': ('MyEntity', 'MyGridTransform', 'MyTransform'),
        'BattleGridItemEntities': ('MyFightGameplayTag',),
        'BattleSkillPlayables': ('MyFightHitFixed', 'MyFightHitChained', 'MyFightHitSummon',
            'MyFightHitRandomTarget', 'MyFightHitCustomTarget', 'MyFightHitTriggerSkill',
            'MyFightHitExtHemophagia', 'MyFightHitTransientPropDiff',
            'MyFightHitTransientPropUpByCharacterType', 'MyFightDamageLimit',
            'MyFightHitExtApplyDamage', 'ApplySkillHitOffsetForPlayableTrackOnInit',
            'OverridePlayableTrackByHitOnInit', 'OverridePlayableAttachOffsetByHitOnInit')}
    return {struct.unpack('<i', MD4.new(('s\0\0\0' + name).encode()).digest()[:4])[0]:
        dict(name=name, namespace='', target_namespace='Zjcs.Official.' + folder,
             source=name + '.cs',
             runtime='unity/Assets/Game/Runtime/Official/' + folder + '/' + name + '.cs')
        for folder, entries in names.items() for name in entries}


def action_entity_scripts():
    from inspect_battle_hit_graph_bindings import MD4
    import struct
    return {struct.unpack('<i', MD4.new(('s\0\0\0' + name).encode()).digest()[:4])[0]:
        dict(name=name, namespace='', target_namespace='Zjcs.Official.' + folder,
             source=name + '.cs',
             runtime='unity/Assets/Game/Runtime/Official/' + folder + '/' + name + '.cs')
        for name, folder in (('MyAction', 'EntityActions'),
                             ('MyFightActionSkillMove', 'BattleSkillPlayables'))}


def damage_entity_scripts():
    from inspect_battle_hit_graph_bindings import MD4
    import struct
    return {struct.unpack('<i', MD4.new(('s\0\0\0' + name).encode()).digest()[:4])[0]:
        dict(name=name, namespace='', target_namespace='Zjcs.Official.BattleSkillPlayables',
             source=name + '.cs',
             runtime='unity/Assets/Game/Runtime/Official/BattleSkillPlayables/' + name + '.cs')
        for name in ('MyFightDamage', 'MyFightDamagePetTransferEnergyFilter',
                     'FightDamagePlayableOverrideByStatusStack')}


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reviewed-views', type=Path)
    parser.add_argument('--basis-catalog', type=Path)
    parser.add_argument('--basis-receipt', type=Path)
    parser.add_argument('--resume-native', action='store_true')
    args = parser.parse_args()
    main(args.reviewed_views, args.basis_catalog, args.basis_receipt, args.resume_native)
