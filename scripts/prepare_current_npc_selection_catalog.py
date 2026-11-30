"""Stage typed current NPC selector metadata and exact native image bindings."""
import argparse
import json
from pathlib import Path
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory
from prepare_partner_card_native import guid
from prepare_current_dungeon_window import native_bytes


def token(kind):
    return uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-npc-selection-catalog:' + kind).hex


def stage(work):
    work = work_directory(work)
    folder = work / 'current-npc-selection-catalog'
    folder.mkdir(exist_ok=True)
    source = OfficialSource()
    data_path = work / 'current-npc-selection-data/selection-data.json'
    image_path = work / 'current-npc-selection-images/source-manifest.json'
    icon_path = work / 'current-npc-skill-icons/source-manifest.json'
    data = json.loads(data_path.read_bytes())
    images = json.loads(image_path.read_bytes())
    icons = json.loads(icon_path.read_bytes())
    color_path = work / 'current-npc-selection-colors/source-manifest.json'
    colors = json.loads(color_path.read_bytes())
    if any(row['manifest'] != source.version for row in (data, images, icons, colors)):
        raise ValueError('Use the current official inputs for every selector resource')
    if images['data'] != identity(data_path):
        raise ValueError('Restage selector images from the exact current table snapshot')
    tables = data['tables']
    npc_ids = set(images['npc_ids'])
    level_rows = [row for row in tables['npc_level_detail'] if row['ClassId'] in npc_ids]
    profession_ids = {row['ProfessionDetailId'] for row in level_rows}
    profession_rows = [row for row in tables['npc_profession_detail'] if row['ClassId'] in profession_ids]
    skill_ids = {value for row in profession_rows for key in ('ActiveSkills', 'PassiveSkills') for value in row[key]}
    item_rows = [row for row in tables['item'] if row['ClassId'] in skill_ids]
    if {row['ClassId'] for row in item_rows} != skill_ids:
        raise ValueError('Bind all actual NPC skill definitions')
    invite, = [row for row in tables['player_robot_invite'] if row['PlayType'] == 6]
    settings = tables['game_settings']
    for row in item_rows:
        if row['RawIcon'] not in images['bindings']:
            raise ValueError('Bind the actual current NPC skill image: ' + str(row['ClassId']))
    def select(rows, fields):
        return [{key: row[key] for key in fields} for row in rows]
    native = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0), m_PrefabInstance=dict(fileID=0),
        m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1, m_EditorHideFlags=0,
        m_Script=dict(fileID=11500000, guid=token('script'), type=3), m_Name='SelectionAssets', m_EditorClassIdentifier='',
        Manifest=source.version, MaximumPlayers=invite['MaxPlayer'], DefaultSkillPlanOfInfoPanel=settings['DefaultSkillPlanOfInfoPanel'],
        SkillPlanMaxCount=settings['SkillPlanMaxCount'], ActiveSlots=settings['SkillTypes']['100'], PassiveSlots=settings['SkillTypes']['101'],
        Npcs=select([row for row in tables['npc'] if row['Id'] in npc_ids], ('Id','TravelProfession','FigureImage','SmallBgImage','NameKey')),
        Levels=select(level_rows, ('ClassId','Rank','MinLevel','MaxLevel','ProfessionDetailId')),
        Professions=select(profession_rows, ('ClassId','Profession','SkillLevelOffset','ActiveSkills','ActiveSkillRanks','PassiveSkills','PassiveSkillRanks')),
        Items=select(item_rows, ('ClassId','ItemType','Rank','Quality','CanOverlap','RawIcon','IconEffect')),
        Ranks=select(tables['skill_rank'], ('Rank','Quality','RankAddition')),
        Images=[dict(Path='Assets/Image/'+key, AssetGuid=row['address'].get('guid',row['row']['guid']), Sprite=dict(fileID=21300000,guid=row['row']['guid'],type=2))
            for key,row in sorted(images['bindings'].items())],
        ProfessionImages=[dict(Profession=row['profession'],AssetGuid=row['asset_guid'],Sprite=dict(fileID=21300000,guid=row['row']['guid'],type=2)) for row in images['professions']])
    icon_outputs = {row['path']: row for row in icons['outputs']}
    configuration, = [row for row in icons['native_adaptations'] if row['operation']=='Bind the current native ItemIcon quality-background configuration.']
    native['ItemConfig'] = configuration['pointer']
    configuration, = [row for row in icons['native_adaptations'] if row['operation']=='Bind the current native item attachment configuration and center-hint address.']
    native['AttachmentConfig'] = configuration['pointer']
    native['HintAssetGuid'] = configuration['hint_asset_guid']
    native['Colors'] = dict(fileID=4900000,guid=token('colors'),type=3)
    for field, name in (('SkillIconPrefab','ItemIconSkill'),('EmptyIconPrefab','ItemIconEmpty'),('HintPrefab','CenterHintContent')):
        prefab = 'unity/Assets/Game/Resources/NpcAdventure/UI/' + name + '.prefab'
        record = icon_outputs[prefab]
        if identity(ROOT / record['staged']['path']) != record['staged']:
            raise ValueError('Changed staged native skill icon')
        meta = ROOT / icon_outputs[prefab+'.meta']['staged']['path']
        native[field] = dict(fileID=1709254077376921, guid=guid(meta), type=3)
        # Confirm the referenced root rather than assuming a converted YAML id.
        from prepare_current_partner_native import documents
        docs = documents((ROOT / record['staged']['path']).read_text('utf-8-sig'))
        root, = [int(key) for key,row in docs.items() if 'GameObject' in row and row['GameObject']['m_Name']==name]
        native[field]['fileID'] = root
    outputs = []
    def write(relative, raw):
        target = folder / 'staged' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        outputs.append(dict(path=relative, previous=identity(ROOT / relative) if (ROOT / relative).is_file() else None, staged=identity(target)))
    script = 'unity/Assets/Game/Runtime/Official/NpcAdventureUI/NpcSelectionAssets.cs'
    fixture = ROOT / 'scripts/fixtures/current_npc_selection_assets.cs'
    write(script, fixture.read_bytes())
    write(script+'.meta', ('fileFormatVersion: 2\nguid: '+token('script')+'\n').encode())
    service_fixture = ROOT / 'scripts/fixtures/current_npc_selection_data_service.cs'
    service = 'unity/Assets/Game/Runtime/Offline/NpcAdventureUI/OfflineNpcSelectionData.cs'
    write(service, service_fixture.read_bytes())
    write(service+'.meta', ('fileFormatVersion: 2\nguid: '+token('data-service')+'\n').encode())
    resource_fixture = ROOT / 'scripts/fixtures/current_npc_selection_resources.cs'
    service = 'unity/Assets/Game/Runtime/Offline/NpcAdventureUI/OfflineNpcSelectionResources.cs'
    write(service, resource_fixture.read_bytes())
    write(service+'.meta', ('fileFormatVersion: 2\nguid: '+token('resource-service')+'\n').encode())
    icon_manager_fixture = ROOT / 'scripts/fixtures/current_npc_selection_icon_manager.cs'
    service = 'unity/Assets/Game/Runtime/Offline/NpcAdventureUI/OfflineNpcSelectionIconManager.cs'
    write(service, icon_manager_fixture.read_bytes())
    write(service+'.meta', ('fileFormatVersion: 2\nguid: '+token('icon-manager')+'\n').encode())
    color_fixture = ROOT / 'scripts/fixtures/current_npc_selection_colors.cs'
    service = 'unity/Assets/Game/Runtime/Offline/NpcAdventureUI/OfflineNpcSelectionColors.cs'
    write(service, color_fixture.read_bytes())
    write(service+'.meta', ('fileFormatVersion: 2\nguid: '+token('colors-service')+'\n').encode())
    item_context_fixture = ROOT / 'scripts/fixtures/current_npc_selection_item_context.cs'
    service = 'unity/Assets/Game/Runtime/Offline/NpcAdventureUI/OfflineNpcSelectionItemContext.cs'
    write(service, item_context_fixture.read_bytes())
    write(service+'.meta', ('fileFormatVersion: 2\nguid: '+token('item-context')+'\n').encode())
    color_data = ROOT / colors['output']['path']
    if identity(color_data) != colors['output']:
        raise ValueError('Changed current native item colors')
    relative = 'unity/Assets/Game/Resources/NpcAdventure/selection-colors.json'
    write(relative, color_data.read_bytes())
    write(relative+'.meta', ('fileFormatVersion: 2\nguid: '+token('colors')+'\nTextScriptImporter:\n  externalObjects: {}\n').encode())
    definition = 'unity/Assets/Game/Runtime/Offline/NpcAdventureUI/Zjcs.Offline.NpcAdventureUI.asmdef'
    write(definition, (json.dumps(dict(name='Zjcs.Offline.NpcAdventureUI',references=[
        'Zjcs.Official.NpcAdventureUI','Zjcs.Official.ProfessionUI','Unity.ugui']),indent=2)+'\n').encode())
    write(definition+'.meta', ('fileFormatVersion: 2\nguid: '+token('data-assembly')+'\n').encode())
    asset = 'unity/Assets/Game/Resources/NpcAdventure/SelectionAssets.asset'
    write(asset, native_bytes({11400000: dict(MonoBehaviour=native)}))
    write(asset+'.meta', ('fileFormatVersion: 2\nguid: '+token('asset')+'\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n').encode())
    official_code = source.prepared_path / 'official-code/common-source/Common'
    rules = [official_code / (name+'.cs') for name in ('NpcLevelDetailInfoParser','NpcLevelDetailGroupByIdAndRank','NpcLevelDetailInfoWrap','PlayerItemParamSkillWrap','SkillRankInfoParser','FormulaHandler')]
    source.verify_code_files(rules)
    proof = dict(manifest=source.version,apk_sha256=source.apk_sha256,generator=identity(Path(__file__).resolve()),
        script_template=identity(fixture),data_service_template=identity(service_fixture),resource_service_template=identity(resource_fixture),icon_manager_template=identity(icon_manager_fixture),color_service_template=identity(color_fixture),item_context_template=identity(item_context_fixture),colors=identity(color_path),data=identity(data_path),images=identity(image_path),icons=identity(icon_path),
        original_rules=[identity(path) for path in rules],outputs=outputs,
        scope='Typed current NPC selection/loadout tables and complete native Sprite references staged. Existing local qualification and save state are not modified. Production icon services, host binding, import/render checks and installation remain required.')
    (folder/'source-manifest.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    print('Staged typed current NPC selector catalog:',len(npc_ids),'NPCs;',len(skill_ids),'skill definitions.')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve())
