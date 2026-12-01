"""Bind current terrain objects to installed identities using exact sprite keys and source IDs."""
import collections,json,re
from pathlib import Path
from official_apk import ROOT

def match(work):
    work=Path(work).resolve()
    assert work.parent==ROOT/'output/validation' and not work.is_junction() and not work.is_symlink()
    marker=json.loads((work/'.zjcs-validation.json').read_bytes())
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT

    graph=json.loads((work/'current-terrain-original-graph.json').read_bytes());objects=graph['objects']
    native=ROOT/'.tools/source-packages/current/911_156995/native-conversion/native-export/ExportedProject/Assets'
    def sprite_key(fields):
        words,second=fields['m_RenderDataKey']
        return (''.join(f'{words[f"data[{i}]"]:08x}'[::-1] for i in range(4)),str(second))
    def exported_key(raw):
        match=re.search(rb'm_RenderDataKey:\r?\n    ([0-9a-f]{32}): (-?\d+)',raw)
        assert match
        return tuple(s.decode() for s in match.groups())
    def token(path): return re.search(rb'(?m)^guid: ([0-9a-f]{32})',Path(str(path)+'.meta').read_bytes())[1].decode()
    report={}
    for number,root in graph['roots'].items():
        old=json.loads((work/f'previous-map{number}-native-terrain-source-manifest.json').read_bytes())
        sprite_old=collections.defaultdict(list);sprite_native=collections.defaultdict(list);guid_to_sprite={};tiles=[]
        prefix=f'unity/Assets/Official/World/Map/{number}/NativeTerrain/'
        for output in old['outputs']:
            path=ROOT/output['path']
            if path.suffix!='.asset': continue
            raw=path.read_bytes();kind=re.search(rb'--- !u!(\d+)',raw)[1]
            if kind==b'213':
                key=exported_key(raw);sprite_old[key].append(output['path']);guid_to_sprite[token(path)]=key
            elif kind==b'114' and b'  m_Sprite:' in raw:
                script=re.search(rb'm_Script: \{fileID: (-?\d+), guid: ([a-f0-9]{32})',raw)
                cls='UnityEngine.Tilemaps.Tile' if script[1]==b'13312' else 'MapGroundTile'
                name=re.search(rb'(?m)^  m_Name: (.*)\r?$',raw)[1].decode().strip('\r')
                pointer=re.search(rb'm_Sprite: \{fileID: (-?\d+)(?:, guid: ([a-f0-9]{32}))?',raw)
                tiles.append((output['path'],cls,name,pointer[2].decode() if pointer[2] else None))
        for exported in old['exported_inputs']:
            path=native/exported['path']
            if path.suffix!='.asset':continue
            raw=path.read_bytes()
            if b'--- !u!213 ' in raw: sprite_native[exported_key(raw)].append(exported['path'])
        old_tiles=collections.defaultdict(list)
        for path,cls,name,guid in tiles: old_tiles[(cls,name,guid_to_sprite[guid] if guid else None)].append(path)
        texture_old=collections.defaultdict(list)
        for texture in old['textures']: texture_old[(texture['source']['bundle'],texture['source']['path_id'])].append(texture['path'])
        reachable=set();pending=[r['object'] for r in root['chunks']]+[root['partition']]
        while pending:
            key=pending.pop()
            if key in reachable:continue
            reachable.add(key);pending+=objects[key]['dependencies']
        matches={};errors=[];ambiguous=[];native_missing=[]
        for key in reachable:
            obj=objects[key];cls=obj.get('original_class',obj['type'])
            if cls=='Sprite':
                identity=sprite_key(obj['fields']);candidates=sprite_old[identity]
                if len(sprite_native[identity])!=1: native_missing.append(dict(object=key,name=obj['name'],native=sprite_native[identity]))
            elif cls=='Texture2D': candidates=texture_old[(obj['source']['bundle'],obj['source']['path_id'])]
            elif cls in ('MapGroundTile','UnityEngine.Tilemaps.Tile'):
                pointer=obj['fields']['m_Sprite'];sprite=None
                if pointer['m_PathID']:
                    children=[k for k in obj['dependencies'] if int(k.rsplit(':',1)[1])==pointer['m_PathID']]
                    assert len(children)==1,(key,children)
                    sprite=sprite_key(objects[children[0]]['fields'])
                candidates=old_tiles[(cls,obj['name'],sprite)]
            elif cls=='PartitionData': candidates=[prefix+'MonoBehaviour/partition_data.asset']
            elif cls=='TileChunkData': candidates=[prefix+f'Partition/MapGround_{number}/Chunks/'+obj['name']+'.asset']
            else: raise ValueError(cls)
            if len(candidates)==1:matches[key]=candidates[0]
            elif candidates:ambiguous.append(dict(object=key,type=cls,name=obj['name'],candidates=candidates))
            else:errors.append(dict(object=key,type=cls,name=obj['name']))
        report[number]=dict(objects=len(reachable),matches=matches,ambiguous=ambiguous,errors=errors,native_missing=native_missing)
        print('map',number,'objects',len(reachable),'unique',len(matches),'ambiguous',len(ambiguous),'unmatched',len(errors),'missing native sprites',len(native_missing),flush=True)
        print('ambiguity first',ambiguous[:2],'errors first',errors[:2],'native first',native_missing[:2],flush=True)
    (work/'current-terrain-identity-preflight.json').write_text(json.dumps(report,indent=2),encoding='utf8')

    return report
