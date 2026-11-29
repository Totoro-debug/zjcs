"""Install validated native tab/layout controls and retire their old resource paths."""
import argparse
import json
from pathlib import Path
import re
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory
from conversion_provenance import verify_recorded_source
from install_current_dungeon_leave import discard_isolated_font_cache

RECEIPT=ROOT/'assets/reference/dungeon-ui/current-controls-source-manifest.json'


def install(work,refresh=False,kind='controls'):
    if kind not in ('controls','difficulty-tabs','arena-rating','reward-slot','award-row','item-icon','item-award','player-row'):raise ValueError('Select a reviewed native control family')
    receipt=ROOT/('assets/reference/dungeon-ui/current-'+kind+'-source-manifest.json')
    work=work_directory(work);folder=work/('current-dungeon-'+kind);source=OfficialSource()
    proof_path=folder/'source-manifest.json';proof=json.loads(proof_path.read_bytes())
    validation_path=folder/'validation-inputs.json';validation=json.loads(validation_path.read_bytes());result=work/('dungeon-'+kind+'-result.json')
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Current control source differs')
    if validation['source']!=identity(proof_path) or json.loads(result.read_bytes()).get('passed') is not True:raise ValueError('Validate these exact current native controls first')
    for row in (proof['generator'],validation['generator'],validation['editor'],validation['runner']):verify_recorded_source(row)
    if identity(ROOT/validation['compiled_runner']['path'])!=validation['compiled_runner'] or validation['compiled_runner']['sha256']!=validation['runner']['sha256']:
        raise ValueError('Compile the exact current native-control runner')
    if proof.get('binding_generator'):verify_recorded_source(proof['binding_generator'])
    if kind=='item-award':
        from prepare_current_dungeon_item_award import verify_current_port
        if proof.get('controller_compatibility')!=verify_current_port():raise ValueError('Current original award controller changed')
    recovery_record=None
    if kind in ('award-row','item-icon','item-award','player-row'):
        recovered_path=work/('current-dungeon-player-row-native/source-manifest.json' if kind=='player-row' else 'current-dungeon-result-window-native/source-manifest.json');recovered=json.loads(recovered_path.read_bytes())
        if recovered['manifest']!=source.version or recovered['apk_sha256']!=source.apk_sha256:raise ValueError('Use the current recovered result-window roots')
        verify_recorded_source(recovered['generator'])
        for row in recovered['prefabs']:
            if identity(recovered_path.parent/row['output'])['sha256']!=row['output_sha256']:raise ValueError('Recovered current result-window root changed')
        recovery_record=dict(source=identity(recovered_path),generator=recovered['generator'],prefabs=recovered['prefabs'])
        if kind=='player-row':
            expected={key for row in recovered['prefabs'] for key in row['pendingBindings']}
            bound={row['original'] for row in proof['native_adaptations'] if row['kind']=='External current award-slot component'}
            if expected!=bound:raise ValueError('Bind every unresolved current external component explicitly')
            for row in proof['native_adaptations']:
                for key in ('target','asset','material','catalog'):
                    if key in row and identity(ROOT/row[key]['path'])!=row[key]:raise ValueError('Current typed player dependency changed')

    binding=None
    if kind in ('reward-slot','award-row','item-icon','item-award','player-row'):
        binding_path=folder/'bindings-source-manifest.json';binding=json.loads(binding_path.read_bytes())
        if validation.get('bindings')!=identity(binding_path):raise ValueError('Validate the current award-slot view bindings first')
        for row in (binding['generator'],binding['mapper']):verify_recorded_source(row)
    if validation.get('native_host_context'):
        row=validation['native_host_context']['source']
        if identity(ROOT/row['path'])!=row:raise ValueError('Current native tab host layout changed')
    for row in validation.get('reference') or []:
        if row['source']['path'].startswith('scripts/'):verify_recorded_source(row['source'])
        else:source.verify_code_files([ROOT/row['source']['path']])
        if identity(ROOT/row['compiled']['path'])!=row['compiled']:raise ValueError('Current original comparison input changed')
        if row.get('operation','').startswith('Unmodified') and row['compiled']['sha256']!=row['source']['sha256']:
            raise ValueError('Compile the unmodified current original node source')
    for row in validation['runtime']:
        if identity(ROOT/row['source']['path'])!=row['source'] or identity(ROOT/row['compiled']['path'])!=row['compiled'] or row['source']['sha256']!=row['compiled']['sha256']:
            raise ValueError('Actual compiled control port differs')
    for row in validation.get('consumers',[]):
        if identity(ROOT/row['path'])!=row:raise ValueError('Validated current award-row consumer changed')
    for row in validation['outputs']:
        if row['path'].endswith('/Assets/Official/Dungeons/Confirmation/LanguageFont.asset') and identity(ROOT/row['path'])!=row:
            discard_isolated_font_cache(work,json.loads((receipt.parent/'current-leave-source-manifest.json').read_bytes()),row)
        if identity(ROOT/row['path'])!=row:raise ValueError('Validated control dependency changed: '+row['path'])
    original=[source.prepared_path/'official-code/client-source'/name for name in ('LayoutElementClamper.cs','UnityEngine.UI.Ext/TabItem.cs','UnityEngine.UI.Ext/TabAnimatorTransition.cs','UnityEngine.UI.Ext/TabGroup.cs')]
    if kind=='difficulty-tabs':
        original.extend(source.prepared_path/'official-code/client-source'/(name+'.cs') for name in
            ('TipDotDailyDungeonAchievementConditionNode','TipDotDailyDungeonCanUnlockDifficultyConditionNode','TipDotDailyDungeonFreeCountCondtionNode'))
    if kind=='reward-slot':original.append(source.prepared_path/'official-code/client-source/DailyDungeonEquipAward.cs')
    if kind=='player-row':
        original.extend(source.prepared_path/'official-code/client-source'/(name+'.cs') for name in ('DailyDungeonEndPanelItem','DailyDungeonChestUI','ScrollRectAutoScroll'))
        original.append(source.prepared_path/'official-code/launch-source/AnimationSoundPlayer.cs')
    if kind=='item-award':original.append(source.prepared_path/'official-code/client-source/ItemAwardIcon.cs')
    if kind=='item-icon':original.extend(source.prepared_path/'official-code/client-source'/(name+'.cs') for name in ('ItemProgress','ItemIconAttachment'))
    if kind=='award-row':original.append(source.prepared_path/'official-code/client-source/AwardPanelItem.cs')
    if kind=='arena-rating':
        original.append(source.prepared_path/'official-code/client-source/ArenaOpponentCombatRatingInfo.cs')
        formatter=source.prepared_path/'official-code/framework-firstpass-source/Framework/CultureNumberArg.cs'
        original.append(formatter)
        port=ROOT/'unity/Assets/Game/Runtime/Official/World/NativeLabelUI/Framework/CultureNumberArg.cs'
        official_body=formatter.read_text('utf-8-sig').split('public sealed class CultureNumberArg',1)[1]
        port_body=port.read_text('utf-8-sig').split('public sealed class CultureNumberArg',1)[1].rstrip()
        if not port_body.endswith('}') or re.sub(r'\s','',port_body[:-1])!=re.sub(r'\s','',official_body):
            raise ValueError('Review the current original compact-number argument before reusing its port')
        compiled_formatter=work/'movement-effects-unity'/port.relative_to(ROOT/'unity')
        if compiled_formatter.read_bytes()!=port.read_bytes():raise ValueError('Compile the actual compact-number argument port')
    source.verify_code_files(original)
    if not refresh:
        canonical={}
        families=['current-room','current-window','current-fragments','current-leave','current-purchase']
        if kind in ('difficulty-tabs','arena-rating','reward-slot','award-row','item-icon','item-award','player-row'):families.append('current-controls')
        for name in families:
            document=json.loads((receipt.parent/(name+'-source-manifest.json')).read_bytes())
            for row in document['installed_outputs']:
                if row['path'].endswith('.meta') and (ROOT/row['path'][:-5]).is_file():
                    tokens=re.findall(r'^guid: ([a-f0-9]{32})$',(ROOT/row['path']).read_text(),re.M)
                    if tokens:canonical[tokens[0]]=row['path'][:-5]
        rows={r['path']:r for r in proof['outputs']};selected=[];reused=[]
        for row in proof['outputs']:
            if row['path'].endswith('.meta'):continue
            meta=rows[row['path']+'.meta'];token,=re.findall(r'^guid: ([a-f0-9]{32})$',(ROOT/meta['staged']['path']).read_text(),re.M)
            if token in canonical and row['path']!=canonical[token]:
                target=ROOT/canonical[token]
                if target.read_bytes()!=(ROOT/row['staged']['path']).read_bytes():raise ValueError('Shared current control dependency differs')
                reused.append(dict(path=row['path'],canonical=identity(target),guid=token))
            else:selected.extend((row,meta))
        if binding:selected.append(binding['output'])
        for row in selected:
            if identity(ROOT/row['staged']['path'])!=row['staged']:raise ValueError('Current staged control changed')
            target=ROOT/row['path']
            if row['previous'] is None:
                if target.exists():raise ValueError('Preserve existing control dependency: '+row['path'])
            elif identity(target)!=row['previous']:raise ValueError('Preserve another session change: '+row['path'])
        if kind=='player-row':
            retire=[identity(ROOT/(path+suffix)) for path in ('unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/Prefabs/UI/DailyDungeon/DailyDungeonEndPanelItem.prefab','unity/Assets/Game/Resources/Dungeons/UI/884_156692/DailyDungeonEndPanelItem.prefab') for suffix in ('','.meta')]
        elif kind=='item-award':
            retire=[identity(ROOT/('unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/Prefabs/UI/Item/ItemAwardIcon.prefab'+suffix)) for suffix in ('','.meta')]
        elif kind=='item-icon':
            retire=[identity(ROOT/('unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/Prefabs/UI/Item/ItemIcon.prefab'+suffix)) for suffix in ('','.meta')]
        elif kind=='award-row':
            retire=[identity(ROOT/('unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/Prefabs/UI/Award/AwardPanelItem.prefab'+suffix)) for suffix in ('','.meta')]
        else:retire=[identity(ROOT/('unity/Assets/Game/Resources/Dungeons/UI/884_156692/'+p['name']+'.prefab'+suffix)) for p in proof['prefabs'] for suffix in ('','.meta')]
        if kind=='reward-slot':
            retire.extend(identity(ROOT/('unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/Prefabs/UI/DailyDungeon/DailyDungeonEndPaneAwardlItem.prefab'+suffix)) for suffix in ('','.meta'))
        folders=set();base=ROOT/'unity/Assets/Official/Dungeons'
        for row in selected:
            parent=(ROOT/row['path']).parent
            while parent.is_relative_to(base) and parent!=base:
                if not Path(str(parent)+'.meta').is_file():folders.add(parent)
                parent=parent.parent
        for row in selected:
            target=ROOT/row['path'];target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/row['staged']['path']).read_bytes())
        metadata=[]
        for target in sorted(folders):
            meta=Path(str(target)+'.meta');token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-folder:'+target.relative_to(ROOT).as_posix()).hex
            meta.write_bytes(('fileFormatVersion: 2\nguid: '+token+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode());metadata.append(identity(meta))
        runtime=[]
        if kind=='difficulty-tabs':
            for name in ('TipDotDailyDungeonAchievementConditionNode','TipDotDailyDungeonCanUnlockDifficultyConditionNode','TipDotDailyDungeonFreeCountCondtionNode'):
                code=ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI'/(name+'.cs');runtime.extend((identity(code),identity(Path(str(code)+'.meta'))))
        if kind=='arena-rating':
            code=ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/ArenaOpponentCombatRatingInfo.cs';runtime.extend((identity(code),identity(Path(str(code)+'.meta'))))
        if kind=='reward-slot':
            for name in ('DailyDungeonResultAwardSlotAdapter','DailyDungeonResultPlayerRowAdapter'):
                code=ROOT/'unity/Assets/Game/Runtime/Presentation/Home'/(name+'.cs');runtime.extend((identity(code),identity(Path(str(code)+'.meta'))))
        if kind=='player-row':
            runtime.extend(validation['consumers'])
            for name in ('Presentation/Home/DailyDungeonResultPlayerRowAdapter.Native.cs','Presentation/Home/OfficialDungeonResultChestView.cs','Official/ProfessionUI/AnimationSoundPlayer.cs'):
                code=ROOT/'unity/Assets/Game/Runtime'/name;runtime.extend((identity(code),identity(Path(str(code)+'.meta'))))
        if kind=='item-award':
            runtime.extend(validation['consumers'])
            code=ROOT/'unity/Assets/Game/Runtime/Official/HomeAwardUI/HomeAwardIcon.cs';runtime.extend((identity(code),identity(Path(str(code)+'.meta'))))
        if kind=='item-icon':
            runtime.extend(validation['consumers'])
            for name in ('DailyDungeonResultItemIconAdapter.cs','DailyDungeonResultItemIconAdapter.Visuals.cs'):
                code=ROOT/'unity/Assets/Game/Runtime/Presentation/Home'/name;runtime.extend((identity(code),identity(Path(str(code)+'.meta'))))
        if kind=='award-row':
            runtime.extend(validation['consumers'])
            code=ROOT/'unity/Assets/Game/Runtime/Official/BattleResultUI/AwardPanelItem.cs';runtime.extend((identity(code),identity(Path(str(code)+'.meta'))))
        installed=dict(proof,original_code=[identity(p) for p in original],reused=reused,validation=identity(validation_path),validation_result=identity(result),
            installation_generator=identity(Path(__file__).resolve()),installed_outputs=[identity(ROOT/r['path']) for r in selected]+metadata+runtime,retire=retire,retired=False)
        if binding:installed['bindings']=binding
        if recovery_record:installed['recovered_result_roots']=recovery_record
        receipt.write_bytes((json.dumps(installed,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
        print('Installed current native controls. Delete the superseded resource pairs before importing the main project.',flush=True)
        return
    installed=json.loads(receipt.read_bytes())
    if any((ROOT/r['path']).exists() for r in installed['retire']):raise ValueError('Retire the replaced control assets first')
    for row in installed['installed_outputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Installed current control changed')
    installed['retired']=True;installed['installation_generator']=identity(Path(__file__).resolve())
    installed['validation']=identity(validation_path);installed['validation_result']=identity(result)
    installed['scope']='Current native information button and team-invite tab installed at generic paths with their existing GUIDs. Full hierarchy/component import, layout limits, process-local pointer clicks, grouped selection/callbacks, original animator states and rendering passed. Difficulty-tab achievement graph migration remains separate.'
    if kind=='difficulty-tabs':
        installed['scope']='Current native difficulty-tab templates, complete serialized graph dependencies and three original dungeon condition-node ports installed at generic paths. Native hierarchy/managed types, grouped selection animations and four renders passed. Predicates, query arguments/order, event filters, subscriptions, retained data and clone independence were compared with the verified unmodified current original client sources. Live entry-page graph ownership remains with its host migration.'
    if kind=='arena-rating':
        installed['scope']='Current native opponent combat-rating widget and original compact-number text update installed at a generic path. Full hierarchy/component import, source number formatting, repeated refresh, unused rank argument and rendering passed. Original prototype visibility is preserved; a separate isolated render explicitly enables the number slot for inspection. Arena host migration remains separate.'
    if kind=='reward-slot':
        installed['scope']='Current native settlement award-slot hierarchy, serialized local-host bindings and original show/open animation installed at a generic path. Native fields and current shared view fields, animation playback/event order and released icon callback were checked in an isolated process. The actual settlement consumer loads this generic prefab. Chest, shared item-icon and complete result-window migration remain separate.'
    if kind=='award-row':
        installed['scope']='Complete current ordinary reward-row hierarchy, typed existing AwardPanelItem port, current shared presentation bindings and original show animation installed at a generic path. Native serialized fields, actual show/hide, repeated-show guard, pool reset and rendering passed. Daily-dungeon and NPC-adventure result consumers use this generic resource and its original Show method. Shared item-icon and complete result-window migration remain separate.'
    if kind=='player-row':
        installed['scope']='Complete current settlement player-row hierarchy, typed local row/chest fields, current external award-slot component, native portrait dye material and original sound-event controller installed at generic paths. Native import/managed color states, name lifecycle, current chest sequence and callbacks, actual typed slot creation, two/five staggered award displays, drag threshold, exact animation sound IDs and rendering passed. Profile generation, playable/audio payload services and the complete result window remain separately owned by their hosts.'
    if kind=='item-award':
        installed['scope']='Complete current ItemAwardIcon hierarchy, full shared HomeAwardIcon controller and original managed state references installed at a generic path. Current original controller body compatibility, typed anchor/proxy/text fields, state visibility, actual shared item consumer, pooled show/hide composition and rendering passed. Existing local dungeon and NPC-adventure hosts continue supplying their own reward data; full result-window migration remains separate.'
    if kind=='item-icon':
        installed['scope']='Complete current shared ItemIcon hierarchy and existing original progress/attachment ports installed at a generic path. Native serialized state references, shared view bindings, actual local visual consumer, count/type/preview branches, repeated refresh and rendering passed. Host data lookup remains validated by main-project compilation; complete result-window migration remains separate.'
    receipt.write_bytes((json.dumps(installed,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    if kind=='player-row':
        chest_path=receipt.parent/'current-chests-source-manifest.json';chests=json.loads(chest_path.read_bytes())
        chests['compatible_live_host']=identity(ROOT/'unity/Assets/Game/Resources/Dungeons/UI/DailyDungeonEndPanelItem.prefab')
        chests['current_player_row_provider']=dict(source=receipt.relative_to(ROOT).as_posix(),validation_result=installed['validation_result'])
        chest_path.write_bytes((json.dumps(chests,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    image_path=receipt.parent/'current-images-source-manifest.json';images=json.loads(image_path.read_bytes());existing={r['path'] for r in images['outputs']}
    changed={r['path']:r for r in installed['installed_outputs']}
    for row in images['outputs']:
        if row['path'] in changed:row.update(changed[row['path']])
    for row in installed['installed_outputs']:
        if row['path'].endswith('.prefab') and row['path'] not in existing:images['outputs'].append(row)
    image_path.write_bytes((json.dumps(images,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    if kind in ('reward-slot','award-row','item-icon','item-award','player-row'):
        for name in ('daily-dungeon-result-ui-source-manifest.json','daily-dungeon-result-bindings-source-manifest.json'):
            path=receipt.parent/name;document=json.loads(path.read_bytes())
            document.setdefault('current_resource_replacements',{})['DailyDungeonEndPanelItem' if kind=='player-row' else 'ItemAwardIcon' if kind=='item-award' else 'ItemIcon' if kind=='item-icon' else 'AwardPanelItem' if kind=='award-row' else 'DailyDungeonEndPaneAwardlItem']=receipt.relative_to(ROOT).as_posix()
            path.write_bytes((json.dumps(document,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    from prepare_current_dungeon_images import refresh_consumers
    refresh_consumers();print('Finalized current native control resources.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    parser.add_argument('--refresh-consumers',action='store_true');parser.add_argument('--kind',choices=('controls','difficulty-tabs','arena-rating','reward-slot','award-row','item-icon','item-award','player-row'),default='controls')
    args=parser.parse_args();install(args.work.resolve(),args.refresh_consumers,args.kind)
