"""Extract complete current terrain dependency graphs, including built-in Tile fields."""
import hashlib,json,sys
from pathlib import Path
from official_apk import ROOT,Apk
from official_manifest import read_asset_manifest
from current_component_schemas import CurrentSchemas
from prepare_current_partner_native import identity
from UnityPy.classes.PPtr import PPtr



def extract(work):
    work=Path(work).resolve()
    assert work.parent==ROOT/'output/validation' and not work.is_junction() and not work.is_symlink()
    marker=json.loads((work/'.zjcs-validation.json').read_bytes())
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    schemas=CurrentSchemas(); records={}; roots={}

    def encode(value):
        if isinstance(value,(bytes,bytearray)): return {'$bytes':bytes(value).hex()}
        raise TypeError(type(value).__name__)
    with Apk.current() as apk:
        manifest=apk.source.manifest_bytes('DefaultPackage',apk.archive)
        rows=read_asset_manifest(manifest)
        def visit(obj):
            key=identity(obj)
            if key in records: return key
            entry=dict(type=obj.type.name,source=apk.provenance(obj),original_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),dependencies=[])
            records[key]=entry
            if obj.type.name=='Texture2D':
                texture=obj.read(check_read=False)
                entry.update(name=texture.m_Name,width=texture.m_Width,height=texture.m_Height,
                    texture_format=texture.m_TextureFormat,mip_count=texture.m_MipCount,color_space=texture.m_ColorSpace,
                    image_data_sha256=hashlib.sha256(texture.get_image_data()).hexdigest(),
                    readable=texture.m_IsReadable,
                    sampler={n:getattr(texture.m_TextureSettings,n) for n in ('m_FilterMode','m_Aniso','m_MipBias','m_WrapU','m_WrapV','m_WrapW')})
                return key
            assert obj.type.name in ('MonoBehaviour','Sprite'),obj.type.name
            if obj.type.name=='MonoBehaviour':
                script=obj.read(check_read=False).m_Script.read()
                entry['original_class']='.'.join(filter(None,(script.m_Namespace,script.m_ClassName)))
                assert entry['original_class'] in ('TileChunkData','MapGroundTile','PartitionData','UnityEngine.Tilemaps.Tile'),entry['original_class']
                fields=schemas.read(obj)
            else: fields=obj.read_typetree()
            entry['name']=fields['m_Name'];entry['fields']=fields
            def pointers(value):
                if isinstance(value,dict):
                    if 'm_FileID' in value and 'm_PathID' in value:
                        if value['m_PathID']:
                            linked=PPtr(**value,assetsfile=obj.assets_file).deref()
                            child=visit(linked);entry['dependencies'].append(child)
                        return
                    for name,child in value.items():
                        if name not in ('m_Script','m_SpriteAtlas'): pointers(child)
                elif isinstance(value,(list,tuple)):
                    for child in value: pointers(child)
            if obj.type.name=='Sprite' and fields['m_SpriteAtlas']['m_PathID']:
                atlas=PPtr(**fields['m_SpriteAtlas'],assetsfile=obj.assets_file).deref()
                original=atlas.read_typetree()
                packed,=[data for atlas_key,data in original['m_RenderDataMap'] if atlas_key==fields['m_RenderDataKey']]
                entry['packed_atlas']=dict(source=apk.provenance(atlas),original_sha256=hashlib.sha256(atlas.get_raw_data()).hexdigest(),fields=packed)
                # Packed render-data PPtrs belong to the atlas's serialized file.
                for name in ('texture','alphaTexture'):
                    pointer=packed.get(name)
                    if pointer and pointer['m_PathID']:
                        child=visit(PPtr(**pointer,assetsfile=atlas.assets_file).deref());entry['dependencies'].append(child)
                # Preserve the source Sprite record, but follow its actual packed textures.
                pointers({name:value for name,value in fields.items() if name!='m_RD'})
            else: pointers(fields)
            entry['dependencies']=list(dict.fromkeys(entry['dependencies']))
            return key
        for number in (12,13,14):
            selected=[row for row in rows if row['path'].startswith(f'Assets/Partition/MapGround_{number}/Chunks/') and row['path'].endswith('.asset')]
            partition=[]
            bundle=f'defaultpackage_assets_partition_mapground_{number}_mapground_{number}_bare.bundle'
            for obj in apk.objects(bundle):
                if obj.type.name!='MonoBehaviour':continue
                basic=obj.read(check_read=False)
                if basic.m_Script.read().m_ClassName!='PartitionData':continue
                fields=schemas.read(obj)
                if fields['GroundName']==f'MapGround_{number}':partition.append(obj)
            assert len(partition)==1,(number,len(partition))
            entries=[]
            for ordinal,row in enumerate(selected,1):
                entries.append(dict(asset=row,object=visit(apk.asset(row['bundle'],row['path']))))
                if ordinal%32==0: print('Read original terrain roots:',number,ordinal,'/',len(selected),'; resources',len(records),flush=True)
            roots[str(number)]=dict(chunks=entries,partition=visit(partition[0]))
            print('Read complete original terrain dependency graph:',number,len(records),flush=True)
        data=dict(manifest=apk.version,apk_sha256=apk.source.apk_sha256,asset_manifest_sha256=hashlib.sha256(manifest).hexdigest(),roots=roots,objects=records,schemas=schemas.records,extractor_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
        temporary=work/'current-terrain-original-graph.pending.json'
        temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2,default=encode)+'\n',encoding='utf8',newline='\n')
        temporary.replace(work/'current-terrain-original-graph.json')
        print('Original terrain graph resources:',len(records),flush=True)


if __name__ == "__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work",type=Path,required=True)
    extract(parser.parse_args().work)
