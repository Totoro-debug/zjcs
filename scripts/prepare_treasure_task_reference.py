"""Prepare unchanged official query bodies with original player/global dependency boundaries."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from official_source import ROOT, OfficialSource
from prepare_pet_score_chest_preview import original_method
from prepare_treasure_task_queries import KINDS


def prepare(work):
    work = work.resolve()
    if not work.is_relative_to(ROOT/'output/validation') or not (work/'.zjcs-validation.json').is_file():
        raise ValueError('Use an owned isolated validation directory')
    source = OfficialSource(); paths = []
    def read(name):
        path = source.prepared_path/'official-code/common-source/Common'/(name+'.cs')
        paths.append(path)
        return path.read_text('utf-8-sig')
    base = read('TreasureDataBase')
    parts = ['using System; using System.Collections.Generic; using Zjcs.Official.TreasureTaskRules;',
        'namespace TreasureTaskOriginal {',
        'public abstract class TreasureDataBase { protected List<BlackboardDataKey> mBlackboardDataKeys; public BlackboardDataType BlackboardDataType;',
        *[original_method(base, sig) for sig in ('public virtual List<BlackboardDataKey> GetBlackboardDataKeys(',
          'protected virtual void InitBlackboardDataKey(', 'public virtual long GetCurrentCount(')], '}']
    for name in KINDS:
        raw = read(name)
        fields = re.findall(r'(?m)^\s*public (?!const\b)([\w<>?]+) (\w+);\s*$', raw)
        body = ['public '+kind+' '+field+';' for kind,field in fields]
        for signature in ('public override List<BlackboardDataKey> GetBlackboardDataKeys(', 'protected override void InitBlackboardDataKey('):
            if signature in raw: body.append(original_method(raw, signature))
        parts.append('public class '+name+' : TreasureDataBase {\n'+'\n'.join(body)+'\n}')
    # Keep original lookup and missing-data default; the fixture supplies only storage contents.
    player = read('Player')
    parts += ['public class Player { public readonly Dictionary<BlackboardDataType,BlackboardDataWrap> BlackboardDataManager = new Dictionary<BlackboardDataType,BlackboardDataWrap>();',
        original_method(player, 'public BlackboardDataWrap GetBlackboardData('),
        original_method(player, 'public T GetBlackboardDataValue<T>('), '}',
        '''public class BlackboardDataWrap {
        public readonly Dictionary<string,long> Values = new Dictionary<string,long>();
        public bool TryGetValue<T>(string key,out T value) { if(Values.TryGetValue(key,out var found)){value=(T)(object)found;return true;}value=default;return false;}
        }
        public class Parsers { public static readonly Parsers Instance = new Parsers(); public WorldStageTypeForestInfoParser WorldStageTypeForestInfoParser; }
        public class WorldStageTypeForestInfoParser {
        public readonly Dictionary<MapEntityWorldStageType,HashSet<MapEntityWorldStageType>> Children = new Dictionary<MapEntityWorldStageType,HashSet<MapEntityWorldStageType>>();
        public HashSet<MapEntityWorldStageType> GetWorldstageTypeChildren(MapEntityWorldStageType type) { Children.TryGetValue(type,out var value); return value; }
        }''', '}']
    raw = ('\n'.join(parts)+'\n').encode()
    (work/'OriginalTreasureTaskQueries.cs').write_bytes(raw)
    inputs=source.verify_code_files(paths)
    for path in (Path(__file__), ROOT/'scripts/prepare_treasure_task_queries.py'):
        inputs[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    (work/'task-reference-source.json').write_text(json.dumps(dict(inputs=inputs,output_sha256=hashlib.sha256(raw).hexdigest()),indent=2)+'\n','utf8',newline='\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    prepare(parser.parse_args().work)
