"""Stage the complete current player prefab and its actual script dependency graph."""
from official_source import current_version
import argparse,json,re,shutil
from pathlib import Path
from official_apk import ROOT
from native_spine_assets import sha
from validation_assemblies import stage_runtime_modules

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    proof=json.loads((work/'current-island-player-prefab-source-manifest.json').read_bytes());source=work/'island-player-assets';project=work/'world-unity'
    if proof['manifest']!=current_version():raise ValueError('Pinned current source required')
    for p,h in proof['inputs'].items():
        if sha((ROOT/p).read_bytes())!=h:raise ValueError('Changed player prefab source '+p)
    raw=b'\n'.join((source/p).read_bytes() for p in proof['staged_outputs'] if not p.endswith('.meta'))
    roots={v['target']['asm'] for v in proof['managed_bindings']}
    runtime=ROOT/'unity/Assets/Game/Runtime'
    assembly_guids={re.search(r'(?m)^guid: ([0-9a-f]{32})',Path(str(p)+'.meta').read_text('utf8'))[1]:json.loads(p.read_bytes())['name'] for p in runtime.rglob('*.asmdef')}
    for row in proof['native_scripts'].values():
        if ('guid: '+row['pointer']['guid']).encode() not in raw:continue
        p=ROOT/row['path']
        if sha(p.read_bytes())!=row['sha256'] or sha(Path(str(p)+'.meta').read_bytes())!=row['meta_sha256']:raise ValueError('Changed native player script '+row['path'])
        if not p.is_relative_to(ROOT/'unity/Assets/Game/Runtime'):continue
        folder=p.parent
        while folder!=ROOT/'unity/Assets/Game/Runtime':
            definitions=list(folder.glob('*.asmdef'))
            if definitions:
                definition,=definitions;roots.add(json.loads(definition.read_bytes())['name']);break
            references=list(folder.glob('*.asmref'))
            if references:
                reference,=references;name=json.loads(reference.read_bytes())['reference'];roots.add(assembly_guids[name[5:]] if name.startswith('GUID:') else name);break
            folder=folder.parent
        else:raise ValueError('Player script has no runtime assembly '+row['path'])
    modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',roots)
    for relative,h in proof['staged_outputs'].items():
        p=source/relative
        if sha(p.read_bytes())!=h:raise ValueError('Changed native player payload '+relative)
        target=project/'Assets/Official/CurrentIslandPlayer/Resources/IslandPlayer'/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)
    folder=project/'Assets/Editor/CurrentIslandPlayerValidation';folder.mkdir(parents=True,exist_ok=True)
    (folder/'Zjcs.Validation.CurrentIslandPlayer.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.CurrentIslandPlayer',references=sorted(modules),includePlatforms=['Editor'],autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/current_island_player_prefab_checks.cs',folder/'CurrentIslandPlayerPrefabChecks.cs')
    print('Staged complete current player hierarchy; runtime module closure',len(modules),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
