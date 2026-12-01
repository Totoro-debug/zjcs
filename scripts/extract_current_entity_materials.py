"""Extract current entity material dependencies from selected resources and the paired latest APK."""
import collections,gc,hashlib,json,sys
from pathlib import Path
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_unity_bundle_inputs import collect,serialized_files
from prepare_current_partner_native import identity
from UnityPy.classes.PPtr import PPtr


def extract(work):
    work=Path(work).resolve();source=OfficialSource();cache=source.prepared_path/'native-conversion'
    assert work.parent==ROOT/'output/validation' and not work.is_symlink() and not work.is_junction()
    marker=json.loads((work/'.zjcs-validation.json').read_bytes())
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT

    for number in (13,14):
        previous=json.loads((ROOT/f'assets/reference/official-map/map{number}-native-entity-input-source-manifest.json').read_bytes())
        roots=previous['selection']['roots']
        with CurrentNativeApk(cache,source.version) as apk:
            old_materials=json.loads((ROOT/f'unity/Assets/Official/World/Map/{number}/Source/native-entity-materials.json').read_bytes())
            old_files={entry['serialized_file'].lower():entry['source'] for entry in previous['serialized_files']}
            old_bundles=sorted({old_files[entry['cab'].lower()] for entry in old_materials['materials']})
            retained_roots=[name for name in old_bundles if name in apk.index and name not in roots]
            print('Supplemental current/latest APK material bundles:',number,len(retained_roots),flush=True)
            roots=roots+retained_roots
            files,missing=collect(apk,roots)
            assert not missing,missing
            print('Loaded exact current entity closure:',number,len(files),'serialized files',flush=True)
            materials={};dependencies={};by_pid=collections.defaultdict(list)
            for bundle in list(apk.loaded.values()):
                for file in serialized_files(bundle):
                    for obj in file.objects.values():
                        if obj.type.name!='Material':continue
                        key=identity(obj)
                        if key in materials:continue
                        fields=obj.read_typetree();pointers=[]
                        def visit(value,path):
                            if isinstance(value,dict):
                                if set(value)=={'m_FileID','m_PathID'}:
                                    if value['m_PathID']:
                                        linked=PPtr(**value,assetsfile=obj.assets_file).deref();target=identity(linked)
                                        pointers.append(dict(field=path,object=target))
                                        if target not in dependencies:
                                            basic=linked.read(check_read=False)
                                            record=dict(type=linked.type.name,name=getattr(basic,'m_Name',''),source=apk.provenance(linked),original_sha256=hashlib.sha256(linked.get_raw_data()).hexdigest())
                                            if linked.type.name=='Shader':record['name']=basic.m_ParsedForm.m_Name
                                            if linked.type.name in ('Texture2D','Cubemap'):
                                                empty = basic.m_Width == 0 and basic.m_Height == 0 and basic.m_CompleteImageSize == 0 and basic.m_StreamData.size == 0
                                                pixels = b'' if empty else basic.get_image_data()
                                                record.update(width=basic.m_Width,height=basic.m_Height,format=basic.m_TextureFormat,mips=basic.m_MipCount,image_sha256=hashlib.sha256(pixels).hexdigest(),empty_dynamic_atlas=empty)
                                            dependencies[target]=record
                                    return
                                for name,child in value.items():visit(child,path+'.'+name)
                            elif isinstance(value,(list,tuple)):
                                for index,child in enumerate(value):visit(child,path+'['+str(index)+']')
                        visit(fields,'')
                        provenance=apk.provenance(obj)
                        entry=dict(source=provenance,source_role='latest-apk-retained' if provenance['bundle'] in apk.retained else 'selected-resource',name=fields['m_Name'],original_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),fields=fields,pointers=pointers)
                        materials[key]=entry;by_pid[str(obj.path_id)].append(key)
            old=json.loads((ROOT/f'unity/Assets/Official/World/Map/{number}/Source/native-entity-materials.json').read_bytes())
            mapping={};missing_old=[];ambiguous=[]
            for entry in old['materials']:
                pid=entry['path_id'];name=entry['fields']['m_Name']
                candidates=[key for key in by_pid[pid] if materials[key]['name']==name]
                preferred=[key for key in candidates if materials[key]['source_role']=='selected-resource']
                if preferred:candidates=preferred
                if len(candidates)==1:mapping[entry['cab'].lower()+':'+pid]=candidates[0]
                elif candidates:ambiguous.append(dict(cab=entry['cab'],path_id=pid,name=name,candidates=candidates))
                else:missing_old.append(dict(cab=entry['cab'],path_id=pid,name=name))
            result=dict(manifest=source.version,apk_sha256=source.apk_sha256,roots=roots,serialized_files=files,
                materials=materials,dependencies=dependencies,old_to_current=mapping,missing_old=missing_old,ambiguous=ambiguous)
            (work/f'current-map{number}-material-objects.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
            print('Current materials:',number,len(materials),'old mapped',len(mapping),'missing',len(missing_old),'ambiguous',len(ambiguous),flush=True)
            print('Missing samples:',missing_old[:3],'Ambiguous samples:',ambiguous[:2],flush=True)
        del apk,result,materials,dependencies;gc.collect()


if __name__ == "__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work",type=Path,required=True)
    extract(parser.parse_args().work)
