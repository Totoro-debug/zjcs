"""Verify current shared icon declarations and the selected NPC-only base-icon scope."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path
from official_apk import Apk, ROOT
from official_source import OfficialSource
from official_tables import Constructors
from prepare_current_battle_hud import identity, work_directory
from verify_current_npc_skill_grid import declaration
from verify_current_npc_empty_icon import verify as verify_empty


def prepare(work):
    work=work_directory(work)
    source=OfficialSource()
    code=source.prepared_path/'official-code'
    names=('ItemIconSkill','SkillStarInfo','StarMiniInfo','BlessLevelTextViewChanger')
    files=[code/'client-source'/(name+'.cs') for name in (*names,'ItemIcon','ItemIconEmpty')]
    files.extend(code/path for path in ('common-source/ThemeColorType.cs','common-source/ColorType.cs',
        'common-source/Common/ItemSourceType.cs','client-source/EUIInstantiateFlag.cs',
        'framework-source/Framework/TransformExtensions.cs','common-source/Common/TreasureInfoParser.cs'))
    source.verify_code_files(files)
    folder=work/'current-npc-icon-component-comparison'
    folder.mkdir(exist_ok=True)
    template=ROOT/'scripts/prepare_unity_profession_info_panels.py'
    text=template.read_text('utf-8-sig')
    start=text.index('    receipt = CODE.parent')
    end=text.index('    ports = []',start)
    text=text[:start]+text[end:]
    start=text.index('    names = (')
    end=text.index('    for name in names:',start)
    text=text[:start]+'    names = '+repr(names)+'\n'+text[end:]
    text=text[:text.index('    bindings = DEST /')]+"\n\nif __name__ == '__main__':\n    build()\n"
    text=text.replace('ROOT = Path(__file__).resolve().parents[1]','ROOT = Path('+repr(ROOT.as_posix())+')')
    text=text.replace("CODE = ROOT / '.tools/source-packages/current/871_156598/official-code'",'CODE = ROOT / '+repr(code.relative_to(ROOT).as_posix()))
    text=text.replace("DEST = ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI'",'DEST = ROOT / '+repr(folder.relative_to(ROOT).as_posix()))
    generator=folder/'generator.py'
    generator.write_bytes(text.encode())
    exec(compile(text,str(generator),'exec'),{'__file__':str(generator),'__name__':'__main__'})
    base_folder=work/'current-shared-item-icon-code'
    runtime=base_folder/'runtime'
    runtime.mkdir(parents=True,exist_ok=True)
    for name in ('IProfessionItemIconContext.cs','SafeAction.cs','Zjcs.Official.ProfessionUI.asmdef'):
        shutil.copyfile(ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI'/name,runtime/name)
    text=(ROOT/'scripts/prepare_unity_profession_item_icon.py').read_text('utf-8-sig')
    text=text.replace('.tools/source-packages/current/871_156598/official-code',code.relative_to(ROOT).as_posix())
    text=text.replace('runtime = ROOT / "unity/Assets/Game/Runtime/Official/ProfessionUI"','runtime = ROOT / '+repr(runtime.relative_to(ROOT).as_posix()))
    text=text.replace('target = ROOT / "assets/reference/profession-ui/item-icon-source-manifest.json"','target = ROOT / '+repr((base_folder/'source-manifest.json').relative_to(ROOT).as_posix()))
    text=text.replace('manifest="871_156598"','manifest="'+source.version+'"')
    generator=base_folder/'generator.py'
    generator.write_bytes(text.encode())
    exec(compile(text,str(generator),'exec'),{'__file__':str(generator),'__name__':'__main__'})
    apk=Apk.current()
    try:
        decoder=Constructors(code)
        kind,=re.findall(r'new (Tb\w+)\(loader\("treasure"\)\)',decoder.source('Tables'))
        obj,=[obj for obj in apk.objects('defaultpackage_assets_config_luban.bundle') if obj.type.name=='TextAsset'
              and obj.read(check_read=False).m_Name.rsplit('/',1)[-1]=='treasure.g']
        raw=obj.read(check_read=False).m_Script.encode('utf-8','surrogateescape')
        rows=decoder.table(raw,kind)
        limited={value for row in rows if row['IsLimited']for value in (row['ClassId'],row['TreasurePieceId'])}
        data_path=work/'current-npc-selection-data/selection-data.json'
        tables=json.loads(data_path.read_bytes())['tables']
        images=json.loads((work/'current-npc-selection-images/source-manifest.json').read_bytes())
        skills={value for row in tables['npc_profession_detail']if row['ClassId']in images['profession_detail_ids']
                for value in row['ActiveSkills']+row['PassiveSkills']}
        if limited&skills:
            raise ValueError('Migrate current limited-treasure icon behavior before extending this NPC scope')
        inputs=[]
        for name,text in decoder.sources.items():
            if not text:continue
            path=code/'common-source/Common'/(name+'.cs')
            if not path.is_file():path=code/'common-source/Common.LubanGen'/(name+'.cs')
            inputs.append(path)
        source.verify_code_files(inputs)
        evidence=dict(manifest=apk.version,source=apk.provenance(obj),object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),
            payload_sha256=hashlib.sha256(raw).hexdigest(),constructor=kind,constructors=[identity(path)for path in inputs],
            limited_item_ids=sorted(limited),selected_skill_ids=sorted(skills),intersection=[],data=identity(data_path))
        (folder/'limited-treasure-scope.json').write_bytes((json.dumps(evidence,indent=2)+'\n').encode())
    finally:
        apk.close()


def verify(work):
    work=work_directory(work)
    source=OfficialSource()
    base=ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI'
    staged=work/'current-npc-icon-component-comparison'
    names=('ItemIconSkill','SkillStarInfo','StarMiniInfo','BlessLevelTextViewChanger')
    rows=[]
    for name in names:
        original=source.prepared_path/'official-code/client-source'/(name+'.cs')
        source.verify_code_files([original])
        expected=staged/(name+'.cs')
        actual=base/(name+'.cs')
        if declaration(expected.read_text('utf-8-sig'),name)!=declaration(actual.read_text('utf-8-sig'),name):
            raise ValueError('Retain the complete adapted current native declaration: '+name)
        rows.append(dict(original=identity(original),adapted=identity(expected),runtime=identity(actual),
            excluded_methods=['SetSkillGMDisabled']if name=='ItemIconSkill'else[]))
    limited_path=staged/'limited-treasure-scope.json'
    limited=json.loads(limited_path.read_bytes())
    data_path=work/'current-npc-selection-data/selection-data.json'
    if limited['manifest']!=source.version or limited['intersection'] or limited['data']!=identity(data_path):
        raise ValueError('Verify the selected current skill IDs against native limited treasure/piece IDs')
    expected=work/'current-shared-item-icon-code/runtime/ItemIcon.cs'
    text=declaration(expected.read_text('utf-8-sig'),'ItemIcon')
    removals=(
        'privateboolmLimitedTreasureTipCreated;',
        'RefreshLimitedTreasureTip();',
        'mLimitedTreasureTipCreated=false;',
        'privatevoidRefreshLimitedTreasureTip(){boolisLimitedTreasure=myInfo.IsLimitedTreasure;if(isLimitedTreasure||mLimitedTreasureTipCreated){SetAttachment(ItemIconAttachmentType.LimitedTreasureTip,isLimitedTreasure);mLimitedTreasureTipCreated=true;}}',
    )
    for value in removals:
        if text.count(value)!=1:
            raise ValueError('Review changed current base-icon limited-treasure scope')
        text=text.replace(value,'')
    actual=base/'ItemIcon.cs'
    if text!=declaration(actual.read_text('utf-8-sig'),'ItemIcon'):
        raise ValueError('Review another current base-icon behavior before NPC reuse')
    original=source.prepared_path/'official-code/client-source/ItemIcon.cs'
    source.verify_code_files([original])
    result=dict(manifest=source.version,apk_sha256=source.apk_sha256,generator=identity(Path(__file__).resolve()),
        empty=verify_empty(),components=rows,
        information_adapter=identity(ROOT/'scripts/prepare_unity_profession_info_panels.py'),
        executed_information_adapter=identity(staged/'generator.py'),
        base_icon_adapter=identity(ROOT/'scripts/prepare_unity_profession_item_icon.py'),
        executed_base_icon_adapter=identity(work/'current-shared-item-icon-code/generator.py'),
        base_icon=dict(original=identity(original),adapted=identity(expected),runtime=identity(actual),
            limited_treasure_evidence=identity(limited_path),
            scope='All adapted current base-icon declarations match after removing only the new limited-treasure indicator field, call, reset and method. Every selected NPC skill is proven outside the current limited treasure and treasure-piece ID sets; the current indicator condition therefore remains false for fresh and recycled selected icons. This bounded compatibility proof does not migrate or certify the shared base icon for limited treasures or unrelated item types.'),
        scope='Current empty/skill/star/blessing declarations match the existing explicit service adapters. ItemIconSkill retains the established exclusion of SetSkillGMDisabled, the remote server-function attachment method; the native NPC item/grid initialization, selection, star and click paths do not invoke it. The base ItemIcon is reused only for the proven current NPC skill snapshot scope. Production host wiring and rendered item/window checks remain required.')
    path=staged/'source-manifest.json'
    path.write_bytes((json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode())
    print('Verified current native skill/star/blessing declarations and bounded NPC base-icon compatibility.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',required=True,type=Path)
    parser.add_argument('--prepare',action='store_true')
    args=parser.parse_args()
    if args.prepare:prepare(args.work.resolve())
    verify(args.work.resolve())
