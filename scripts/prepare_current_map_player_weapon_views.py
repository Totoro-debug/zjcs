"""Recover complete original map weapon following and skeleton alpha classes."""
from official_source import current_version
import json
import re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta
from prepare_unity_profession_player_appearance import strip, binding, logs
from prepare_unity_story_playable_requests import method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/MapPlayerWeaponViews'
RECEIPT=ROOT/'assets/reference/official-map/current-map-player-weapon-views-source-manifest.json'

def verify_common_weapon(code):
    text=strip((code/'AppearanceSystem/PlayerWeapon.cs').read_text('utf-8-sig'))
    text=text.replace('using Spine.Unity;\n','').replace('using Unity.Mathematics;\n','')
    text=text.replace('public SkeletonAnimation WeaponSkeleton;','public Component WeaponSkeleton;').replace('public SkeletonGraphic WeaponSkeletonUI;','public Component WeaponSkeletonUI;').replace('ISkeletonComponent','IProfessionWeaponSkeleton')
    installed=(ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/PlayerWeapon.cs').read_text('utf8')
    start=installed.index('    private IProfessionPlayerWeaponBindings mWeaponBindings;')
    end=installed.index('\tprotected IProfessionWeaponSkeleton SkeletonComponent',start)
    text=binding(text,'\t[Inject]','\tprotected IProfessionWeaponSkeleton SkeletonComponent',installed[start:end])
    text=logs(text)
    text=text.replace('\t\tGLoggerErrorInterpolatedStringHandler message;\n\t\tbool enabled;\n','')
    for terminator in ('return;','throw;'):
        start=text.index('\t\t\tmessage = new GLoggerErrorInterpolatedStringHandler')
        end=text.index('\n\t\t\t'+terminator,start)
        text=text[:start]+text[end:]
    for before,after in {
        'AppearanceAnimUtils.GetPlayerWeaponAnimName(':'ProfessionWeaponAnimationNames.GetPlayerWeaponAnimName(WeaponBindings.Player, ',
        'SkeletonComponent.Skeleton.Skin.Name':'SkeletonComponent.SkinName',
        'SkeletonComponent.Skeleton.SetSkin(value);':'SkeletonComponent.SetSkin(value);',
        'AppearanceUtils.GetProfessionIdStr(':'WeaponBindings.Player.GetProfessionIdStr(',
        'int.Zhanshi':'(int)Profession.Zhanshi','int.Fashi':'(int)Profession.Fashi',
        'AppearanceAnimUtils.PlayAnimation(SkeletonComponent, playerWeaponAnimName, loop: true);':'SkeletonComponent.PlayAnimation(playerWeaponAnimName, loop: true);',
        'mPartEntryProvider.':'WeaponBindings.Parts.','quaternion.op_Implicit(quaternion.identity)':'Quaternion.identity',
    }.items():text=text.replace(before,after)
    def tokens(value):
        value=method(value,'public class PlayerWeapon')
        value=re.sub(r'Debug.Log(?:Error|Exception)\([^\n]*\);','',value)
        return re.sub(r'\s+','',re.sub(r'//[^\n]*','',value))
    if tokens(text)!=tokens(installed):raise ValueError('Reused common PlayerWeapon differs from the adapted current complete class')
    return dict(type='PlayerWeapon',adapted_class_tokens_sha256=sha(tokens(text).encode()),
        scope='Complete current class after existing typed SDK/profession/resource adapters; diagnostic calls excluded.')

def verify_shared_playback(code):
    original=(code/'AppearanceSystem.Runtime/AppearanceAnimUtils.cs').read_text('utf-8-sig')
    installed=(ROOT/'unity/Assets/Game/Runtime/Official/HomeFurniture/HomeWeaponAnimation.cs').read_text('utf8')
    proof={}
    for kind in ('SkeletonAnimation','SkeletonGraphic','AnimationState'):
        signature=('public static void PlayAnimation('+kind if kind!='AnimationState'
            else 'private static void SetAnimation('+kind)
        source=method(original,signature)
        target=method(installed,signature.replace('PlayAnimation(', 'PlayAnimation(IHomeWeaponAnimationBindings bindings, '))
        # Only logging changes: remove interpolated logger construction, its
        # gated string formatting and its immediately following logger call.
        source=re.sub(r'\bbool enabled;','',source)
        source=re.sub(r'GLogger\w+InterpolatedStringHandler (message\d*) = new GLogger\w+InterpolatedStringHandler[^\n]*\n\s*if \(enabled\)\s*\{[^{}]*\}\s*Log\.\w+\([^\n]*\);','',source)
        target=re.sub(r'Debug\.Log\w+\([^\n]*\);','',target)
        target=target.replace('IHomeWeaponAnimationBindings bindings, ','').replace('bindings.','')
        normalize=lambda value:re.sub(r'\s+','',value)
        if normalize(source)!=normalize(target):raise ValueError('Shared original playback differs: '+kind)
        proof[kind]=sha(normalize(source).encode())
    return proof

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code/client-source'
    names=('FollowPlayerWeapon','SkeletonRendererFade')
    inputs=source.verify_code_files([code/(name+'.cs') for name in names]+[
        code/'AppearanceSystem/PlayerWeapon.cs',code/'AppearanceSystem.Runtime/AppearanceAnimUtils.cs'])
    common_weapon=verify_common_weapon(code)
    playback=verify_shared_playback(code)
    DEST.mkdir(exist_ok=True);meta(DEST)
    for name in names:
        text=(code/(name+'.cs')).read_text('utf-8-sig')
        text=re.sub(r'(?m)^using (?:AppearanceSystem(?:\.Runtime)?|Common|Spine\.Unity);\n','',text)
        text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
        if name=='FollowPlayerWeapon':
            text=text.replace('Profession profession','int profession').replace('mProfession != Profession.None','mProfession != (int)Profession.None')
            text=text.replace('Object.op_Implicit((Object)(object)FollowTarget)','(bool)FollowTarget')
            # The reused appearance module exposes its SDK endpoint through a
            # consumed interface. This cast still requires the actual skeleton;
            # an endpoint without the original Spine contract is not accepted.
            text=text.replace('SetSkeletonRenderer(SkeletonComponent)','SetSkeletonRenderer((ISkeletonComponent)SkeletonComponent)')
            text=text.replace('((Component)SkeletonComponent).transform','SkeletonComponent.Component.transform')
        text=('// Complete selected original body; see current map-player-weapon-views receipt.\n'
            'using Zjcs.Official.EntityLifecycle;\nusing Zjcs.Official.ProfessionUI;\n'
            'using Zjcs.Official.StorySourceFade;\nusing Spine.Unity;\nusing Object = UnityEngine.Object;\n'
            +text)
        start=text.index('public class ')
        text=text[:start]+'namespace Zjcs.Official.MapPlayerWeaponViews\n{\n'+text[start:]+'\n}\n'
        target=DEST/(name+'.cs');target.write_text('\n'.join(line.rstrip() for line in text.splitlines())+'\n','utf8',newline='\n');meta(target)
    target=DEST/'Zjcs.Official.MapPlayerWeaponViews.asmdef'
    target.write_text(json.dumps(dict(name='Zjcs.Official.MapPlayerWeaponViews',autoReferenced=False,references=[
        'Zjcs.Official.EntityLifecycle','Zjcs.Official.ProfessionUI','Zjcs.Official.StorySourceFade','spine-unity','spine-csharp']),indent=2)+'\n','utf8',newline='\n');meta(target)
    for path in [Path(__file__),ROOT/'scripts/fixtures/map_player_weapon_checks.cs',
                 ROOT/'scripts/prepare_current_map_player_weapon_validation.py',
                 ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/PlayerWeapon.cs',
                 ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/ProfessionPlayerWeaponBindings.cs',
                 ROOT/'unity/Assets/Game/Runtime/Official/HomeFurniture/HomeWeaponAnimation.cs',
                 ROOT/'unity/Assets/Game/Runtime/Official/HomeFurniture/HomeWeaponAnimationBindings.cs',
                 ROOT/'unity/Assets/Game/Runtime/Offline/NativeSpine/NativeSpineAppearanceAdapter.cs',
                 ROOT/'unity/Assets/Game/Runtime/Offline/NativeSpine/NativeSpineWeaponAnimationBindings.cs',
                 ROOT/'unity/Assets/Game/Runtime/Offline/NativeSpine/NativeSpineWeaponAnimationBindings.cs.meta',
                 ROOT/'unity/Assets/Game/Runtime/Offline/NativeSpine/Zjcs.Offline.NativeSpine.asmdef',
                 ROOT/'scripts/fixtures/native_weapon_checks.cs',
                 ROOT/'scripts/prepare_current_native_weapon_validation.py',
                 ROOT/'scripts/prepare_current_island_npc_views.py',
                 ROOT/'scripts/native_spine_assets.py',
                 ROOT/'unity/Assets/Game/Runtime/Official/EntityLifecycle/MyTransform.cs',
                 ROOT/'unity/Assets/Game/Runtime/Official/StorySourceFade/CustomRendererFade.cs',
                 ROOT/'unity/Assets/Spine/Runtime/spine-unity/ISkeletonAnimation.cs',
                 ROOT/'unity/Assets/Spine/Runtime/spine-csharp/Skeleton.cs',
                 ROOT/'scripts/prepare_unity_profession_player_appearance.py',
                 ROOT/'scripts/prepare_unity_story_playable_requests.py']:
        inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in [Path(str(DEST)+'.meta'),*DEST.iterdir()] if p.is_file()}
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,common_weapon=common_weapon,
        shared_playback=playback,
        scope='Complete original FollowPlayerWeapon and SkeletonRendererFade classes. Reuses common PlayerWeapon/MyTransform/fade bases, preserves initial placement, scale subscription, actual skeleton transform flip, direction animation, duration calculation and Spine alpha. The real SkeletonAnimation adapter reuses verified complete scene/UI playback and track-setting methods; local animation resources use the existing packed/lazy endpoint. Serialized scene weapon references target the SDK adapter; UI references without a real graphic endpoint are rejected. Complete 3001 and player entry integration remain required.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
