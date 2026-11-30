"""Replace the Cooking catalog from the active official tables in its existing format."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_tables import Constructors


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def project(cooking, source_items, settings, version, hashes):
    item_ids = {row['Id'] for row in cooking}
    item_ids.update(int(key) for row in cooking for key in (row.get('Materials') or {}))
    item_ids.update(row['Condition']['ClassId'] for row in cooking if row['Condition']['_type'] == 'UsedItemCondition')
    by_id = {row['ClassId']: row for row in source_items}
    items = []
    for number in sorted(item_ids):
        row = by_id[number]
        items.append(dict(id=number,name=row['Name'],icon=row['RawIcon'],itemType=row['ItemType'],
                          quality=row['Quality'],canUse=row['CanUse'],canUseInBatches=row['CanUseInBatches'],
                          itemUseEffectType=row['ItemUseEffectType']))
    recipes = []
    for row in cooking:
        condition = row['Condition']
        effects = [dict(type=int(kind),kind=details['_type'],curePercent=details.get('CurePercent',0.0),
                        cureValue=details.get('CureValue',0.0),statusEffectId=details.get('StatusEffectId',0),
                        propId=details.get('PropId',0),propTypes=details.get('PropTypes') or [])
                   for kind,details in sorted((row.get('EffectInfos') or {}).items(),key=lambda pair:int(pair[0]))]
        recipes.append(dict(id=row['Id'],count=row['Count'],type=row['Type'],
                            materials=[dict(itemId=int(key),count=value) for key,value in
                                       sorted((row.get('Materials') or {}).items(),key=lambda pair:int(pair[0]))],
                            conditionType=condition['_type'],mapClassId=condition.get('MapClassId',0),
                            formulaItemId=condition.get('ClassId',0),useSourceOperate=condition.get('UseSourceOperate',0),
                            effects=effects,effectIcon=row.get('EffectIcon',''),effectIconColor=row.get('EffectIconColor','')))
    return dict(manifest=version,sourceHashes=hashes,maxCookingCountAtATime=settings['MaxCookingCountAtATime'],
                cookingRecoveryCountThreshold=settings['CookingRecoveryCountThreshold'],
                minBatchUseCount=settings['ItemBatchUseMinCount'],maxBatchUseCount=settings['ItemBatchUseMaxCount'],
                recipes=recipes,items=items)


def schema(value):
    if isinstance(value,dict):
        return ('object',tuple(sorted((key,schema(child)) for key,child in value.items())))
    if isinstance(value,list):
        return ('array',tuple(sorted({schema(child) for child in value},key=repr)))
    if isinstance(value,bool):return 'bool'
    if isinstance(value,(float,int)):return 'number'
    return type(value).__name__


def build():
    destination = ROOT/'unity/Assets/StreamingAssets/Cooking/cooking.json'
    previous = destination.read_bytes()
    inputs, tables, hashes = [], {}, {}
    with Apk.current() as apk:
        constructors = Constructors(apk.source.prepared_path/'official-code')
        for name,kind,hash_key in (('cooking','TbCookingInfo','cookingTable'),('item','TbItemInfo','itemTable'),
                                   ('game_settings','TbGameSettings','settingsTable')):
            obj = apk.asset('config_luban','/'+name+'.g.bytes')
            raw = obj.read().m_Script.encode('utf-8','surrogateescape')
            tables[name] = constructors.table(raw,kind)
            hashes[hash_key] = sha(raw)
            inputs.append(dict(table=name,source=apk.provenance(obj),sha256=sha(raw),object_sha256=sha(obj.get_raw_data())))
        payload = project(tables['cooking'],tables['item'],tables['game_settings'],apk.version,hashes)
        if schema(json.loads(previous)) != schema(payload):
            raise ValueError('Cooking catalog format changed; migrate and validate the runtime consumer')
        raw = (json.dumps(payload,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
        if b'\r\n' in previous:raw=raw.replace(b'\n',b'\r\n')
        proof = dict(manifest=apk.version,apk_sha256=apk.source.apk_sha256,inputs=inputs,
                     generator_sha256=sha(Path(__file__).read_bytes()),
                     operation='Replace current official cooking, related item and limits projections in the unchanged runtime JSON schema; UI and effects have separate provenance.',
                     outputs=[dict(path=destination.relative_to(ROOT).as_posix(),previous_sha256=sha(previous),sha256=sha(raw))])
    receipt=ROOT/'assets/reference/current-cooking-data-source-manifest.json'
    if receipt.exists():raise FileExistsError('Retain the installed current cooking receipt')
    if destination.read_bytes()!=previous:raise ValueError('Cooking catalog changed during conversion')
    temporary=destination.with_name(destination.name+'.current.tmp');temporary.write_bytes(raw);temporary.replace(destination)
    receipt.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode('utf-8'))
    print('Installed current Cooking catalog:',len(payload['recipes']),'recipes;',len(payload['items']),'related items',flush=True)


if __name__=='__main__':build()
