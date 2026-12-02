"""Prepare unchanged original availability methods against an isolated original-global test boundary."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from official_source import ROOT,OfficialSource
from prepare_pet_score_chest_preview import original_method
from prepare_pet_item_detail_native import enum_names
from prepare_treasure_properties import logs
from prepare_treasure_source_rules import HANDLERS


def prepare(work):
    work=work.resolve()
    if not work.is_relative_to(ROOT/'output/validation') or not (work/'.zjcs-validation.json').is_file():raise ValueError('Use an owned validation directory')
    source=OfficialSource();code=source.prepared_path/'official-code';consumed=[]
    def read(name):
        path=code/'common-source/Common'/(name+'.cs');consumed.append(path);return path.read_text('utf-8-sig')
    parts=['using System; using System.Collections.Generic; using System.Linq;',
        'using ItemSourceType=Zjcs.Official.ItemSources.ItemSourceType;',
        'using ItemSourceLimitCode=Zjcs.Official.ItemSources.ItemSourceLimitCode;',
        'using ArenaSeasonAwardSlot=Zjcs.Official.ItemSources.ArenaSeasonAwardSlot;',
        'namespace TreasureSourceRuleOriginal {']
    for name in ('ItemSourceData','ItemSourceBlockData','ItemSourceHandler')+HANDLERS:
        text=re.sub(r'(?m)^using [^\n]+\n','',read(name)).replace('namespace Common;','')
        temp=bool(re.search(r'\benabled\s*=|return enabled;',text))
        if temp:text=text.replace('bool enabled;','bool sourceResult;')
        text=logs(text,'Diagnostics')
        if temp:text=re.sub(r'\benabled\b','sourceResult',text)
        parts.append(text)
    parser=read('ArenaSeasonLimitedTreasureInfoParser')
    methods='\n'.join(original_method(parser,sig) for sig in (
        'public int GetSeasonInterval(', 'public int GetSlotItemId(', 'public ArenaSeasonLimitedTreasureInfo GetInfoBySeasonId(',
        'public bool IsSeasonIntervalBound(', 'public bool TryGetDisplaySeasonInterval(', 'public bool IsArenaSeasonBound(',
        'private void BuildCache(', 'private void AddCacheEntry('))
    parts.append('''public class ArenaSeasonLimitedTreasureInfoParser:ParserBase {
        readonly Dictionary<int,ArenaSeasonLimitedTreasureInfo> configs;
        readonly Dictionary<int,List<int>> mItemIdToSeasonIntervals=new Dictionary<int,List<int>>();
        List<int> mSortedSeasonIntervals=new List<int>();
        public ArenaSeasonLimitedTreasureInfoParser(IEnumerable<ArenaSeasonLimitedTreasureInfo> rows,TreasureInfo[] treasures){
            configs=rows?.ToDictionary(row=>row.SeasonInterval);ConfigManager=new ConfigManager {Treasures=new TreasureInfoParser(treasures)};BuildCache();}
    '''+logs(methods,'Diagnostics')+'\n}')
    function_path=code/'common-source/Common/FunctionType.cs';consumed.append(function_path)
    arena=next(number for number,name in enum_names(function_path).items() if name=='Arena')
    parts.append('public enum FunctionType { Arena='+str(arena)+' }')
    parts.append((ROOT/'scripts/fixtures/treasure_source_rule_reference_ports.cs').read_text('utf-8-sig'))
    parts.append('}')
    raw=('\n'.join(parts)+'\n').encode();(work/'OriginalTreasureSourceRules.cs').write_bytes(raw)
    inputs=source.verify_code_files(consumed)
    for path in (Path(__file__),ROOT/'scripts/fixtures/treasure_source_rule_reference_ports.cs',ROOT/'scripts/prepare_treasure_properties.py'):
        inputs[path.relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    (work/'treasure-source-rule-reference.json').write_text(json.dumps(dict(inputs=inputs,output_sha256=hashlib.sha256(raw).hexdigest()),indent=2)+'\n','utf8',newline='\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True);prepare(parser.parse_args().work)
