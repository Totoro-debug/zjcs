"""Port the fixed-source mixed-prefab scrolls and verify compatibility with the shared scroll core."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from official_source import OfficialSource, ROOT
from prepare_mainline_loop_scroll import calls

DEST=ROOT/'unity/Assets/Game/Runtime/Official/WorldUI/LoopScroll'
RECEIPT=ROOT/'assets/reference/multi-loop-scroll-source-manifest.json'
NAMES=('LoopScrollRectMulti','LoopScrollMultiPrefabSource','LoopScrollMultiDataSource',
    'LoopVerticalScrollRectMulti','LoopHorizontalScrollRectMulti')


def sha(raw):return hashlib.sha256(raw).hexdigest()


def engine_repairs(text):
    text=text.replace('\r\n','\n')
    text=re.sub(r'^\s*//IL_[^\n]*\n','',text,flags=re.M)
    text=text.replace('namespace UnityEngine.UI;','namespace UnityEngine.UI\n{')+'\n}\n'
    text=re.sub(r'\(\((?:UIBehaviour|LayoutGroup|GridLayoutGroup)\)this\)\.(Awake|OnEnable|OnDisable|OnDestroy|OnRectTransformDimensionsChange|CalculateLayoutInputHorizontal|CalculateLayoutInputVertical|SetLayoutHorizontal|SetLayoutVertical)\(',r'base.\1(',text)
    text=text.replace('public override bool IsActive()\n\t{\n\t\tif (((UIBehaviour)this).IsActive())',
        'public override bool IsActive()\n\t{\n\t\tif (base.IsActive())')
    text=calls(text,'Object.op_Implicit',lambda value:'(bool)('+value+')')
    text=calls(text,'Vector2.op_Implicit',lambda value:'(Vector2)('+value+')')
    text=text.replace(', ref val)',', out val)').replace(', ref val2)',', out val2)')
    text=text.replace('((LayoutGroup)this).rectTransform','base.rectTransform')
    text=text.replace('TryGetComponent<HorizontalOrVerticalLayoutGroup>(ref val2)','TryGetComponent<HorizontalOrVerticalLayoutGroup>(out val2)')
    text=text.replace('eventData.pressEventCamera, ref m_PointerStartLocalCursor)','eventData.pressEventCamera, out m_PointerStartLocalCursor)')
    text=text.replace('reference = ref val2;\n\t\t\t\t\tnum5 = i;\n\t\t\t\t\treference[num5] +=',
        'num5 = i;\n\t\t\t\t\tval2[num5] +=')
    return text


def build():
    source=OfficialSource();archive_path=source.prepared_path/'client-decompilation-manifest.json'
    archive=json.loads(archive_path.read_bytes());assert archive['manifest']==source.version
    expected={row['path']:row['sha256'] for project in archive['projects'] for row in project['files']}
    source_root=source.prepared_path/'official-code/loop-scrollrect-source/UnityEngine.UI'
    inputs={archive_path.relative_to(ROOT).as_posix():sha(archive_path.read_bytes())}
    def read(name):
        path=source_root/(name+'.cs');raw=path.read_bytes()
        assert sha(raw)==expected[path.relative_to(ROOT).as_posix()],path
        inputs[path.relative_to(ROOT).as_posix()]=sha(raw)
        return raw.decode('utf-8-sig')
    # The APK assembly identity changed. Compare actual repaired source rather than infer compatibility
    # from a version label: existing core methods are byte-identical after the established ILSpy repairs.
    for name in ('LoopScrollRectBase','LoopVerticalScrollRect'):
        target=DEST/(name+'.cs')
        assert engine_repairs(read(name)).strip()==target.read_text('utf-8-sig').strip(), 'Review shared core changes: '+name
    outputs={}
    for name in NAMES:
        text=engine_repairs(read(name)).replace('using Framework.DependencyInjection;','')
        if name=='LoopScrollRectMulti':
            text=text.replace('[Inject]\n\tprivate IServiceProvider ServiceProvider { get; set; }',
                '[NonSerialized] public Func<GameObject, Transform, bool, GameObject> InstantiatePrefab;')
            text=text.replace(', ServiceProvider)',', InstantiatePrefab)')
        elif name=='LoopScrollMultiPrefabSource':
            text=text.replace('protected IServiceProvider mServiceProvider;',
                'protected Func<GameObject, Transform, bool, GameObject> mInstantiatePrefab;')
            text=text.replace('IServiceProvider serviceProvider','Func<GameObject, Transform, bool, GameObject> instantiatePrefab')
            text=text.replace('mServiceProvider = serviceProvider;','mInstantiatePrefab = instantiatePrefab;')
            text=text.replace('ServiceProviderExtensions.Instantiate(mServiceProvider, Prefabs[prefabIdxByItemIdx], mPoolRoot, false)',
                '(mInstantiatePrefab != null ? mInstantiatePrefab(Prefabs[prefabIdxByItemIdx], mPoolRoot, false) : Object.Instantiate(Prefabs[prefabIdxByItemIdx], mPoolRoot, false))')
        assert not any(token in text for token in ('Framework.DependencyInjection','IServiceProvider','[Inject]','ServiceProviderExtensions.'))
        path=DEST/(name+'.cs');outputs[path]=text.encode()
        outputs[Path(str(path)+'.meta')]=('fileFormatVersion: 2\nguid: '+hashlib.md5(('zjcs:multi-loop-scroll:'+name).encode()).hexdigest()+'\nMonoImporter:\n  externalObjects: {}\n').encode()
    for path in (Path(__file__),ROOT/'scripts/prepare_mainline_loop_scroll.py',
            ROOT/'scripts/fixtures/multi_loop_scroll_validation.cs',ROOT/'scripts/prepare_multi_loop_scroll_validation.py',ROOT/'scripts/test_multi_loop_scroll.ps1'):
        inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    bindings={path.relative_to(ROOT).as_posix():sha(path.read_bytes()) for path in DEST.iterdir()
        if path.is_file() and path not in outputs}
    record=dict(manifest=source.version,inputs=inputs,shared_core=bindings,
        outputs={path.relative_to(ROOT).as_posix():sha(raw) for path,raw in outputs.items()},
        adaptations=['Retain original vertical/horizontal layout, mixed-prefab selection, reverse indices, separate pools, borrow/return and refill order.',
            'Repair only decompiler engine calls and replace scene DI with the same owning-scope factory port used by single-prefab scrolls; direct Unity instantiation remains the default.',
            'Current-source shared base and vertical-scroll method bodies match the installed common core after the established decompiler repairs.'])
    outputs[RECEIPT]=(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode()
    return outputs


def prepare(check=False):
    outputs=build();prior=json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
    for path,raw in outputs.items():
        if path.exists() and path.read_bytes()==raw:continue
        if check:raise ValueError('Mixed scroll differs: '+str(path))
        if path!=RECEIPT and path.exists() and sha(path.read_bytes())!=prior.get('outputs',{}).get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve concurrent mixed-scroll edit: '+str(path))
    if not check:
        for path,raw in outputs.items():path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    print('Verified five original mixed-prefab scroll components and compatible common core',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true')
    prepare(parser.parse_args().check)
