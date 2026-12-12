"""Recover the current initial-map and later-map resource-point providers for shared tracking."""
from official_source import current_version
import argparse
import hashlib
import json
import uuid
from pathlib import Path
from UnityPy.classes.PPtr import PPtr

from official_apk import ROOT
from official_tables import Constructors
from official_manifest import read_asset_manifest
from native_spine_assets import sha, identity
from prepare_partner_card_native import documents, script_id
from prepare_current_island_npc_views import IslandNpcRecovery
from prepare_current_map_tracking_assets import TrackingBinding
from home_native_prefab import register_script, bind_prefab
from home_native_assets import write_staged_assets, verify_staged_asset_references, install_staged_assets

DEST = ROOT / 'unity/Assets/Official/World/Shared/MapTrackingResourcePointsCurrent'
RECEIPT = ROOT / 'assets/reference/official-map/current-map-tracking-resource-points-source-manifest.json'


class Binding(TrackingBinding):
    def register_scripts(self):
        super().register_scripts()
        for folder, names in {
            'World/Map13MiniMapResourcePoints': ('MiniMapResourcePointManager','MiniMapResourcePointBoard','MiniMapResourcePointTapItem'),
            'World/Map13MiniMapSizing': ('MiniMapKeepSizeObj','MiniMapKeepSizeHandler'),
            'World/NativeTerrain': ('MapAreaTile',),
        }.items():
            for name in names: register_script(self, name, ROOT / 'unity/Assets/Game/Runtime/Official' / folder / (name + '.cs'))
        register_script(self, 'Zjcs.Offline.World.NativeMap13MiniMapResources.MiniMapResourcePointAssets',
            ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeMap13MiniMapResources/MiniMapResourcePointAssets.cs')


def prepare(work):
    work = work.resolve()
    recipe_inputs={p:sha(p.read_bytes()) for p in (Path(__file__).resolve(),ROOT/'scripts/prepare_current_map_tracking_assets.py')}
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file(): raise ValueError('Owned workspace required')
    pointer = work / 'tracking-resource-point-workspace.txt'
    if pointer.is_file(): stage = Path(pointer.read_text('utf8'))
    else:
        stage = ROOT / 'output/validation' / ('map-tracking-resources-' + uuid.uuid4().hex)
        stage.mkdir(); (stage / '.zjcs-validation.json').write_bytes((work / '.zjcs-validation.json').read_bytes())
        pointer.write_text(str(stage),'utf8')
    if stage.parent != ROOT / 'output/validation' or not (stage / '.zjcs-validation.json').is_file(): raise ValueError('Owned resource workspace required')
    recovery = IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_map_map_10_minimap.bundle')
    binding = Binding(stage, recovery=recovery, allow_checkpoint=True); apk = recovery.apk
    try:
        if apk.version != current_version(): raise ValueError('Pinned current source required')
        rows = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive)); binding.manifest_rows = rows
        constructors = Constructors(apk.source.prepared_path / 'official-code'); tables = []
        def table(name, kind):
            obj = apk.asset('config_luban_map', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8','surrogateescape')
            tables.append(dict(source=apk.provenance(obj), sha256=sha(raw), constructor=kind))
            return constructors.table(raw, kind)
        groups = table('map_entity_group','TbMapEntityGroupInfo')
        locations = table('item_map_location','TbItemMapLocationInfo')
        world_locations = table('map_world_refresh_group_location','TbMapWorldRefreshGroupLocationInfo')
        regions = table('map_region','TbMapRegionInfo')
        selected = []
        scope = 'zjcs:map-tracking-resource-points:' + apk.version
        def text(name, value):
            token = hashlib.md5((scope + name).encode()).hexdigest(); binding.script_guids.add(token)
            binding.queue.append((Path(name + '.json'),token,(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()))
            return dict(fileID=4900000,guid=token,type=3)
        for map_id in (10,16):
            row, = [r for r in rows if r['path'] == f'Assets/Prefabs/Map/Map_{map_id}/MiniMap/MiniMap_{map_id}.prefab']
            source_root = apk.asset(row['bundle'], row['path'])
            found = []
            def visit(go):
                for entry in go.read(check_read=False).m_Component:
                    obj = entry.component.deref()
                    if obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_Script.read().m_ClassName == 'MiniMapResourcePointManager': found.append(obj)
                transform = go.read(check_read=False).m_Component[0].component.deref().read(check_read=False)
                for child in transform.m_Children: visit(child.deref().read(check_read=False).m_GameObject.deref())
            visit(source_root); manager, = found; fields = recovery.fields(manager)
            native = documents((binding.native / row['path'].removeprefix('Assets/')).read_text('utf8'))
            mono, = [v['MonoBehaviour'] for v in native.values() if 'mResourceLayerPrefabGuidDict' in v.get('MonoBehaviour',{})]
            _, _, manager_pointer, manager_proof = bind_prefab(binding,row['bundle'],row['path'].removeprefix('Assets/'),f'Map{map_id}ResourcePoints',scope,
                source_root=manager.read(check_read=False).m_GameObject.deref(),native_root_id=mono['m_GameObject']['fileID'])
            pointer = dict(pointer=manager_pointer, proof=manager_proof)
            binding.script_guids.add(manager_pointer['guid'])
            layers = fields['mResourceLayerPrefabGuidDict']['mSerializeBuffer']; wanted = {r['Key'] for r in layers}
            boards = []
            for layer in layers:
                original = layer['Value']['mAssetGuid']; board_row, = [r for r in rows if r['guid'] == original]
                board = binding.bind_prefab(board_row)
                boards.append(dict(RefreshGroup=layer['Key'],OriginalGuid=original,Prefab=board['pointer']))
            icons = []
            for address in sorted({r['Icon'] for r in groups if r['Id'] in wanted}):
                icon_row, = [r for r in rows if r['address'] == 'Assets/Image/' + address]
                icon, _ = binding.resource(icon_row,'Sprite'); icons.append(dict(Path=address,Sprite=icon))
            data = text(f'Map{map_id}-resource-data',dict(Groups=[dict(Id=r['Id'],Icon=r['Icon']) for r in groups if r['Id'] in wanted],
                ItemLocations=locations,WorldLocations=world_locations,Regions=[r for r in regions if r['ClassId']==map_id]))
            manager_data = text(f'Map{map_id}-resource-manager-fields',dict(fields=fields,source=apk.provenance(manager)))
            token = hashlib.md5((scope+':catalog:'+str(map_id)).encode()).hexdigest();binding.script_guids.add(token)
            asset = dict(m_ObjectHideFlags=0,m_CorrespondingSourceObject={'fileID':0},m_PrefabInstance={'fileID':0},m_PrefabAsset={'fileID':0},
                m_GameObject={'fileID':0},m_Enabled=1,m_EditorHideFlags=0,m_Name='current-resource-point-assets',m_EditorClassIdentifier='',
                m_Script=binding.scripts['Zjcs.Offline.World.NativeMap13MiniMapResources.MiniMapResourcePointAssets'],
                Boards=boards,Icons=icons,ManagerPrefab=pointer['pointer'],SourceData=data,ManagerFields=manager_data)
            binding.queue.append((Path(f'Resources/Map{map_id}/Native/current-resource-point-assets.asset'),token,{11400000:{'MonoBehaviour':asset}}))
            selected.append(dict(map=map_id,manager=pointer,fields=fields,groups=sorted(wanted)))
            print('Recovered current tracking resource points:',map_id,len(layers),'layers',flush=True)
        binding.resolve_all()
        remap={token:hashlib.md5((scope+':asset:'+token).encode()).hexdigest() for _,token,_ in binding.queue}
        def rewrite(v):
            if isinstance(v,dict):return {k:remap.get(x,x) if k=='guid' and isinstance(x,str) else rewrite(x) for k,x in v.items()}
            if isinstance(v,list):return [rewrite(x) for x in v]
            return v
        binding.queue=[(path,remap[token],rewrite(data) if isinstance(data,dict) else data) for path,token,data in binding.queue]
        outputs=write_staged_assets(binding.queue,stage/'assets')
        references=verify_staged_asset_references(stage/'assets',outputs,binding.script_sources)
        inputs=binding.inputs
        source_paths=[]
        for name in constructors.sources:
            for folder in ('common-source/Common','common-source/Common.LubanGen'):
                p=apk.source.prepared_path/'official-code'/folder/(name+'.cs')
                if p.is_file():source_paths.append(p)
        inputs.update(apk.source.verify_code_files(source_paths))
        for p,expected in recipe_inputs.items():
            if sha(p.read_bytes())!=expected:raise ValueError('Resource recipe changed during recovery: '+str(p))
            inputs[p.relative_to(ROOT).as_posix()]=expected
        proof=dict(manifest=apk.version,inputs=inputs,native_scripts=binding.script_sources,tables=tables,selected=selected,
            recovery=recovery.proof,staged_outputs=outputs,references=references,stage_workspace=stage.relative_to(ROOT).as_posix())
        (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8')
    finally:apk.close()


def install(work):
    work=work.resolve();proof=json.loads((work/RECEIPT.name).read_bytes())
    for path,digest in proof['inputs'].items():
        if sha((ROOT/path).read_bytes())!=digest:raise ValueError('Changed tracking resource input: '+path)
    stage=ROOT/proof['stage_workspace']
    if stage.parent!=ROOT/'output/validation' or not (stage/'.zjcs-validation.json').is_file():raise ValueError('Owned resource workspace required')
    proof['installed_outputs']=install_staged_assets(stage,stage/'assets',proof['staged_outputs'],DEST,'map-tracking-resource-points')
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--workspace',type=Path,required=True);parser.add_argument('--install',action='store_true')
    args=parser.parse_args();(install if args.install else prepare)(args.workspace)
