"""Port original layered item lists and reuse verified filter/sort helpers."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_source import OfficialSource, ROOT
from prepare_pet_score_chest_preview import original_method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/ItemFilterListUI'
RECEIPT=ROOT/'assets/reference/item-filter-list-source-manifest.json'
TEMPLATE=ROOT/'scripts/templates/treasure_panel/ItemFilterListServices.cs'
NAMES='''BaseMultiLayerItem BaseMultiLayerItemSet IShowMultiLayerSourceOperation LoopScrollFuncInfo
MultiLayerItemInfo MultiLayerItemPrefabType MultiLayerItemPanel MultiLayerItemPanelDynamic MultiLayerPrefabSource
SetMultiLayerItemInfo ShowMultiLayerItemInfo ShowMultiLayerItemInfoForOneLayer ShowMultiLayerItemInfoForTwoLayer
ShowMultiLayerContentMode ShowMultiLayerItemInfoResultInfo TextMultiLayerItemInfo ItemListTypeMultiText'''.split()
REUSED='''BaseSortGroup BaseSortGroupItem BaseFilterGroup CommonFilterGroup BaseFilterGroupItem CommonFilterType
FilterGroupForQuality FilterGroupItemForRank FilterGroupForProperty FilterGroupItemForProperty
BaseSwitchGroup BaseSwitchGroupItem CommonSwitchType SwitchShowBtn MultiTextsControler FilterSortPanel'''.split()
ENUMS='Quality PropFilterType'.split()


def sha(raw):return hashlib.sha256(raw).hexdigest()


def strip_source(text):
    text=text.replace('namespace Common;\n','')
    text=re.sub(r'^using (Common|Framework|Framework.DependencyInjection|Framework.Logging|Framework.Logging.InterpolatedStringHandler|NaughtyAttributes|UnityEngine.UI.Ext);\n','',text,flags=re.M)
    text=re.sub(r'^\s*\[SearchableEnum\]\n','',text,flags=re.M)
    return re.sub(r'^\s*//IL_[^\n]*\n','',text,flags=re.M)


def build():
    source=OfficialSource();code=source.prepared_path/'official-code'
    archive_path=source.prepared_path/'client-decompilation-manifest.json'
    archive=json.loads(archive_path.read_bytes());assert archive['manifest']==source.version
    expected={row['path']:row['sha256'] for project in archive['projects'] for row in project['files']}
    inputs={archive_path.relative_to(ROOT).as_posix():sha(archive_path.read_bytes())}
    def read(relative):
        path=code/relative;raw=path.read_bytes()
        assert sha(raw)==expected[path.relative_to(ROOT).as_posix()],path
        inputs[path.relative_to(ROOT).as_posix()]=sha(raw)
        return raw.decode('utf-8-sig').replace('\r\n','\n')
    aliases=('using Object = UnityEngine.Object;\nusing TabGroup = Zjcs.Official.WorldUI.WorldTabGroup;\n'
        'using TabItem = Zjcs.Official.WorldUI.WorldTabItem;\nusing MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;\n'
        'using LanguageUtils = Zjcs.Official.PartnersUI.PartnerUiLanguage;\n')
    reused={}
    for name in REUSED+ENUMS:
        raw=read(('common-source/Common/' if name in ENUMS else 'client-source/')+name+'.cs')
        text=strip_source(raw)
        text=re.sub(r'\bStateSwitcher<','Zjcs.Official.WorldUI.WorldStateSwitcher<',text)
        installed=ROOT/'unity/Assets/Game/Runtime/Official/PartnersUI'/(name+'.cs')
        prepared='// Migrated from selected official sources; see partner-ui-helpers-source-manifest.json.\nnamespace Zjcs.Official.PartnersUI\n{\n'+aliases+text+'\n}\n'
        assert prepared.strip()==installed.read_text('utf-8-sig').strip(),'Review shared helper changes: '+name
        for path in (installed,Path(str(installed)+'.meta')):reused[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    language=read('common-source/Common/LanguageUtils.cs')
    singleton=read('framework-firstpass-source/Framework/Singleton.cs')
    assert 'return new Lazy<T>(valueFactory, isThreadSafe: true).Value;' in singleton
    outputs={}
    for name in NAMES:
        text=strip_source(read('client-source/'+name+'.cs'))
        if name=='MultiLayerItemPanel':
            old=original_method(text,'private void SetSourceOperation(')
            text=text.replace(old,'''private void SetSourceOperation(IShowMultiLayerSourceOperation sourceOperation)
    {
        SourceOperation=sourceOperation;
        if(SourceOperation==null) Debug.LogError("多层结构的物品列表显示组件的数据源接口对象<MultiLayerItemPanel.SourceOperation>为空！！！");
    }''')
            point=text.index('\n{',text.index('public class'))+2
            text=text[:point]+'\n    [NonSerialized] public Func<GameObject,Transform,bool,GameObject> InstantiateItem;\n'+text[point:]
        elif name=='MultiLayerItemPanelDynamic':
            text=text.replace('IServiceProvider sceneContainer = ((Component)(object)component.ItemSlot).GetSceneContainer();','')
            text=text.replace('ServiceProviderExtensions.Instantiate(sceneContainer, component.ItemPrefab, ((Component)component.ItemSlot).transform, false)',
                'InstantiateItem(component.ItemPrefab, ((Component)component.ItemSlot).transform, false)')
        elif name=='MultiLayerPrefabSource':
            warning=original_method(text,'if (RefreshInfo == null)')
            text=text.replace(warning,'if (RefreshInfo == null)\n{\nDebug.LogWarning("MultiLayerPrefabSource;RefreshInfo == null");\n}')
        assert not any(value in text for value in ('GLogger','Log.','ServiceProvider','GetSceneContainer')),(name,text)
        header='''// Original layered item-list controller; shared controls and explicit owner services.
namespace Zjcs.Official.ItemFilterListUI
{
using System;
using Object=UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.PartnersUI;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using ItemInfo=Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap=Zjcs.Official.ProfessionUI.IProfessionItemData;
using LanguageUtils=Zjcs.Official.ItemFilterListUI.ItemFilterListLanguage;
'''
        outputs[DEST/(name+'.cs')]=(header+text+'\n}\n').encode()
    wrap=original_method(language,'public struct TextKeyArgWrap')
    wrap=wrap.replace('Singleton<TextKeyArgWrap>.Create(() => new TextKeyArgWrap(""))',
        'new Lazy<TextKeyArgWrap>(() => new TextKeyArgWrap(""), isThreadSafe: true).Value')
    wrap=wrap.replace('LanguageManager.Instance.GetTextFormated(Key, Args)','ItemFilterListText.Format(Key, Args)')
    outputs[DEST/'ItemFilterListLanguage.cs']=('using System;\nnamespace Zjcs.Official.ItemFilterListUI\n{\npublic static class ItemFilterListLanguage\n{\n'+wrap+'\n}\n}\n').encode()
    outputs[DEST/TEMPLATE.name]=TEMPLATE.read_bytes()
    safe=read('framework-firstpass-source/Framework/SafeAction.cs')
    safe=original_method(safe,'public class SafeAction<T1, T2>')
    old=original_method(safe,'catch (Exception exception)')
    safe=safe.replace(old,'catch (Exception exception)\n{\nUnityEngine.Debug.LogException(exception);\n}')
    action=ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/SafeAction2.cs'
    outputs[action]=('using System;\nusing System.Collections.Generic;\nnamespace Zjcs.Official.ProfessionUI\n{\n'+safe+'\n}\n').encode()
    # The existing language builder is private to its shared assembly; verify its original method body.
    shared_language=ROOT/'unity/Assets/Game/Runtime/Official/PartnersUI/PartnerUiLanguage.cs'
    assert original_method(shared_language.read_text('utf-8-sig'),'public static string GetEnumKey(')==original_method(language,'public static string GetEnumKey(')
    for path in (shared_language,Path(str(shared_language)+'.meta')):reused[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    definition=DEST/'Zjcs.Official.ItemFilterListUI.asmdef'
    outputs[definition]=(json.dumps(dict(name='Zjcs.Official.ItemFilterListUI',references=['Zjcs.Official.ProfessionUI','Zjcs.Official.PartnersUI','Zjcs.Official.WorldUI','Unity.ugui']),indent=2)+'\n').encode()
    for path in list(outputs):
        importer='AssemblyDefinitionImporter' if path.suffix=='.asmdef' else 'MonoImporter'
        outputs[Path(str(path)+'.meta')]=('fileFormatVersion: 2\nguid: '+hashlib.md5(('zjcs:item-filter-list:'+path.relative_to(ROOT).as_posix()).encode()).hexdigest()+'\n'+importer+':\n  externalObjects: {}\n').encode()
    outputs[Path(str(DEST)+'.meta')]=('fileFormatVersion: 2\nguid: '+hashlib.md5(b'zjcs:item-filter-list:folder').hexdigest()+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
    for path in (Path(__file__),TEMPLATE,ROOT/'scripts/fixtures/item_filter_list_validation.cs',
            ROOT/'scripts/prepare_item_filter_list_validation.py',ROOT/'scripts/test_item_filter_list.ps1'):
        inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    record=dict(manifest=source.version,inputs=inputs,reused=reused,
        outputs={path.relative_to(ROOT).as_posix():sha(raw) for path,raw in outputs.items()},
        adaptations=['Reuse current-source-compatible filter/sort/group/button controls from their existing shared classes; do not duplicate or move their serialized script identities.',
            'Preserve layered list grouping, closures, list references, fixed/dynamic row modes, return/provide callbacks and empty/filter messages.',
            'Original item wrappers use existing item-info/data interfaces; formatted text and dynamic instantiation have explicit owner ports.',
            'Original SafeAction arity two uses the same shared callback contract and Unity exception logging as existing arities zero/one.'])
    outputs[RECEIPT]=(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode()
    return outputs


def prepare(check=False):
    outputs=build();prior=json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
    for path,raw in outputs.items():
        if path.exists() and path.read_bytes()==raw:continue
        if check:raise ValueError('Original item-list differs: '+str(path))
        if path!=RECEIPT and path.exists() and sha(path.read_bytes())!=prior.get('outputs',{}).get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve concurrent item-list edit: '+str(path))
    if not check:
        for path,raw in outputs.items():path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    print('Verified original layered lists and existing shared filter/sort controls',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');prepare(parser.parse_args().check)
