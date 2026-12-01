"""Compare terrain import schemas and PNG formats before selecting the validation path."""
import collections,json,sys
from pathlib import Path
from prepare_current_native_terrain import document
from PIL import Image
from official_apk import ROOT

def compare(work):
    work=Path(work).resolve()
    assert work.parent==ROOT/'output/validation' and not work.is_junction() and not work.is_symlink()
    marker=json.loads((work/'.zjcs-validation.json').read_bytes())
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT

    def collect(value,path,fields,versions):
        if value is None:return
        if path.endswith('.m_Name'):
            fields[path].add('string');return
        if path.endswith('.m_RenderDataKey'):
            fields[path].add('GUID-map');return
        if path.endswith(('.MatrixIndexes','._typelessdata','.m_IndexBuffer')):
            fields[path].add('binary-array');return
        if isinstance(value,dict):
            if 'fileID' in value:
                fields[path].add('PPtr');return
            fields[path].add('object')
            for name,item in value.items():
                if name=='serializedVersion':versions[path].add(item)
                else:collect(item,path+'.'+str(name),fields,versions)
        elif isinstance(value,list):
            fields[path].add('array')
            for item in value:collect(item,path+'[]',fields,versions)
        else:fields[path].add('number' if isinstance(value,(int,float,bool)) else 'string')
    def category(doc):
        kind,=doc
        if kind!='MonoBehaviour':return kind
        pointer=doc[kind]['m_Script']
        if pointer['fileID']==13312:return 'Tile'
        return {'55386bceb3c80b1a25400e7802f9bc1e':'TileChunkData','2ab116098e922a72bc596fb740612219':'MapGroundTile','8b694cc890d6414dd4807f80dccbe3c5':'PartitionData'}[pointer['guid']]
    result={}
    for number in (12,13,14):
        plan=json.loads((work/f'map{number}-bound-source-manifest.json').read_bytes());old=json.loads((work/f'previous-map{number}-native-terrain-source-manifest.json').read_bytes())
        folder=ROOT/plan['staged_folder'];destination=ROOT/plan['destination']
        schemas=[collections.defaultdict(lambda:collections.defaultdict(set)) for _ in range(2)]
        versions=[collections.defaultdict(lambda:collections.defaultdict(set)) for _ in range(2)]
        differences=[];png=0
        for relative in plan['outputs']:
            if relative.endswith('.meta'):continue
            paths=(destination/relative,folder/relative)
            if relative.endswith('.png'):
                before,after=(Image.open(path) for path in paths)
                if (before.format,before.mode,before.size)!=(after.format,after.mode,after.size):differences.append(dict(path=relative,old=(before.format,before.mode,before.size),new=(after.format,after.mode,after.size)))
                png+=1;continue
            for index,path in enumerate(paths):
                fid,doc=document(path.read_bytes());kind=category(doc)
                collect(next(iter(doc.values())),kind,schemas[index][kind],versions[index][kind])
        for kind in schemas[0].keys()|schemas[1].keys():
            for field in schemas[0][kind].keys()|schemas[1][kind].keys():
                a,b=schemas[0][kind][field],schemas[1][kind][field]
                if a!=b:differences.append(dict(field=field,old=sorted(a),new=sorted(b)))
            for field in versions[0][kind].keys()|versions[1][kind].keys():
                a,b=versions[0][kind][field],versions[1][kind][field]
                if a!=b:differences.append(dict(field=field+'.serializedVersion',old=sorted(a),new=sorted(b)))
        result[str(number)]=dict(same_format=not differences,differences=differences,asset_classes=sorted(schemas[1]),png_textures=png)
        print('Terrain format comparison:',number,result[str(number)],flush=True)
    (work/'current-terrain-format-compatibility.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    assert all(value['same_format'] for value in result.values())

    return result
