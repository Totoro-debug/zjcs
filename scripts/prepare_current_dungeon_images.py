"""Stage current complete native dungeon images behind stable logical loading keys."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from official_apk import Apk,ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory
from prepare_current_hud_images import HudSprites

BASE=ROOT/'unity/Assets/StreamingAssets/Dungeons/UI'
DEST=ROOT/'unity/Assets/Official/Dungeons/Images'
RECEIPT=ROOT/'assets/reference/dungeon-ui/current-images-source-manifest.json'
STAGED_PROOF='current-dungeon-images-source-manifest.json'
DOCUMENTS=('official-bindings.json','leaderboard-bindings.json','result-bindings.json','npc-adventure-bindings.json')
DIRECT_IMAGES=(('defaultpackage_assets_image_ui_notes_travelnotes.bundle','note_MapGamePlayEntry',2595396178070301468),
    ('defaultpackage_assets_image_ui_notes_travelnotes.bundle','note_DailyDungeonEntry',-5608689307720999416),
    ('defaultpackage_assets_image_ui_arena.bundle','BgArena',-6098197664225226263))
RUNTIME=ROOT/'unity/Assets/Game/Runtime/Official/DungeonImages'
RESOURCES=ROOT/'unity/Assets/Official/Dungeons/Resources/Dungeons/Images'


def sprite_records(value):
    if isinstance(value,dict):
        if isinstance(value.get('file'),str)and value['file'].startswith('Sprites/'):yield value
        for child in value.values():yield from sprite_records(child)
    elif isinstance(value,list):
        for child in value:yield from sprite_records(child)


def binding_inputs():
    selected={}
    for name in DOCUMENTS:
        current=BASE/name
        if current.exists()and json.loads(current.read_bytes()).get('imagesManifest')=='911_156995':selected[name]=current
        else:selected[name]=BASE/'884_156692'/name
    return selected


class DungeonImages(HudSprites):
    def __init__(self,apk):
        super().__init__(apk);self.folder=DEST

    def write(self,kind,obj,native):
        row=super().write(kind,obj,native);path=ROOT/row['path'];meta=Path(str(path)+'.meta')
        value=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-image:'+kind+':'+row['identity'].lower()).hex
        self.outputs[meta]=self.outputs[meta].replace(row['guid'].encode(),value.encode());row['guid']=value
        if 'expected'in row:row['expected']['guid']=value
        return row


def stage(work,additional_binding_proof=None):
    work=work_directory(work);selected_files=binding_inputs();documents={name:json.loads(path.read_bytes())for name,path in selected_files.items()}
    aliases={}
    for document in documents.values():
        for row in sprite_records(document):
            source=row['source'];signature=(source['bundle'],source['path_id'],row['name'])
            if row['file']in aliases and aliases[row['file']]['selection']!=signature:
                raise ValueError('Ambiguous dungeon image key '+row['file'])
            aliases[row['file']]=dict(selection=signature)
    for bundle,name,path_id in DIRECT_IMAGES:
        aliases['Sprites/'+Path(bundle).stem+'/'+name+'.png']=dict(selection=(bundle,path_id,name))
    extra_inputs=[]
    if additional_binding_proof is not None:
        extra_path=Path(additional_binding_proof).resolve()
        if not extra_path.is_relative_to(work):raise ValueError('Additional image selection must be in the owned workspace')
        extra=json.loads(extra_path.read_bytes());source=OfficialSource()
        if extra['manifest']!=source.version or extra['apk_sha256']!=source.apk_sha256:raise ValueError('Additional dungeon image source differs')
        for row in extra['missing_sprites']:
            origin=row['source'];name=row['name'];bundle=origin['bundle']
            key='Sprites/'+Path(bundle).stem+'/'+name+'.png'
            if key in aliases:raise ValueError('Additional dungeon image key already exists: '+key)
            aliases[key]=dict(selection=(bundle,origin['path_id'],name),expected_sha256=row['object_sha256'])
        extra_inputs.append(identity(extra_path))
    print('Selected',len(aliases),'logical dungeon image keys.',flush=True)
    outputs={};bindings=[];bundles={};native=None
    with Apk.current()as apk:
        native=DungeonImages(apk)
        for key,choice in sorted(aliases.items()):
            bundle,path_id,name=choice['selection']
            if bundle not in apk.index:raise ValueError('Resolve retired dungeon image bundle '+bundle)
            if bundle not in bundles:
                bundles[bundle]={obj.path_id:obj for obj in apk.objects(bundle)if obj.type.name=='Sprite'}
            selected=bundles[bundle].get(int(path_id))
            if selected is None or selected.read().m_Name!=name:
                candidates=[obj for obj in bundles[bundle].values()if obj.read().m_Name==name]
                if len(candidates)!=1:raise ValueError('Resolve the current native dungeon image '+key+'; candidates='+str(len(candidates)))
                selected,=candidates
            if choice.get('expected_sha256')and hashlib.sha256(selected.get_raw_data()).hexdigest()!=choice['expected_sha256']:
                raise ValueError('Additional current dungeon Sprite bytes differ: '+key)
            row=native.sprite(selected)
            bindings.append(dict(key=key,original=row['identity'],sprite_path=row['path'],guid=row['guid'],sha256=row['sha256'],source=apk.provenance(selected)))
            if len(bindings)%50==0:print('Staged current dungeon images',len(bindings),'/',len(aliases),flush=True)
        outputs.update(native.outputs)
        rows=[]
        for path,raw in outputs.items():
            target=work/'dungeon-images-staged'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
            rows.append(dict(path=path.relative_to(ROOT).as_posix(),staged=target.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(raw).hexdigest()))
        proof=dict(manifest=apk.version,apk_sha256=apk.source.apk_sha256,inputs=[identity(path)for path in selected_files.values()]+extra_inputs,
            bindings=bindings,sprites=list(native.sprites.values()),textures=list(native.textures.values()),outputs=rows,
            generator=identity(Path(__file__).resolve()),scope='Current native Sprite geometry, atlas render data, complete textures and mip payloads for every image key referenced by selected dungeon bindings. Runtime catalog, binding updates, validation and legacy removal remain pending.')
        (work/STAGED_PROOF).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Staged',len(bindings),'current dungeon image keys,',len(native.sprites),'Sprites and',len(native.textures),'complete native textures.',flush=True)
        return proof


def replace_method(text,signature,replacement):
    start=text.index(signature);begin=text.index('{',start);depth=1;end=begin+1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[:start]+replacement+text[end:]


def package(work):
    work=work_directory(work);proof=json.loads((work/STAGED_PROOF).read_bytes());outputs={}
    native_prefix=DEST.relative_to(ROOT).as_posix()+'/'
    proof['outputs']=[row for row in proof['outputs']if row['path'].startswith(native_prefix)]
    sprites={r['identity']:r for r in proof['sprites']};bindings={r['key']:r for r in proof['bindings']}
    def crlf(text):return text.replace('\r\n','\n').replace('\n','\r\n').encode()
    def guid(path):return uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-images:'+path.relative_to(ROOT).as_posix()).hex
    def add(path,raw,native=False):
        outputs[path]=raw
        meta=Path(str(path)+'.meta')
        if path.exists():
            if meta.exists():outputs[meta]=meta.read_bytes()
            return
        value='fileFormatVersion: 2\nguid: '+guid(path)+'\n'
        if path.suffix=='.cs':value+='MonoImporter:\n  externalObjects: {}\n  serializedVersion: 2\n  defaultReferences: []\n  executionOrder: 0\n  icon: {instanceID: 0}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n'
        elif native:value+='NativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n'
        outputs[meta]=crlf(value)
    reference_script=RUNTIME/'OfficialDungeonSpriteReference.cs';entries=[]
    for key,row in sorted(bindings.items()):
        sprite=sprites[row['original']];name=hashlib.sha256(row['original'].lower().encode()).hexdigest()[:32]
        path=RESOURCES/'References'/(name+'.asset')
        if path not in outputs:
            body='''%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!114 &11400000
MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {fileID: 0}
  m_PrefabInstance: {fileID: 0}
  m_PrefabAsset: {fileID: 0}
  m_GameObject: {fileID: 0}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {fileID: 11500000, guid: SCRIPT_GUID, type: 3}
  m_Name: NAME
  m_EditorClassIdentifier: ''
  Sprite: {fileID: 21300000, guid: SPRITE_GUID, type: 2}
  SourceSha256: SHA
  SourceIdentity: IDENTITY
'''.replace('SCRIPT_GUID',guid(reference_script)).replace('NAME',json.dumps(sprite['expected']['name'],ensure_ascii=False)).replace('SPRITE_GUID',row['guid']).replace('SHA',row['sha256']).replace('IDENTITY',row['original'])
            add(path,crlf(body),native=True)
        entries.append(dict(key=key,resource='Dungeons/Images/References/'+name,sha256=row['sha256'],identity=row['original'],name=sprite['expected']['name']))
    catalog=crlf(json.dumps(dict(manifest=proof['manifest'],entries=entries),ensure_ascii=False,separators=(',',':'))+'\n')
    add(RESOURCES/'catalog.json',catalog)
    for name in ('OfficialDungeonSpriteReference.cs','OfficialDungeonSpriteCatalog.cs'):
        text=(ROOT/'scripts/templates'/name).read_text('utf-8-sig').replace('__CATALOG_SHA256__',hashlib.sha256(catalog).hexdigest()).replace('__ENTRY_COUNT__',str(len(entries)))
        add(RUNTIME/name,crlf(text))
    add(RUNTIME/'Zjcs.Official.DungeonImages.asmdef',crlf(json.dumps(dict(name='Zjcs.Official.DungeonImages',rootNamespace='Zjcs.Official.DungeonImages'),indent=4)+'\n'))
    for name in DOCUMENTS:
        source=next(ROOT/row['path']for row in proof['inputs']if Path(row['path']).name==name)
        data=json.loads(source.read_bytes());data['imagesManifest']=proof['manifest']
        for row in sprite_records(data):
            current=bindings[row['file']];sprite=sprites[current['original']];expected=sprite['expected'];rect=expected['rect']
            row.update(sha256=current['sha256'],guid=current['guid'],name=expected['name'],pixelsPerUnit=expected['ppu'],
                pivot=[expected['pivot']['x']/rect['width'],expected['pivot']['y']/rect['height']],
                border=[expected['border'][k]for k in 'xyzw'],source=dict(current['source'],kind='Sprite',object_sha256=sprite['object_sha256']))
        add(BASE/name,crlf(json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+'\n'))
    # Preserve the retained layout's source manifest while switching every image binding to the current source.
    home=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonUiBindingModule.cs';text=home.read_text('utf-8-sig')
    old='''            string path = Path.Combine(Application.streamingAssetsPath, "Dungeons", "UI", "884_156692", fileName);
            bool selectedVersion = File.Exists(path);
            if (!selectedVersion)
                path = Path.Combine(Application.streamingAssetsPath, "Dungeons", "UI", fileName);'''
    if old not in text and 'Path.Combine(Application.streamingAssetsPath, "Dungeons", "UI", fileName)'not in text:
        raise ValueError('Review the independently changed dungeon binding loader')
    text=text.replace(old,'            string path = Path.Combine(Application.streamingAssetsPath, "Dungeons", "UI", fileName);')
    text=text.replace('string expectedManifest = selectedVersion || result || leaderboard || adventure ? "884_156692" : "871_156598";','string expectedManifest = "884_156692";')
    text=text.replace('document.manifest != expectedManifest || document.prefabs == null','document.manifest != expectedManifest || document.imagesManifest != "911_156995" || document.prefabs == null')
    text=text.replace('public string manifest;\n        public DungeonOfficialPrefabBinding[] prefabs;','public string manifest, imagesManifest;\n        public DungeonOfficialPrefabBinding[] prefabs;')
    text=text.replace('public string file;\n        public string name;','public string file, sha256;\n        public string name;')
    text=replace_method(text,'        private Sprite LoadBoundDungeonUiSprite(','''        private Sprite LoadBoundDungeonUiSprite(DungeonOfficialSpriteBinding binding)
        {
            return binding == null ? null : Zjcs.Official.DungeonImages.OfficialDungeonSpriteCatalog.Load(binding.file, binding.sha256);
        }''')
    text=replace_method(text,'        public void Dispose()', '''        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            languageTexts.Dispose();
            dungeonOfficialBindings.Clear();
            difficultyTitles = null;
        }''')
    text=text.replace('        private readonly Dictionary<string, Sprite> dungeonUiSprites =\n            new Dictionary<string, Sprite>(StringComparer.Ordinal);\n','')
    outputs[home]=crlf(text)
    hud=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/HomeHudView.Dungeons.cs';text=hud.read_text('utf-8-sig')
    text=replace_method(text,'        private Sprite LoadDungeonUiSprite(','''        private Sprite LoadDungeonUiSprite(string bundle, string spriteName)
        {
            return Zjcs.Official.DungeonImages.OfficialDungeonSpriteCatalog.LoadOriginal(bundle, spriteName);
        }''')
    text=text.replace('        private readonly Dictionary<string, Sprite> dungeonUiSprites = new Dictionary<string, Sprite>(StringComparer.Ordinal);\n','')
    outputs[hud]=crlf(text)
    validation=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonPlayerValidation.cs'
    text=validation.read_text('utf-8-sig').replace('Dungeons/UI/884_156692/official-bindings.json','Dungeons/UI/official-bindings.json')
    outputs[validation]=crlf(text)
    # Repair the retained native layouts' package script pointers. Their APK
    # source assemblies are intentionally disabled; bind the same Unity types
    # through the project packages before exercising the current image loader.
    from prepare_dungeon_ui_assets import convert_runtime_prefab_text
    retained=ROOT/'assets/reference/dungeon-ui/884_156692/source-manifest.json'
    legacy=json.loads(retained.read_bytes());repaired=[]
    for row in legacy['runtime_prefabs']:
        path=ROOT/row['path'];before=path.read_text('utf-8-sig');raw=crlf(convert_runtime_prefab_text(before).decode('utf-8'))
        if raw!=path.read_bytes():
            outputs[path]=raw;row['sha256']=hashlib.sha256(raw).hexdigest();repaired.append(path.relative_to(ROOT).as_posix())
    for row in legacy.get('runtime_generated_bindings',[]):
        binding=row.get('runtime_binding',{});path=ROOT/binding.get('path','')
        if path in outputs:binding['sha256']=hashlib.sha256(outputs[path]).hexdigest()
    if repaired:
        outputs[retained]=crlf(json.dumps(legacy,ensure_ascii=False,indent=2)+'\n')
    proof['retained_layout_package_repairs']=repaired
    obsolete=list(BASE.rglob('*.png'))
    obsolete.extend(Path(str(path)+'.meta')for path in list(obsolete)if Path(str(path)+'.meta').exists())
    for folder in (BASE/'Sprites',BASE/'884_156692/Sprites'):
        obsolete.extend(folder.rglob('*.meta'))
        if Path(str(folder)+'.meta').exists():obsolete.append(Path(str(folder)+'.meta'))
    for name in DOCUMENTS:
        for suffix in ('','.meta'):
            path=BASE/'884_156692'/(name+suffix)
            if path.exists():obsolete.append(path)
    proof['obsolete_outputs']=[identity(path)for path in sorted(set(obsolete))]
    world=ROOT/'unity/Assets/Game/Runtime/Presentation/World/OfficialDungeonUiBindingRuntime.cs';text=world.read_text('utf-8-sig')
    text=text.replace('"Dungeons", "UI", "884_156692", "official-bindings.json"','"Dungeons", "UI", "official-bindings.json"')
    text=text.replace('public string manifest; public Prefab[] prefabs;','public string manifest, imagesManifest; public Prefab[] prefabs;')
    for operator,join in (('==','&&'),('!=','||')):
        before='document?.manifest '+operator+' "884_156692"';after=before+' '+join+' document.imagesManifest '+operator+' "911_156995"'
        if after not in text:text=text.replace(before,after)
    text=replace_method(text,'        private static Sprite LoadSprite(','''        private static Sprite LoadSprite(SpriteBinding binding)
        {
            return binding == null ? null : Zjcs.Official.DungeonImages.OfficialDungeonSpriteCatalog.Load(binding.file, binding.sha256);
        }''')
    outputs[world]=crlf(text)
    for module in ('Home','World'):
        path=ROOT/f'unity/Assets/Game/Runtime/Presentation/{module}/Zjcs.Presentation.{module}.asmdef';data=json.loads(path.read_bytes())
        if 'Zjcs.Official.DungeonImages'not in data['references']:data['references'].append('Zjcs.Official.DungeonImages')
        outputs[path]=crlf(json.dumps(data,indent=4)+'\n')
    for path in list(outputs)+[ROOT/row['path']for row in proof['outputs']]:
        parent=path.parent
        while parent.is_relative_to(ROOT/'unity/Assets')and not parent.exists():
            meta=Path(str(parent)+'.meta')
            outputs.setdefault(meta,crlf('fileFormatVersion: 2\nguid: '+guid(parent)+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n'))
            parent=parent.parent
    for path,raw in outputs.items():
        target=work/'dungeon-images-staged'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
        proof['outputs'].append(dict(path=path.relative_to(ROOT).as_posix(),staged=target.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(raw).hexdigest()))
    proof['previous_outputs']=[identity(ROOT/row['path'])for row in proof['outputs']if(ROOT/row['path']).exists()]
    proof['generator']=identity(Path(__file__).resolve());proof['templates']=[identity(ROOT/'scripts/templates'/name)for name in ('OfficialDungeonSpriteReference.cs','OfficialDungeonSpriteCatalog.cs')]
    proof['scope']='Current native images and lazy per-Sprite references in generic paths; image loaders and bindings switch together. Retained layout/behavior sources remain explicitly identified by their original manifests.'
    (work/STAGED_PROOF).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Packaged',len(entries),'lazy image keys, generic binding documents and production loader changes.',flush=True)
    return proof


def verify_sources(proof):
    source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:
        raise ValueError('Dungeon images use a different selected official source')
    from conversion_provenance import verify_recorded_source
    verify_recorded_source(proof['generator'])
    for row in proof['templates']:verify_recorded_source(row)
    with Apk.current()as apk:
        for row in proof['sprites']+proof['textures']:
            origin=row['source'];apk.objects(origin['bundle'])
            cab,path_id=row['identity'].rsplit(':',1)
            obj=apk.env.get_cab(cab).objects[int(path_id)]
            if hashlib.sha256(obj.get_raw_data()).hexdigest()!=row['object_sha256']:
                raise ValueError('Current native dungeon image object changed: '+row['identity'])


def activate(work):
    work=work_directory(work);proof=json.loads((work/STAGED_PROOF).read_bytes())
    verify_sources(proof)
    result=json.loads((work/'dungeon-ui-images-result.json').read_bytes())
    log=(work/'dungeon-images-gpu-final.log').read_text('utf-8',errors='replace')
    expected='Current dungeon image GPU validation passed: '+str(len(proof['sprites']))+' native Sprites, '+str(len(proof['textures']))+' complete textures'
    if not result.get('passed')or expected not in log:
        raise ValueError('Complete actual dungeon UI and exact current image GPU validation first')
    previous={r['path']:r for r in proof['previous_outputs']};payloads={}
    for row in proof['inputs']+proof['previous_outputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Preserve independently changed dungeon input: '+row['path'])
    project=work/'movement-effects-unity'
    for row in proof['outputs']:
        path=ROOT/row['path'];staged=ROOT/row['staged']
        if path.exists()and row['path']not in previous:raise ValueError('Preserve a new independent dungeon output: '+row['path'])
        if hashlib.sha256(staged.read_bytes()).hexdigest()!=row['sha256']:raise ValueError('Staged dungeon output changed')
        # Presentation consumers are compiled under their original namespaces in
        # the isolated consumer assembly, while HomeHudView's direct adapter is
        # checked through the same production catalog API.
        checked=project/path.relative_to(ROOT/'unity')if path.is_relative_to(ROOT/'unity')else path
        if path.name in ('DailyDungeonUiBindingModule.cs','OfficialDungeonUiBindingRuntime.cs'):
            checked=project/'Assets/CurrentDungeonImageConsumers'/path.name
        if path.is_relative_to(ROOT/'unity')and path.name not in ('HomeHudView.Dungeons.cs','DailyDungeonPlayerValidation.cs')and path.suffix not in ('.meta','.asmdef'):
            if not checked.exists()or hashlib.sha256(checked.read_bytes()).hexdigest()!=row['sha256']:
                raise ValueError('Validate exact packaged dungeon output: '+row['path'])
        payloads[path]=staged
    for path,staged in payloads.items():
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(staged.read_bytes())
    proof['outputs']=[dict(path=r['path'],sha256=r['sha256'])for r in proof['outputs']]
    proof.pop('previous_outputs')
    proof['validation']=dict(passed=True,scope='Exact geometry/UV/physics, complete native texture GPU mip bytes, every lazy image address, direct entry overrides and actual dungeon UI image binding/disposal flow. Full retained dungeon layout and behavior migration remains separate.',
        sources=[identity(ROOT/path)for path in ('scripts/prepare_current_dungeon_images_validation.py',
            'scripts/prepare_current_dungeon_ui_images_validation.py','scripts/fixtures/current_npc_icons_validation.cs',
            'scripts/fixtures/current_dungeon_ui_images_validation.cs','scripts/fixtures/current_dungeon_ui_images_editor.cs')])
    RECEIPT.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    verify()


def verify():
    proof=json.loads(RECEIPT.read_bytes());verify_sources(proof)
    if proof.get('legacy_images_removed')and any((ROOT/row['path']).exists()for row in proof['obsolete_outputs']):
        raise ValueError('Replaced legacy dungeon images/bindings have reappeared')
    from conversion_provenance import verify_recorded_source
    for row in proof['validation']['sources']:verify_recorded_source(row)
    for row in proof['outputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Installed current dungeon image differs: '+row['path'])
    for name in DOCUMENTS:
        document=json.loads((BASE/name).read_bytes())
        if document['imagesManifest']!=proof['manifest']:raise ValueError('Dungeon image binding source differs')
        aliases={r['key']:r for r in proof['bindings']}
        for row in sprite_records(document):
            if row['sha256']!=aliases[row['file']]['sha256']:raise ValueError('Dungeon image binding differs')
    print('Verified current dungeon native images and generic runtime image bindings.',flush=True)


def refresh_shared_runtime_consumers():
    """Reuse an exact, validated current provider for shared installed C# files."""
    documents={};providers={};actual={}
    version=OfficialSource().version
    for path in sorted(RECEIPT.parent.glob('current-*-source-manifest.json')):
        data=json.loads(path.read_bytes())
        if data.get('manifest')==version and data.get('installed_outputs'):documents[path]=data
    for path,data in documents.items():
        result=data.get('validation_result')
        if not result or not (ROOT/result['path']).is_file():continue
        if identity(ROOT/result['path'])!=result or json.loads((ROOT/result['path']).read_bytes()).get('passed') is not True:continue
        for row in data['installed_outputs']:
            name=row['path']
            if not name.endswith('.cs') or not (ROOT/name).is_file():continue
            value=actual.setdefault(name,identity(ROOT/name))
            if row.get('sha256')==value['sha256']:providers.setdefault(name,(path,value))
    updated=[]
    for path,data in documents.items():
        changed=False
        for row in data['installed_outputs']:
            owner=providers.get(row['path'])
            if owner is None or row.get('sha256')==owner[1]['sha256']:continue
            row.update(owner[1]);data.setdefault('shared_runtime_consumers',{})[row['path']]=owner[0].relative_to(ROOT).as_posix();changed=True
        if changed:
            path.write_bytes((json.dumps(data,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode());updated.append(path.relative_to(ROOT).as_posix())
    if updated:print('Refreshed validated shared dungeon runtime consumers:',', '.join(updated),flush=True)
    return updated


def refresh_consumers():
    refresh_shared_runtime_consumers()
    proof=json.loads(RECEIPT.read_bytes());changed={row['path']for row in proof['outputs']}
    consumers=('assets/reference/npc-adventure-ui/884_156692/source-manifest.json',
        'assets/reference/dungeon-ui/route-presenter-source-manifest.json',
        'assets/reference/dungeon-ui/matching-panel-source-manifest.json')
    def update(value):
        if isinstance(value,dict):
            if value.get('path')in changed and'sha256'in value:
                raw=(ROOT/value['path']).read_bytes()
                if value.get('hashLineEndings')=='LF':raw=raw.replace(b'\r\n',b'\n')
                value['sha256']=hashlib.sha256(raw).hexdigest()
            for child in value.values():update(child)
        elif isinstance(value,list):
            for child in value:update(child)
    for name in consumers:
        path=ROOT/name;data=json.loads(path.read_bytes());update(data)
        data['current_image_bindings']=RECEIPT.relative_to(ROOT).as_posix()
        path.write_bytes((json.dumps(data,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
        proof['outputs']=[row for row in proof['outputs']if row['path']!=name]+[identity(path)]
    if any((ROOT/row['path']).exists()for row in proof['obsolete_outputs']):raise ValueError('Finish deleting the replaced legacy dungeon images/bindings')
    proof['legacy_images_removed']=True;proof['generator']=identity(Path(__file__).resolve())
    RECEIPT.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    verify()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--additional-binding-proof',type=Path)
    parser.add_argument('--package',action='store_true');parser.add_argument('--activate',action='store_true');parser.add_argument('--verify',action='store_true');parser.add_argument('--refresh-consumers',action='store_true');args=parser.parse_args()
    if args.verify:verify()
    elif args.refresh_consumers:refresh_consumers()
    elif args.activate:activate(args.work.resolve())
    elif args.package:package(args.work.resolve())
    else:stage(args.work.resolve(),args.additional_binding_proof)
