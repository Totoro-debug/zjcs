"""Run the original registry/proxy against an actual loaded shared character view."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from validation_assemblies import stage_runtime_modules

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    project=work/'world-unity';modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Offline.World.NativeMapCharacterRegistry','Zjcs.Offline.World.MainlinePlayerState','Zjcs.Offline.World.NativeMapCharacterPresentation','Zjcs.Offline.World.NativeMap14ClientComponents'})
    folder=project/'Assets/Editor/MapCharacterRegistryValidation';folder.mkdir(parents=True,exist_ok=True)
    (folder/'Zjcs.Validation.MapCharacterRegistry.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.MapCharacterRegistry',references=sorted(modules),includePlatforms=['Editor'],autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/map_character_registry_checks.cs',folder/'MapCharacterRegistryChecks.cs')
    text=(ROOT/'scripts/fixtures/native_map_character_validation.cs').read_text('utf8').replace('NativeMapCharacterValidation','NativeMapCharacterRegistryValidation').replace('NATIVE_MAP_CHARACTER_PASSED','NATIVE_MAP_CHARACTER_REGISTRY_PASSED')
    def change(before,after):
        nonlocal text
        if text.count(before)!=1:raise ValueError('Review original character registry fixture anchor: '+before)
        text=text.replace(before,after)
    change('public readonly Dictionary<long, IMyMapController> Characters = new Dictionary<long, IMyMapController>();','public Zjcs.Offline.World.NativeMapCharacterRegistry.NativeMapCharacterManagerBindings Characters;\n        private Zjcs.Official.MapCharacterRegistry.MapMyCharacterManagerProxy characterProxy;')
    change('Fade = new FadeSupport(owner.transform);','Fade = new FadeSupport(owner.transform); characterProxy = new Zjcs.Official.MapCharacterRegistry.MapMyCharacterManagerProxy { Context = this }; characterProxy.SetMapMyCharacterManager(new Zjcs.Official.MapCharacterRegistry.MapMyCharacterManager()); Characters = new Zjcs.Offline.World.NativeMapCharacterRegistry.NativeMapCharacterManagerBindings(characterProxy);')
    change('public void NotifyMeCharacterIniting(IMyMapController c) => events.Add("initing");','public void NotifyMeCharacterIniting(IMyMapController c) { events.Add("initing"); Characters.NotifyMeCharacterIniting(c); }')
    change('public void NotifyMeCharacterInited(IMyMapController c) => events.Add("inited");','public void NotifyMeCharacterInited(IMyMapController c) { events.Add("inited"); Characters.NotifyMeCharacterInited(c); }')
    change('Characters.Add(id, c);','Characters.AddCharacter(id, c);')
    change('Characters.TryGetValue(id, out c)','Characters.TryGetCharacter(id, out c)')
    change('Characters.Remove(id);','Characters.RemoveCharacter(id);')
    text=text.replace('host.Characters.Count','host.Characters.CharacterCount')
    change('public void RaiseTeam() => team?.Invoke();','public void DisposeRegistry() { Characters.Dispose(); characterProxy.Dispose(); }\n        public void RaiseTeam() => team?.Invoke();')
    change('Object.Destroy(owner); Object.Destroy(leader); yield return null;','host.DisposeRegistry(); Object.Destroy(owner); Object.Destroy(leader); yield return null;')
    text=text.replace('if (error == null && (type == LogType.Exception','if (!MapCharacterRegistryChecks.IsExpectedDiagnostic(message,type) && error == null && (type == LogType.Exception')
    anchor='            ((IECView)view).Load(viewData, false);'
    if text.count(anchor)!=1:raise ValueError('Review actual original character fixture anchor')
    text=text.replace(anchor,anchor+'\n            Need(ReferenceEquals(host.Characters.MyMeUiCharacter,view) && host.Characters.CharacterCount == 1 && !host.Characters.MeMapControllerIniting, "Actual original character load publishes through the shared native registry");\n            MapCharacterRegistryChecks.Verify(view,host);')
    change('            ((IECView)view).Unload();','            ((IECView)view).Unload();\n            Need(host.Characters.MyMeUiCharacter == null && host.Characters.CharacterCount == 0, "Actual original character unload clears the shared native registry");')
    (folder/'NativeMapCharacterRegistryValidation.cs').write_text(text,'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
