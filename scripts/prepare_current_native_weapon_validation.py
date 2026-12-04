"""Stage an original current weapon prefab and exercise the real SDK boundary."""
import argparse
import json
import shutil
from pathlib import Path
from official_apk import ROOT
from official_manifest import read_asset_manifest
from home_native_assets import write_staged_assets, verify_staged_asset_references
from home_native_prefab import register_script
from native_spine_assets import sha
from prepare_current_island_player_prefab import PlayerBinding
from prepare_current_island_npc_views import IslandNpcRecovery, appearance_catalog
from prepare_current_map_uniform_float_validation import prepare as prepare_character
from validation_assemblies import stage_runtime_modules

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():
        raise ValueError('Owned validation workspace required')
    recovery=IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_appearance_playerpart_default.bundle')
    binding=PlayerBinding(work,recovery=recovery,allow_checkpoint=True)
    # This fixture exercises the embedded original SDK renderer, not rental or
    # animation forwarding through the outer appearance part controller.
    register_script(binding,'AppearanceSkeletonPart',ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/AppearanceSkeletonPart.cs')
    rows=read_asset_manifest(recovery.apk.source.manifest_bytes('DefaultPackage',recovery.apk.archive))
    row,=[r for r in rows if r['guid']=='1e385ee7fd8869a47ac468845caa0d87']
    selection=binding.bind_prefab(row)
    catalog=appearance_catalog(binding,rows,[selection],recovery.outputs[-1][2],
        catalog_name='NativeWeaponAppearanceCatalog',resource_folder='NativeWeaponValidation/Textures',
        seed='zjcs:validation:current-native-weapon-appearance')
    binding.resolve_all()
    staged=work/'native-weapon-assets'
    outputs=write_staged_assets(binding.queue,staged)
    refs=verify_staged_asset_references(staged,outputs,binding.script_sources)
    proof=dict(manifest=recovery.apk.version,selection=selection,catalog=catalog,inputs=binding.inputs,
        outputs=outputs,references=refs,scripts=binding.script_sources,recovery=recovery.proof,bindings=binding.proof)
    (work/'native-weapon-source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
    recovery.apk.close()
    prepare_character(work)
    project=work/'world-unity'
    shutil.copytree(staged,project/'Assets/NativeWeaponValidation',dirs_exist_ok=True)
    shutil.copytree(ROOT/'unity/Assets/Official/World/Map/13/NativePipeline',
        project/'Assets/Official/World/Map/13/NativePipeline',dirs_exist_ok=True)
    modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Offline.NativeSpine'})
    folder=project/'Assets/Editor/IslandNpcViewsValidation'
    path=folder/'Zjcs.Validation.IslandNpcViews.asmdef';data=json.loads(path.read_text('utf8'))
    data['references']=sorted(set(data['references'])|modules)
    path.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/native_weapon_checks.cs',folder/'NativeWeaponChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8')
    anchor='yield return MapPlayerWeaponChecks.Verify();'
    if text.count(anchor)!=1:raise ValueError('Review source weapon checks entry')
    path.write_text(text.replace(anchor,anchor+'\n        yield return NativeWeaponChecks.Verify();'),'utf8',newline='\n')
    print('NATIVE_WEAPON_STAGED',len(outputs),selection['pointer'],flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True)
    prepare(p.parse_args().workspace)
