"""Compile unchanged source agents and the original null-player treasure selector for comparison."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from official_source import ROOT,OfficialSource
from prepare_pet_score_chest_preview import original_method


def prepare(work):
    work=work.resolve()
    if not work.is_relative_to(ROOT/'output/validation') or not (work/'.zjcs-validation.json').is_file():raise ValueError('Use an owned validation directory')
    source=OfficialSource();code=source.prepared_path/'official-code';consumed=[]
    def read(name):
        path=code/'common-source/Common'/(name+'.cs')
        if not path.exists():path=code/'common-source'/(name+'.cs')
        consumed.append(path);return path.read_text('utf-8-sig')
    pieces=['using System; using System.Collections.Generic; using System.ComponentModel; using System.Linq; using Newtonsoft.Json; using Newtonsoft.Json.Linq;',
        'using ItemSourceType=Zjcs.Official.ItemSources.ItemSourceType;', 'namespace TreasureItemSourceOriginal {']
    for name in ('ItemType','ElementType','Quality','ArenaSeasonAwardSlot','AchievementType'):
        pieces.append(original_method(read(name),'public enum '+name))
    for name in ('ItemSourceConfigAgent','ItemSourceChestGachaAgent','ItemSourceWorldExploreTreasureAgent','ItemSourceArenaSeasonLimitedTreasureAgent'):
        text=read(name);text=re.sub(r'(?m)^using [^\n]+\n','',text).replace('namespace Common;','')
        pieces.append(text)
    selector=read('RandomItemRangeTreasureGachaSelector')
    fields='\n'.join('public '+kind+' '+name+';' for kind,name in re.findall(r'(?m)^\s*public (?!const\b)([\w<>?]+) (\w+)(?: = true)?;\s*$',selector))
    methods='\n'.join(original_method(selector,sig).replace('public override','public') for sig in (
        'public override Dictionary<ItemInfo, int> GetRandomItemRange(',
        'private void AddTreasureGacahByMapClassId(', 'private void AddTreasureGacah('))
    pieces.append('public class RandomItemRangeTreasureGachaSelector {\n'+fields+'\n'+methods+'\n}')
    pieces.append((ROOT/'scripts/fixtures/treasure_item_source_reference_ports.cs').read_text('utf-8-sig'))
    pieces.append('}')
    raw=('\n'.join(pieces)+'\n').encode();(work/'OriginalTreasureItemSources.cs').write_bytes(raw)
    inputs=source.verify_code_files(consumed)
    for path in (Path(__file__),ROOT/'scripts/fixtures/treasure_item_source_reference_ports.cs',work/'treasure-source-raw-tables.json'):
        inputs[path.relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    (work/'treasure-source-reference.json').write_text(json.dumps(dict(inputs=inputs,output_sha256=hashlib.sha256(raw).hexdigest()),indent=2)+'\n','utf8',newline='\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True);prepare(parser.parse_args().work)
