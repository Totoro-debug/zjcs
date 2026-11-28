"""Prepare retirement of reconstructed Boss bar nodes and their active bindings."""
import hashlib
import json
from pathlib import Path
import uuid
from official_apk import ROOT
from prepare_current_battle_hud import identity


def stage(work, proof):
    base=ROOT/'unity/Assets/Official/Combat/HUD';game=ROOT/'unity/Assets/Game/Resources/Combat'
    original=base/'panels.json';runtime=base/'panels-runtime.json';source=base/'panels-runtime-source-manifest.json'
    graphics=game/'battle-hud-graphic-bindings.json';graphic_source=game/'battle-hud-graphic-bindings-source-manifest.json'
    paths=(original,runtime,source,graphics,graphic_source);data={p:json.loads(p.read_bytes())for p in paths}
    previous=[identity(p)for p in paths];removed=[]
    def old(path):return '/HpBg' in path
    def prune(node):
        keep=[]
        for child in node.get('children',[]):
            if old(child['path']):removed.append(child['path'])
            else:prune(child);keep.append(child)
        node['children']=keep
    for key in ('boss','boss_item'):prune(data[original]['prefabs'][key]['root'])
    for prefab in data[runtime]['prefabs']:
        if prefab['key']not in ('boss','boss_item'):continue
        old_nodes=prefab['nodes'];indices={i:len([j for j in range(i)if not old(old_nodes[j]['path'])])for i in range(len(old_nodes))if not old(old_nodes[i]['path'])}
        prefab['nodes']=[node for node in old_nodes if not old(node['path'])]
        for node in prefab['nodes']:
            if node['parentIndex']>=0:node['parentIndex']=indices[node['parentIndex']]
        prefab.pop('bossHpBar',None)
    bindings=data[graphics]['bindings'];data[graphics]['bindings']=[r for r in bindings if not(r['prefab']in ('boss','boss_item')and old(r['path']))]
    def encode(path):return (json.dumps(data[path],ensure_ascii=False,separators=(',',':'))+(''if path==original else '\r\n')).encode()
    outputs={p:encode(p)for p in (original,runtime,graphics)}
    data[source]['source_sha256']=hashlib.sha256(outputs[original]).hexdigest();data[source]['output_sha256']=hashlib.sha256(outputs[runtime]).hexdigest()
    modules=[r for r in data[source].get('native_modules',[])if r['key']!='boss_health']
    modules.append(dict(key='boss_health',manifest=proof['manifest'],resource='Combat/Boss/HpAndShieldBar'))
    data[source]['native_modules']=modules;data[graphic_source]['output_sha256']=hashlib.sha256(outputs[graphics]).hexdigest()
    outputs.update({p:encode(p)for p in (source,graphic_source)})
    assembly=ROOT/'unity/Assets/Game/Runtime/Presentation/Combat/Zjcs.Presentation.Combat.asmdef';definition=json.loads(assembly.read_bytes())
    previous.append(identity(assembly))
    if 'Zjcs.Official.BattleBossUI'not in definition['references']:definition['references'].append('Zjcs.Official.BattleBossUI')
    outputs[assembly]=(json.dumps(definition,indent=2)+'\n').replace('\n','\r\n').encode()
    projection=assembly.parent/'OfficialBattleNativeBossHealth.cs';meta=Path(str(projection)+'.meta')
    if not meta.exists():
        guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-native-boss-health-projection').hex
        outputs[meta]=('fileFormatVersion: 2\r\nguid: '+guid+'\r\n').encode()
    rows=[]
    for path,raw in outputs.items():
        staged=work/'boss-health-integration-staged'/path.relative_to(ROOT);staged.parent.mkdir(parents=True,exist_ok=True);staged.write_bytes(raw)
        rows.append(dict(path=path.relative_to(ROOT).as_posix(),staged=staged.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(raw).hexdigest()))
    proof['outputs']=[r for r in proof['outputs']if r['path']not in {x['path']for x in rows}]+rows
    proof['integration']=dict(previous_outputs=previous,removed_roots=removed,removed_graphic_bindings=len(bindings)-len(data[graphics]['bindings']),
        generator=identity(Path(__file__).resolve()),
        runtime=[identity(assembly.parent/name)for name in ('OfficialBattleNativeBossHealth.cs','OfficialBattleHudView.cs','OfficialBattleHudRenderer.cs')]+[
            identity(ROOT/'unity/Assets/Game/Runtime/Official/SystemMessages/SystemMessageFontBinding.cs')])
    return proof
