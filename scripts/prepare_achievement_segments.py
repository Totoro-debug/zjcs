"""Port the current original achievement segment index and selected treasure gift rows."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from official_source import OfficialSource, ROOT
from official_apk import Apk
from official_tables import Constructors
from prepare_pet_score_chest_preview import original_method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/AchievementRules'
DATA=ROOT/'unity/Assets/Game/Resources/Treasure/treasure-gifts.json'
RECEIPT=ROOT/'assets/reference/achievement-segments-source-manifest.json'
TEMPLATE=ROOT/'scripts/templates/achievement_rules/AchievementSegmentPorts.cs'
TYPES=('AchievementType','IAchievementData','AchievementDataBase','AchievementDataCountTypeBase',
    'AchievementDataTreasureStarCount','AchievementDataTreasureTimeSandCostItem',
    'AchievementSegment','AchievementInfo','AchievementInfoReadOnlyList')

def sha(raw):return hashlib.sha256(raw).hexdigest()

def generate(source,oracle=False):
    code=source.prepared_path/'official-code/common-source/Common'
    paths=[code/(name+'.cs') for name in TYPES+('AchievementRawInfoParser','AchievementDataKey','AchievementRawInfo')]
    source.verify_code_files(paths)
    originals={p.stem:p.read_text('utf-8-sig') for p in paths}
    bodies=[]
    for name in TYPES:
        body=originals[name].split('namespace Common;',1)[1].strip()
        if name=='AchievementInfo':
            body=re.sub(r'\[JsonIgnore\]\s*public IAchievementTaskFinishCondition AchievementTaskFinishCondition[^;]*;', '',body)
            body=body.replace('id >>> 12','(int)((uint)id >> 12)')
            if not oracle:
                body=body.replace('private readonly AchievementRawInfo Info => Parsers.Instance.AchievementRawInfoParser.Get(RawId);',
                    'private readonly AchievementRawInfo Info => owner.Get(RawId);\n\tprivate readonly AchievementRawInfoParser owner;')
                body=body.replace('int index, IAchievementData achievementData)',
                    'int index, IAchievementData achievementData, AchievementRawInfoParser owner = null)')
                body=body.replace('RawId = rawId;','this.owner = owner;\n\t\tRawId = rawId;')
        if name=='AchievementInfoReadOnlyList' and not oracle:
            body=body.replace('AchievementInfoReadOnlyList(int groupId, int count)',
                'AchievementInfoReadOnlyList(AchievementRawInfoParser parser, int groupId, int count)')
            body=body.replace('Parser = Parsers.Instance.AchievementRawInfoParser;','Parser = parser;')
        bodies.append(body)
    parser=originals['AchievementRawInfoParser'].split('{',1)[1].rsplit('}',1)[0]
    parser=parser.replace(original_method(parser,'protected override IReadOnlyDictionary<int, AchievementRawInfo> LoadLubanTable('),'')
    parser=parser.replace('info.AchievementTaskFinishCondition = AchievementTaskFinishConditionFactory.Create(info);','')
    parser=parser.replace('AchievementUtils.GetCompleteParam(', 'readData(').replace('AchievementDataKey.Create(', 'createKey(')
    parser=parser.replace('public override void PostParse()', 'public void PostParse()').replace('((ParserBase)this).PostParse();','')
    parser=parser.replace('item.Deconstruct(ref num, ref list2);','num = item.Key; list2 = item.Value;')
    parser=parser.replace('groupSegment.Deconstruct(ref i, ref array);','i = groupSegment.Key; array = groupSegment.Value;')
    if not oracle:
        parser=parser.replace('private static List<AchievementSegment> BuildSegments(', 'private List<AchievementSegment> BuildSegments(')
        parser=parser.replace('new AchievementInfo(rawInfo.Id, segment.StartIndex + localIndex, achievementData)',
            'new AchievementInfo(rawInfo.Id, segment.StartIndex + localIndex, achievementData, this)')
        parser=parser.replace('new AchievementInfoReadOnlyList(groupId, value2)', 'new AchievementInfoReadOnlyList(this, groupId, value2)')
    equality='\n'.join(original_method(originals['AchievementDataKey'],sig) for sig in
        ('public override bool Equals(', 'public override int GetHashCode('))
    result=TEMPLATE.read_text('utf8').replace('/*SOURCE_TYPES*/','\n\n'.join(bodies))
    result=result.replace('/*KEY_EQUALITY*/',equality).replace('/*PARSER*/',parser)
    result=result.replace('/*LOGGER_FIELD*/','private '+('static ' if oracle else 'readonly ')+'AchievementLogger Log;')
    result=result.replace('/*ORACLE_OWNER*/','Parsers.Instance.AchievementRawInfoParser=this;' if oracle else '')
    result=result.replace('/*ORACLE_PORTS*/', '''public sealed class ParserPorts { public AchievementRawInfoParser AchievementRawInfoParser; }
public static class Parsers { public static readonly ParserPorts Instance=new ParserPorts(); }''' if oracle else '')
    if oracle:result=result.replace('Zjcs.Official.AchievementRules','AchievementSegmentsOracle')
    if any(token in result for token in ('/*PARSER*/','Luban','BeanBase','TaskFinishConditionFactory','Deconstruct(ref')):
        # The explanatory Luban comment is not an unbound type.
        check=result.replace('Luban decoding','Binary decoding')
        if any(token in check for token in ('/*PARSER*/','Luban','BeanBase','TaskFinishConditionFactory','Deconstruct(ref')):
            raise ValueError('Unbound original achievement segment dependency')
    return ('\n'.join(line.rstrip() for line in result.splitlines())+'\n').encode(),paths

def prepare(check=False,oracle=None):
    source=OfficialSource();text,paths=generate(source,oracle is not None)
    constructors=Constructors(source.prepared_path/'official-code');apk=Apk(source.version,reuse_current_cache=True)
    try:
        kind,=[kind for kind,name in re.findall(r'new (Tb\w+)\(loader\("([^\"]+)"\)\)',constructors.source('Tables')) if name=='achievement']
        obj=apk.asset('defaultpackage_assets_config_luban.bundle','/achievement.g.bytes')
        raw=obj.read().m_Script.encode('utf8','surrogateescape');rows=constructors.table(raw,kind)
        selected=[row for row in rows if row['AchievementType'] in (15,71)]
        if not selected or {row['AchievementType'] for row in selected}!={15,71} or any(row['GroupParams'] for row in selected):
            raise ValueError('Review current treasure gift identities/parameters')
        payload=dict(Rows=selected);table=dict(source=apk.provenance(obj),decoded_sha256=sha(raw),constructor=kind)
    finally:apk.reader.close()
    if oracle:
        oracle.parent.mkdir(parents=True,exist_ok=True);oracle.write_bytes(text)
        oracle.with_suffix('.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n');return
    outputs={DEST/'OfficialAchievementSegments.cs':text,DATA:(json.dumps(payload,ensure_ascii=False,indent=2)+'\n').encode(),
        DEST/'Zjcs.Official.AchievementRules.asmdef':(json.dumps(dict(name='Zjcs.Official.AchievementRules',
            references=['Unity.Newtonsoft.Json'],autoReferenced=False,noEngineReferences=True),indent=2)+'\n').encode()}
    for path in list(outputs):
        importer='MonoImporter' if path.suffix=='.cs' else 'AssemblyDefinitionImporter' if path.suffix=='.asmdef' else 'TextScriptImporter'
        key=hashlib.md5(('zjcs:achievement-segments:'+path.name).encode()).hexdigest()
        outputs[Path(str(path)+'.meta')]=('fileFormatVersion: 2\nguid: '+key+'\n'+importer+':\n  externalObjects: {}\n').encode()
    folder=Path(str(DEST)+'.meta');outputs[folder]=('fileFormatVersion: 2\nguid: '+hashlib.md5(b'zjcs:achievement-segments-folder').hexdigest()+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
    inputs=paths+[Path(__file__),TEMPLATE]
    for name,body in constructors.sources.items():
        if body:
            path=constructors.source_root/(name+'.cs')
            if not path.exists():path=constructors.source_root.parent/'Common.LubanGen'/(name+'.cs')
            inputs.append(path)
    bindings=[ROOT/name for name in ('unity/Assets/Game/Runtime/Offline/Progression/OfflineTreasureGiftCatalog.cs',
        'unity/Assets/Game/Runtime/Offline/Progression/OfflineTreasureGiftCatalog.cs.meta',
        'unity/Assets/Game/Runtime/Offline/Progression/Zjcs.Offline.Progression.asmdef',
        'scripts/fixtures/achievement_segments_validation.cs','scripts/test_achievement_segments.ps1')]
    receipt=dict(manifest=source.version,inputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in inputs},
        runtime_bindings={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in bindings},
        achievement_table=table,outputs={p.relative_to(ROOT).as_posix():sha(raw) for p,raw in outputs.items()},
        adaptations=['Original segmented single/cyclic ordering, anchors, ID encoding, lazy lists, key/group maps and error branches retained.',
            'Explicit parser ownership replaces the global parser in generated entries and lazy lists; host supplies original data/key factories.',
            'Binary table loading and task evaluation remain outside this read-only table index; network serialization attributes are not needed.',
            'Unsigned shift is expressed as an unsigned cast for the Unity C# compiler; decompiled KeyValuePair ref calls use equivalent assignments.'])
    outputs[RECEIPT]=(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n').encode()
    previous=json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
    for path,raw in outputs.items():
        if path.exists() and path.read_bytes()==raw:continue
        if check:raise ValueError('Achievement segment input/output differs: '+str(path))
        if path!=RECEIPT and path.exists() and sha(path.read_bytes())!=previous.get('outputs',{}).get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve concurrent achievement segment edit: '+str(path))
    if not check:
        for path,raw in outputs.items():path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    print('Verified current original achievement segments; treasure gift raw rows:',len(selected),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');parser.add_argument('--oracle',type=Path)
    args=parser.parse_args();prepare(args.check,args.oracle)
