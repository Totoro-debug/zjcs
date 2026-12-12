"""Recover the exact current Map10 player prefab (class 3001) and its references."""
from official_source import current_version
import argparse, hashlib, json
from pathlib import Path
from official_apk import ROOT
from official_manifest import read_asset_manifest
from native_spine_assets import sha, identity
from prepare_current_island_map_root import IslandRootBinding
from prepare_current_island_npc_views import IslandNpcRecovery
from home_native_assets import write_staged_assets, verify_staged_asset_references, install_staged_assets

RECEIPT = ROOT / 'assets/reference/official-map/current-island-player-prefab-source-manifest.json'
DEST = ROOT / 'unity/Assets/Official/World/Shared/NativeIslandPlayerCurrent/Resources/IslandPlayer'

class PlayerBinding(IslandRootBinding):
    def register_scripts(self):
        super().register_scripts()
        official = ROOT / 'unity/Assets/Game/Runtime/Official'
        assembly = official / 'MapCharacterEffects/Zjcs.Official.MapCharacterEffects.asmdef'
        for managed_name in ('MoveEffectProviderDefault','MoveEffectProviderForMoveType'):
            path = official / 'MapCharacterEffects' / (managed_name + '.cs')
            self.managed_types[managed_name] = dict(target=dict(**{'class':managed_name}, ns='Zjcs.Official.MapCharacterEffects', asm='Zjcs.Official.MapCharacterEffects'), source=path)
            for file in (path, assembly): self.inputs[file.relative_to(ROOT).as_posix()] = sha(file.read_bytes())
        path=official/'MapUniformFloat/ECCharacterUniformFloatMovementTargetView.cs'
        assembly=official/'MapUniformFloat/Zjcs.Official.MapUniformFloat.asmdef'
        self.managed_types['ECCharacterUniformFloatMovementTargetView']=dict(target=dict(
            **{'class':'ECCharacterUniformFloatMovementTargetView'},ns='Zjcs.Official.MapUniformFloat',asm='Zjcs.Official.MapUniformFloat'),source=path)
        for file in (path,assembly):self.inputs[file.relative_to(ROOT).as_posix()]=sha(file.read_bytes())
        path=official/'CharacterAppearPlayables/ECCharacterAppearPlayableHandler.cs'
        assembly=official/'CharacterAppearPlayables/Zjcs.Official.CharacterAppearPlayables.asmdef'
        self.managed_types['ECCharacterAppearPlayableHandler']=dict(target=dict(
            **{'class':'ECCharacterAppearPlayableHandler'},ns='Zjcs.Official.CharacterAppearPlayables',asm='Zjcs.Official.CharacterAppearPlayables'),source=path)
        for file in (path,assembly):self.inputs[file.relative_to(ROOT).as_posix()]=sha(file.read_bytes())
        self.register_current_shared_views(official)
        from prepare_current_map_character_extenders import convert as extender
        name='ECMapCharacterExtendSupporterView';folder='MapCharacterExtenders'
        original=self.recovery.apk.source.prepared_path/'official-code/client-source'/(name+'.cs');path=official/folder/(name+'.cs')
        self.inputs.update(self.recovery.apk.source.verify_code_files([original]))
        if extender(name,original.read_text('utf-8-sig'))!=path.read_text('utf8'):raise ValueError('Current complete character extender differs')
        self.managed_types[name]=dict(target=dict(**{'class':name},ns='Zjcs.Official.'+folder,asm='Zjcs.Official.'+folder),source=path)
        for p in (path,official/folder/('Zjcs.Official.'+folder+'.asmdef'),ROOT/'scripts/prepare_current_map_character_extenders.py'):
            self.inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
        from prepare_current_map_character_action_provider import convert as action_provider
        name='ECMapCharacterActionProviderView';folder='MapCharacterActions'
        original=self.recovery.apk.source.prepared_path/'official-code/client-source'/(name+'.cs');path=official/folder/(name+'.cs')
        self.inputs.update(self.recovery.apk.source.verify_code_files([original]))
        if action_provider(original.read_text('utf-8-sig'))!=path.read_text('utf8'):raise ValueError('Current complete character action provider differs')
        self.managed_types[name]=dict(target=dict(**{'class':name},ns='Zjcs.Official.'+folder,asm='Zjcs.Official.'+folder),source=path)
        for p in (path,official/folder/('Zjcs.Official.'+folder+'.asmdef'),ROOT/'scripts/prepare_current_map_character_action_provider.py'):
            self.inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
        from prepare_current_character_honor_playables import convert as honor
        folder='CharacterHonorPlayables'
        for name in ('ECHonorTitlePlayableProviderView','ECCharacterHonorTitlePlayableHandler'):
            original=self.recovery.apk.source.prepared_path/'official-code/client-source'/(name+'.cs');path=official/folder/(name+'.cs')
            self.inputs.update(self.recovery.apk.source.verify_code_files([original]))
            if honor(name,original.read_text('utf-8-sig'))!=path.read_text('utf8'):raise ValueError('Current complete honor playable differs: '+name)
            self.managed_types[name]=dict(target=dict(**{'class':name},ns='Zjcs.Official.'+folder,asm='Zjcs.Official.'+folder),source=path)
            for p in (path,official/folder/('Zjcs.Official.'+folder+'.asmdef'),ROOT/'scripts/prepare_current_character_honor_playables.py'):
                self.inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
        from prepare_current_entity_radar_view import convert as radar
        name='ECMapControllerEntityRadarView';folder='EntityRadar'
        original=self.recovery.apk.source.prepared_path/'official-code/client-source'/(name+'.cs');path=official/folder/(name+'.cs')
        self.inputs.update(self.recovery.apk.source.verify_code_files([original]))
        if radar(name,original.read_text('utf-8-sig'))!=path.read_text('utf8'):raise ValueError('Current complete managed radar differs')
        self.managed_types[name]=dict(target=dict(**{'class':name},ns='Zjcs.Official.EntityRadar',asm='Zjcs.Official.EntityRadar'),source=path)
        for p in (path,official/folder/'Zjcs.Official.EntityRadar.asmdef',ROOT/'scripts/prepare_current_entity_radar_view.py'):
            self.inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
        from prepare_current_map_character_waiting import convert as waiting
        folder='MapCharacterWaiting';name='ECMapCharacterActionWaitingIconView'
        original=self.recovery.apk.source.prepared_path/'official-code/client-source'/(name+'.cs');path=official/folder/(name+'.cs')
        self.inputs.update(self.recovery.apk.source.verify_code_files([original]))
        if waiting(name,original.read_text('utf-8-sig'))!=path.read_text('utf8'):raise ValueError('Current complete waiting-icon view differs')
        self.managed_types[name]=dict(target=dict(**{'class':name},ns='Zjcs.Official.'+folder,asm='Zjcs.Official.'+folder),source=path)
        for p in (path,official/folder/('Zjcs.Official.'+folder+'.asmdef'),ROOT/'scripts/prepare_current_map_character_waiting.py'):
            self.inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
        scripts = {
            'MapCharacterActionWaitingIconSprite': 'MapCharacterWaiting',
            'MapCharacterExtendSupporterForSlideArrow': 'MapCharacterExtenders',
            'PlayerBubbleController': 'PlayerBubbles',
            'PlayerBubbleHandlerBehaviour': 'PlayerBubbles',
            'PlayerBubbleHandlerChatMap': 'PlayerBubbles',
            'MapMePlayerLowHpShowHpSlider': 'HomePlayerPanelUI',
            'PlayerIconMeHpSliderEffect': 'HomePlayerPanelUI',
            'HpSliderEffectMap': 'BattleUnitUI',
            'PlayerIconStatus': 'TeamUI',
            'FriendshipInfo': 'TeamUI',
            'SpriteSlider': 'TeamUI',
            'PlayerIcon': 'TeamUI',
            'PlayerIconOther': 'TeamUI',
            'MapCharacterMoveEffectSupport': 'MapCharacterEffects',
            'TransformLocker': 'MapCharacterEffects',
            'TerrainStepEffect': 'MapCharacterEffects',
            'MapCharacterUniformFloatMovementTargetSupport': 'MapUniformFloat',
            'PreviewTool': 'EntityViews',
            'FollowPlayerWeapon': 'MapPlayerWeaponViews',
            'SkeletonRendererFade': 'MapPlayerWeaponViews',
            'MyWorldMapCharacter': 'MapCharacterViews',
            'MyCharacter': 'EntityClientComponents', 'MyActionAgent': 'EntityClientComponents',
            'MyProp': 'EntityClientComponents', 'MyLevel': 'EntityClientComponents',
            'MyGridMover': 'EntityClientComponents', 'MyMapRegionStatus': 'EntityClientComponents',
            'MyVisibilityCustom': 'EntityClientComponents', 'MyMapStatusAgent': 'EntityClientComponents',
            'MyNpcFollowerController': 'EntityClientComponents', 'ColliderEntityInputRedirectSupporter': 'MapRootViews',
            'SpriteRendererList': 'StorySourceFade', 'AppearanceMecanim': 'CombatAppearance',
            'AppearanceSystem.Runtime.AppearanceMecanim': 'CombatAppearance',
            'AppearanceSystem.Runtime.AppearanceCharacter': 'CombatAppearance',
            'AppearanceSystem.Runtime.PlayerAnimatorAppearance': 'CombatAppearance',
            'AppearanceSystem.PlayerAnimatorAppearance': 'CombatAppearance',
            'AppearanceSystem.Runtime.AppearanceSkinClip': 'ProfessionUI',
            'AppearanceSystem.AppearanceSkinClip': 'ProfessionUI',
            'AppearanceSystem.Runtime.AppearanceRendererLite': 'ProfessionUI',
            'AppearanceSystem.Runtime.AppearanceRendererPartHandler': 'ProfessionUI',
            'AppearanceCharacter': 'CombatAppearance', 'PlayerAnimatorAppearance': 'CombatAppearance',
            'AppearanceRendererPartHandler': 'ProfessionUI', 'AppearanceSkinClip': 'ProfessionUI',
            'AttachmentFollower': 'BattleSpinePlayables', 'PlayerIconMe': 'ProfessionUI',
            'MyPlayableAttachToBone': 'StoryAttachment',
            'MyEquipAgent': 'MapCharacterEquipment',
            'WorldPlayerInput': 'WorldPlayerInput',
            'MyCharacterShallowEffect': 'MapCharacterEffects',
            'GameFramework.MyPlayableApplyObj': 'StoryPlayables',
            'GameFramework.MyPlayable': 'StoryPlayables',
            'GameFramework.ApplyBySource': 'StoryPlayables',
            'GameFramework.ApplyEnableOnPlay': 'StoryPlayables',
            'ApplyInitOnSourceFadeOut': 'StorySourceFade',
            'ApplyInitOnSourceFadeIn': 'StorySourceFade',
            'PlayerInfoUI': 'ProfessionUI', 'SlicedFilledRender': 'World/Map13EntityRendering',
            'BattleHpBloodEffect': 'BattleUnitUI', 'MySizeCfg': 'StoryFollowBone',
        }
        for name, folder in scripts.items():
            local_name = name.rsplit('.', 1)[-1]
            path = official / folder / (local_name + '.cs')
            if name=='PlayerIconOther':path=official/'TeamUI/TeamPlayerIconOther.cs'
            if name=='PlayerIcon':path=official/'TeamUI/TeamPlayerIcon.cs'
            if path.is_file():
                from home_native_prefab import register_script
                register_script(self, name, path)

    def register_current_shared_views(self, official):
        from prepare_current_map_character_views import convert as character
        from prepare_current_map_character_effects import convert as effects
        from prepare_unity_story_playable_requests import method
        import re
        source=self.recovery.apk.source;code=source.prepared_path/'official-code'
        for name,folder,convert in (('ECWorldMapCharacterView','MapCharacterViews',character),('ECCharacterShallowEffectView','MapCharacterEffects',effects)):
            original=code/'client-source'/(name+'.cs');path=official/folder/(name+'.cs')
            self.inputs.update(source.verify_code_files([original]))
            if convert(name,original.read_text('utf-8-sig'))!=path.read_text('utf8'):raise ValueError('Reused complete current player view differs: '+name)
            assembly=official/folder/('Zjcs.Official.'+folder+'.asmdef')
            self.managed_types[name]=dict(target=dict(**{'class':name},ns='Zjcs.Official.'+folder,asm='Zjcs.Official.'+folder),source=path)
            for file in (path,assembly):self.inputs[file.relative_to(ROOT).as_posix()]=sha(file.read_bytes())
        for name in ('StateAnimatorConfig','StateAnimatorData'):
            original=code/'framework-source'/(name+'.cs');path=official/'PartnersUI'/(name+'.cs')
            self.inputs.update(source.verify_code_files([original]))
            expected=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',original.read_text('utf-8-sig')).replace('StateConfigValue','WorldStateConfigValue').replace('IStateConfig','IWorldStateConfig').replace('switch (parameterType - 1)','switch ((int)parameterType - 1)')
            norm=lambda v:re.sub(r'\s+','',v)
            signature='public class '+name
            if norm(method(expected,signature))!=norm(method(path.read_text('utf8'),signature)):raise ValueError('Reused complete current animator configuration differs: '+name)
            self.inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
        path=official/'PartnersUI/StateAnimatorConfig.cs';assembly=official/'PartnersUI/Zjcs.Official.PartnersUI.asmdef'
        self.inputs[assembly.relative_to(ROOT).as_posix()]=sha(assembly.read_bytes())
        self.managed_types['StateAnimatorConfig']=dict(target=dict(**{'class':'StateAnimatorConfig'},ns='Zjcs.Official.PartnersUI',asm='Zjcs.Official.PartnersUI'),source=path)
        for module in ('prepare_current_map_character_views.py','prepare_current_map_character_effects.py'):
            p=ROOT/'scripts'/module;self.inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())

def prepare(work):
    work=work.resolve()
    if work.parent != ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file(): raise ValueError('Owned validation workspace required')
    recovery=IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_ecentity_map_maproot_maproot_10.bundle')
    binding=PlayerBinding(work,recovery=recovery,allow_checkpoint=True); apk=recovery.apk
    index=apk.asset('config_ec','/index.g.txt'); directories=json.loads(index.read().m_Script)
    directory,=[d for d,classes in directories.items() if 3001 in classes]
    path='Assets/Prefabs/EcEntity/'+directory+'/3001.prefab'
    rows=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive)); row,=[r for r in rows if r['path']==path]
    try:
        result=binding.bind_prefab(row)
    except ValueError:
        pending = recovery.outputs[-1][2]['unresolved']
        if not pending or any(v['type'] != 'GameObject' for v in pending.values()): raise
        # Remove the failed 3001 attempt before recovering its dependencies.
        # Popping afterwards would discard the last successfully recovered prefab.
        recovery.outputs.pop(); recovery.proof['prefabs'].pop()
        # These are original prefab GameObjects in separately cached share CABs.
        # Recover each exact prefab through the same NativeSpineBinding path and
        # use its converted root pointer to satisfy the 3001 reference.
        bound_playables = {}
        for key in pending:
            original = binding.original(key)
            name = original.read().m_Name
            matches = []
            candidates = list(rows)
            share_bundles = {
                '22021_slide_playable': 'defaultpackage_share_5a245693042bfefc48f196f0a4e1e6fe.bundle',
                '22021_run_playable': 'defaultpackage_share_e80258fa9dbb7f62767ace220b4e65b7.bundle',
                '22021_die_playable': 'defaultpackage_share_1812bd0f6bf2c2478ddbb0f725c141da.bundle',
                'player_enter_playable': 'defaultpackage_share_d4ea6142c2fe3480a8216e9353e288ff.bundle',
            }
            if name in share_bundles:
                candidates.append(dict(bundle=share_bundles[name], path='Assets/Prefabs/Playables/EC/ActionWorld/' + name + '.prefab', guid=''))
            for candidate in candidates:
                if not candidate['path'].casefold().endswith('/' + name.casefold() + '.prefab'):
                    continue
                roots = [ptr.deref() for path_name, ptr in apk.container(candidate['bundle'])
                         if path_name.casefold() == candidate['path'].casefold()
                         and ptr.deref().type.name == 'GameObject']
                if len(roots) == 1 and roots[0].read().m_Name == name and identity(roots[0]) == key:
                    matches.append((candidate, roots[0]))
            if len(matches) != 1:
                raise ValueError('Original player playable prefab is not uniquely located: ' + name)
            selected = binding.bind_prefab(matches[0][0])
            bound_playables[key] = selected['pointer']
        recovery.prefab_bindings.update(bound_playables)
        result=binding.bind_prefab(row)
    binding.resolve_all(); remap={token:hashlib.md5(('zjcs:island-player:'+apk.version+':'+token).encode()).hexdigest() for _,token,_ in binding.queue}
    def rewrite(v):
        if isinstance(v,dict): return {k:remap.get(x,x) if k=='guid' and isinstance(x,str) else rewrite(x) for k,x in v.items()}
        if isinstance(v,list): return [rewrite(x) for x in v]
        return v
    binding.queue=[(p,remap[t],rewrite(d)) for p,t,d in binding.queue]
    staged=work/'island-player-assets'; outputs=write_staged_assets(binding.queue,staged); refs=verify_staged_asset_references(staged,outputs,binding.script_sources)
    for p in (Path(__file__),ROOT/'scripts/prepare_current_island_map_root.py',ROOT/'scripts/prepare_current_island_npc_views.py',ROOT/'scripts/prepare_current_island_player_prefab_validation.py',ROOT/'scripts/fixtures/current_island_player_prefab_checks.cs',ROOT/'assets/reference/official-map/current-island-map-root-source-manifest.json'):
        binding.inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    proof=dict(manifest=apk.version,classId=3001,originalPath=path,inputs=binding.inputs,native_scripts=binding.script_sources,managed_bindings=binding.managed_bindings,recovery=recovery.proof,staged_outputs=outputs,references=refs,scope='Exact current Map10 player prefab and source reference closure; formal player presentation and entry still require integration.')
    (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n'); apk.close(); print('Staged exact player prefab',len(outputs),flush=True)

def install(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    proof=json.loads((work/RECEIPT.name).read_bytes())
    if proof['manifest']!=current_version():raise ValueError('Pinned current player source required')
    for p,h in proof['inputs'].items():
        if sha((ROOT/p).read_bytes())!=h:raise ValueError('Changed native player source '+p)
    proof['installed_outputs']=install_staged_assets(work,work/'island-player-assets',proof['staged_outputs'],DEST,'current-island-player')
    # Include the containing module folders as well as the resource subtree.
    folder=DEST.parent
    while folder!=ROOT/'unity/Assets/Official/World/Shared':
        from prepare_current_map_root_views import meta
        if not Path(str(folder)+'.meta').exists():meta(folder)
        p=Path(str(folder)+'.meta');proof['installed_outputs'][p.relative_to(ROOT).as_posix()]=sha(p.read_bytes());folder=folder.parent
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n');print('Installed complete native player prefab',len(proof['installed_outputs']),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--workspace',type=Path,required=True);p.add_argument('--install',action='store_true');a=p.parse_args();(install if a.install else prepare)(a.workspace)
