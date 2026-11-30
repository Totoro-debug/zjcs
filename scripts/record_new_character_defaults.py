"""Recheck creation defaults against the selected APK and shared client code."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_tables import Constructors


def record(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    apk = Apk.current()
    code = apk.source.prepared_path / 'official-code'
    constructors = Constructors(code)
    tables = {}

    def table(name, constructor, select):
        obj = apk.asset('config_luban', '/' + name + '.g.bytes')
        raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
        data = constructors.table(raw, constructor)
        tables[name] = dict(source=apk.provenance(obj), sha256=hashlib.sha256(raw).hexdigest(),
                            constructor=constructor, selected=select(data))

    table('furniture', 'TbFurnitureInfo', lambda rows: [r for r in rows if r['FurnitureType'] in (7, 10)])
    table('item', 'TbItemInfo', lambda rows: [r for r in rows if r['ClassId'] == 57])
    table('player_subrank', 'TbPlayerSubRankInfo', lambda rows: [r for r in rows if r['SubRank'] == 1])
    table('game_settings', 'TbGameSettings', lambda row: {k: row[k] for k in (
        'NameCharacterDefaultMaxCount', 'NameCharacterMaxCountDict', 'RandomNameMaxTimes',
        'DefPlayerName', 'CreatePlayerRecordFightStageId', 'CompleteTutorialStoryName')})
    table('random_name', 'TbRandomNameInfo', lambda rows: dict(count=len(rows),
        useTypes=sorted({t for r in rows for t in r['UseTypes']})))
    sources = [code / 'client-source' / 'CreatePlayerSetNameSubPanel.cs']
    sources += [code / 'common-source/Common' / (name + '.cs') for name in (
        'SubRank', 'EFurniture', 'PlayerGetRandomNameRequest', 'RandomNameInfoParser',
        'RandomNameDataOfUseType', 'RandomNameInfoResult', 'RandomNameGroupAndWeight',
        'RandomNameUseType', 'RandomNamePosType', 'WeightRandomSelector',
        'PlayerHangUpFurnitureExt', 'NoneCondition', 'PlayerData', 'PlayerItemData',
        'PlayerItemManagerExt', 'ItemEffectAutoIncrease', 'ItemParamAutoIncrease')]
    for name in constructors.sources:
        candidate = code / 'common-source/Common' / (name + '.cs')
        if not candidate.is_file():
            candidate = code / 'common-source/Common.LubanGen' / (name + '.cs')
        if candidate.is_file():
            sources.append(candidate)
    proof = dict(manifest=apk.version, tables=tables,
                 sources=apk.source.verify_code_files(sorted(set(sources))))
    proof['sources'][Path(__file__).relative_to(ROOT).as_posix()] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    staged = work / 'new-character-defaults-source-manifest.json'
    staged.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print(staged)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    record(parser.parse_args().workspace)
