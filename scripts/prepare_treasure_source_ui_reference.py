"""Compile original client descriptions and navigation against isolated original globals."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from official_source import ROOT,OfficialSource
from prepare_pet_score_chest_preview import original_method
from prepare_treasure_properties import logs

HANDLERS=('PreciousChestGacha','ElementChestGacha','WorldExploreTreasure','ArenaSeasonLimitedTreasure','Navigate')


def prepare(work):
    work=work.resolve()
    if not work.is_relative_to(ROOT/'output/validation') or not (work/'.zjcs-validation.json').is_file():raise ValueError('Use an owned validation directory')
    source=OfficialSource();code=source.prepared_path/'official-code';consumed=[]
    def read(relative):
        path=code/relative;consumed.append(path);return path.read_text('utf-8-sig')
    parts=['using System;using System.Collections.Generic;using System.Linq;',
        'using O=TreasureSourceRuleOriginal;',
        'using ItemSourceType=Zjcs.Official.ItemSources.ItemSourceType;',
        'using ENavigateType=Zjcs.Offline.TreasureUI.OfflineItemSourceNavigateType;',
        'using IWindowOperator=Zjcs.Official.ProfessionUI.IWindowOperator;',
        'using CultureTextArg=Zjcs.Official.World.NativeLabelUI.Framework.CultureTextArg;',
        'using Player=TreasureSourceRuleOriginal.Player;',
        'using ItemSourceData=TreasureSourceRuleOriginal.ItemSourceData;',
        'using ItemSourceUnLockDescInfo=TreasureSourceRuleOriginal.ItemSourceUnLockDescInfo;',
        'using ItemSourceLimitCode=Zjcs.Official.ItemSources.ItemSourceLimitCode;',
        'using MapRegionInfo=TreasureSourceRuleOriginal.MapRegionInfo;',
        'using ArenaSeasonLimitedTreasureInfoParser=TreasureSourceRuleOriginal.ArenaSeasonLimitedTreasureInfoParser;']
    parts += ['using ItemSource'+name+'Handler=TreasureSourceRuleOriginal.ItemSource'+name+'Handler;' for name in HANDLERS]
    parts.append('namespace TreasureSourceUiOriginal {')
    for name in HANDLERS:
        raw=read('client-source/ClientItemSource'+name+'Handler.cs')
        parts.append(re.sub(r'(?m)^using [^\n]+\n','',raw))
    navigation=read('client-source/NavigateUtils.cs')
    signatures=('public static NavigateData CreateChestGachaPanelData(ElementType',
        'public static NavigateData CreateChestGachaPanelData(int',
        'public static NavigateData CreateExceptionData(',
        'public static NavigateData CreateNavigateData(ENavigateType',
        'public static NavigateData CreateNavigateData(string',
        'public static NavigateData CreatRegionDataByMapDropItem(')
    parts.append('public static class NavigateUtils {\n'+logs('\n'.join(original_method(navigation,sig) for sig in signatures),'Diagnostics')+'\n}')
    parts.append((ROOT/'scripts/fixtures/treasure_source_ui_reference_ports.cs').read_text('utf-8-sig'))
    parts.append('}')
    raw=('\n'.join(parts)+'\n').encode();(work/'OriginalTreasureSourceUI.cs').write_bytes(raw)
    inputs=source.verify_code_files(consumed)
    for path in (Path(__file__),ROOT/'scripts/fixtures/treasure_source_ui_reference_ports.cs',ROOT/'scripts/prepare_treasure_properties.py'):
        inputs[path.relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    (work/'treasure-source-ui-reference.json').write_text(json.dumps(dict(inputs=inputs,output_sha256=hashlib.sha256(raw).hexdigest()),indent=2)+'\n','utf8',newline='\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',type=Path,required=True);prepare(p.parse_args().work)
