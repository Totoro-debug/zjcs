"""Port the selected original pickup items, slots, appearance and weather callbacks."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_home_visitor_views import replace, lower_logs


DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeRandomRewardItems'
RECEIPT = ROOT / 'assets/reference/home-random-reward-items-source-manifest.json'
NAMES = ('HomeRewardDir', 'HomeRandomRewardSlot', 'HomeRandomRewardSlotData',
         'HomeRandomRewardItem', 'HomeRandomAnimalRewardItem', 'HomeRandomClutterRewardItem', 'HomeRandomReward')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def lower_async(text, name, body):
    method = text.index('private UniTask ' + name + '(')
    start = text.rindex('\t[AsyncStateMachine(', 0, method)
    opening = text.index('{', method)
    depth, end = 1, opening + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[:start] + '\tprivate async UniTask ' + name + '()\n\t{\n' + body + '\n\t}' + text[end:]


def lower(name, original):
    text = original
    if name == 'HomeRandomAnimalRewardItem':
        for statement in ('AppearanceAnimUtils.PlayAnimation(homeRandomAnimalRewardItem.mAnimation, homeRandomAnimalRewardItem.mDisappear, loop: false);',
            'AppearanceAnimUtils.PlayAnimation(homeRandomAnimalRewardItem.mAnimation, homeRandomAnimalRewardItem.mAppear, loop: false);',
            'AppearanceAnimUtils.PlayAnimation(homeRandomAnimalRewardItem.mAnimation, homeRandomAnimalRewardItem.mLoop, loop: true);'):
            if statement not in text:
                raise ValueError('Recheck the original animal animation continuation')
        if text.count('UniTask.WaitForSeconds(homeRandomAnimalRewardItem.mAnimation.AnimationState.GetCurrent(0).Animation.Duration, false, (PlayerLoopTiming)8, default(CancellationToken), false)') != 2:
            raise ValueError('Recheck the original animal animation duration and wait timing')
        text = 'public class HomeRandomAnimalRewardItem : HomeRandomRewardItem\n{\n' + text[text.index('\t[SerializeField]'):]
        text = lower_async(text, 'OnGetHomeRandomReward',
            '\t\tHomeWeaponAnimation.PlayAnimation(Services.AnimationBindings, mAnimation, mDisappear, loop: false);\n'
            '\t\tawait UniTask.WaitForSeconds(mAnimation.AnimationState.GetCurrent(0).Animation.Duration, false, (PlayerLoopTiming)8, default(CancellationToken), false);\n'
            '\t\tObject.Destroy(gameObject);')
        text = lower_async(text, 'PlayEnterAnim',
            '\t\tHomeWeaponAnimation.PlayAnimation(Services.AnimationBindings, mAnimation, mAppear, loop: false);\n'
            '\t\tawait UniTask.WaitForSeconds(mAnimation.AnimationState.GetCurrent(0).Animation.Duration, false, (PlayerLoopTiming)8, default(CancellationToken), false);\n'
            '\t\tHomeWeaponAnimation.PlayAnimation(Services.AnimationBindings, mAnimation, mLoop, loop: true);')
    text = re.sub(r'(?m)^using [^\n]+;\n|^\s*//IL_[^\n]*\n|^\s*\[SpineAnimation\([^\n]+\)\]\n', '', text)
    text = re.sub(r'\s*\[Inject\]\s*private [^\n]+ \w+ \{ get; set; \}', '', text)
    if name == 'HomeRandomReward':
        text = lower_logs(text, 1)
        text = replace(text, '\n{', '\n{\n    public IHomeRandomRewardServices Services { get; set; }')
        text = replace(text, 'private DisposableBag mDisposableBag;', 'private readonly List<IDisposable> mDisposableBag = new List<IDisposable>();')
        text = replace(text, 'MyEventManager.OnHomeRandomReward += MyEventManager_OnHomeRandomReward;',
            'mDisposableBag.Add(Services.SubscribeRewardGenerated(MyEventManager_OnHomeRandomReward));')
        text = replace(text, 'Disposable.AddTo<IDisposable>(HomeData.OnPostHomeChange.Subscribe(OnHomeChange), ref mDisposableBag);',
            'mDisposableBag.Add(Services.SubscribePostHomeChange(OnHomeChange));')
        text = replace(text, 'Disposable.AddTo<IDisposable>(HomeEntityManager.EntityDataAgent.OnEntityDataAdd.Subscribe(OnEntityDataAdd), ref mDisposableBag);',
            'mDisposableBag.Add(Services.SubscribeEntityDataAdded(OnEntityDataAdd));')
        text = replace(text, 'MyEventManager.OnHomeRandomReward -= MyEventManager_OnHomeRandomReward;\n\t\tmDisposableBag.Dispose();',
            'foreach (var subscription in mDisposableBag) subscription?.Dispose();\n        mDisposableBag.Clear();')
        text = replace(text, 'item.Deconstruct(ref num, ref homeRandomRewardItem);', 'num = item.Key; homeRandomRewardItem = item.Value;')
        text = replace(text, 'HomeEntityManager.EntityDataAgent.GetDatas(mSlotDataCacheList);', 'Services.GetSlotData(mSlotDataCacheList);')
        text = replace(text, 'HomeData.PlayerData.HomeRandomRewardData.HomeRandomRewards.TryGetValue(slotIndex, out var value)',
            'Services.TryGetRewardItem(slotIndex, out var value)')
        text = replace(text, 'value.ItemId', 'value', 2)
        text = replace(text, 'RandomUtils.Range(0, value2.Count)', 'HomeScheduleRandom.Range(0, value2.Count, Services.RandomRange)')
        text = replace(text, 'ServiceProviderExtensions.Instantiate(ServiceProvider, val, transform, false)', 'Services.Instantiate(val, transform, false)')
        text = replace(text, 'HomeData.InMyHome', 'Services.InMyHome')
        text = replace(text, 'PlayerGetHomeRandomAwardRequest request = new PlayerGetHomeRandomAwardRequest\n\t\t{\n\t\t\tSlots = slots\n\t\t};\n\t\tServiceProxyBase<PlayerServiceProxyImpl>.Instance.OperPlayerGetHomeRandomReward(request, invokeByPlayer: false).OnComplete += (object rep, int errCode) =>',
            'Services.Claim(slots, (int errCode) =>')
        text = replace(text, '\n\t\t};\n\t}\n\n\tprivate void SetPosBySlotData', '\n\t\t});\n\t}\n\n\tprivate void SetPosBySlotData')
        text = replace(text, 'item.Deconstruct(ref num, ref val);', 'num = item.Key; val = item.Value;')
    elif name == 'HomeRandomRewardItem':
        text = replace(text, '\n{', '\n{\n    public IHomeRandomRewardItemServices Services { get; set; }')
        text = replace(text, 'RandomUtils.Range(0, 100)', 'HomeScheduleRandom.Range(0, 100, Services.RandomRange)')
    elif name == 'HomeRandomAnimalRewardItem':
        text = replace(text, 'private DisposableBag mDisposableBag;', 'private IDisposable mEnvironmentSubscription;')
        text = replace(text, 'mDisposableBag = default;\n\t\tDisposable.AddTo<IDisposable>(MeManager.MainPlayer.OnHomeEnvironmentSkinChanged.Subscribe(OnEnvironmentSkinChanged), ref mDisposableBag);',
            'mEnvironmentSubscription = Services.SubscribeEnvironmentSkinChanged(OnEnvironmentSkinChanged);')
        text = replace(text, 'mDisposableBag.Dispose();', 'mEnvironmentSubscription?.Dispose();\n        mEnvironmentSubscription = null;')
        text = replace(text, 'HomeData.PlayerData.', 'Services.PlayerData.')
        text = replace(text, 'AppearanceAnimUtils.PlayAnimation(', 'HomeWeaponAnimation.PlayAnimation(Services.AnimationBindings,')
    elif name == 'HomeRandomClutterRewardItem':
        text = replace(text, 'private DisposableBag mDisposableBag;', 'private List<IDisposable> mDisposableBag;')
        text = replace(text, 'mDisposableBag = default;', 'mDisposableBag = new List<IDisposable>();')
        for event, callback in (('HomeFurnitureSkinChanged', 'OnFurnitureSkinChanged'), ('HomeEnvironmentSkinChanged', 'OnEnvironmentSkinChanged')):
            text = replace(text, f'Disposable.AddTo<IDisposable>(MeManager.MainPlayer.On{event}.Subscribe({callback}), ref mDisposableBag);',
                f'mDisposableBag.Add(Services.Subscribe{event.removeprefix("Home")}({callback}));')
        text = replace(text, 'mDisposableBag.Dispose();',
            'if (mDisposableBag != null)\n        {\n            foreach (var subscription in mDisposableBag) subscription?.Dispose();\n            mDisposableBag.Clear();\n        }')
        text = replace(text, 'HomeData.PlayerData.', 'Services.PlayerData.', 2)
        text = replace(text, 'HomeSkinConfig.Value.', 'Services.SkinConfiguration.')
        text = replace(text, 'ResourceLoader.LoadAssetByGuid<GameObject>', 'Services.Resources.LoadAssetByGuid<GameObject>')
        text = replace(text, 'AssetOperationHandle<GameObject>', 'Zjcs.Official.ProfessionUI.IProfessionAssetOperation<GameObject>')
        text = replace(text, 'ServiceProviderExtensions.Instantiate(ServiceProvider, assetOperationHandle.Result, mViewSlot, false)',
            'Services.Instantiate(assetOperationHandle.Result, mViewSlot, false)')
        text = replace(text, 'mGo.TryGetComponent<SortingGroup>(ref val)', 'mGo.TryGetComponent<SortingGroup>(out val)')
    text = text.replace('MonoDictionary<', 'Zjcs.Official.ProfessionUI.MonoDictionary<')
    if any(token in text for token in ('[Inject]', 'MeManager.', 'HomeData.PlayerData', 'private DisposableBag ', 'Disposable.AddTo', 'AppearanceAnimUtils.', 'ServiceProviderExtensions.')):
        raise ValueError('Recheck original random reward item boundary: ' + name)
    return text


def prepare():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected original random reward items')
    code = source.prepared_path / 'official-code/client-source'
    originals = [code / (name + '.cs') for name in NAMES]
    inputs = source.verify_code_files(originals + [code / 'AppearanceSystem.Runtime/AppearanceAnimUtils.cs'])
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    outputs = {}

    def write(path, raw):
        key = path.relative_to(ROOT).as_posix()
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(key):
            raise ValueError('Preserve another random-item edit: ' + key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        outputs[key] = sha(raw)

    def meta(path, folder=False):
        identity = hashlib.md5(('zjcs:home-random-reward-items:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
        kind = 'DefaultImporter' if folder else 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'MonoImporter'
        write(Path(str(path) + '.meta'), ('fileFormatVersion: 2\nguid: ' + identity + '\n' +
            ('folderAsset: yes\n' if folder else '') + kind + ':\n  externalObjects: {}\n').encode())

    meta(DEST, True)
    for original in originals:
        target = DEST / original.name
        text = lower(original.stem, original.read_text('utf-8-sig'))
        write(target, ('// Selected original native pickup item; see its source receipt.\n'
            'using System;\nusing System.Collections.Generic;\nusing System.Threading;\nusing UnityEngine;\nusing UnityEngine.Rendering;\n'
            'using Cysharp.Threading.Tasks;\nusing Spine;\nusing Spine.Unity;\n'
            'using Zjcs.Official.HomeActorSchedule;\nusing Zjcs.Official.HomeEntityBindings;\nusing Zjcs.Official.HomeEntityCreation;\n'
            'using Zjcs.Official.HomeFurniture;\nusing Zjcs.Official.HomeSceneInput;\nusing Zjcs.Official.HomeUI;\n'
            'using Object=UnityEngine.Object;\nusing Random=UnityEngine.Random;\n'
            'namespace Zjcs.Official.HomeRandomRewardItems\n{\n' + text.strip() + '\n}\n').encode())
        meta(target)
    template = ROOT / 'scripts/templates/home_random_reward_items/HomeRandomRewardItemServices.cs'
    target = DEST / template.name
    write(target, template.read_bytes()); meta(target)
    definition = DEST / 'Zjcs.Official.HomeRandomRewardItems.asmdef'
    write(definition, (json.dumps(dict(name='Zjcs.Official.HomeRandomRewardItems', references=[
        'Zjcs.Official.HomeActorSchedule','Zjcs.Official.HomeEntityBindings','Zjcs.Official.HomeEntityCreation',
        'Zjcs.Official.HomeFurniture','Zjcs.Official.HomeSceneInput','Zjcs.Official.HomeSkinConfiguration',
        'Zjcs.Official.HomeUI','Zjcs.Official.ProfessionUI','UniTask','spine-unity','spine-csharp']), indent=2) + '\n').encode())
    meta(definition)
    for path in (Path(__file__), template, ROOT / 'scripts/prepare_home_visitor_views.py',
        ROOT / 'assets/reference/home-skin-configuration-source-manifest.json',
        ROOT / 'unity/Assets/Game/Runtime/Official/HomeFurniture/HomeWeaponAnimation.cs',
        ROOT / 'unity/Assets/Game/Runtime/Official/HomeEntityBindings/HomeEntityData.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    validations = [ROOT / name for name in ('scripts/fixtures/home_random_reward_items_validation.cs',
        'assets/reference/home-random-reward-leaves-native-source-manifest.json','assets/reference/home-house-native-source-manifest.json',
        'scripts/test_home_random_reward_items.ps1','scripts/unity_isolated_desktop.ps1','scripts/unity_internal_display.ps1',
        'scripts/validation_workspace.ps1','scripts/assert_home_validation_project.ps1')]
    result = dict(manifest=source.version,inputs=inputs,outputs=outputs,
        validation_inputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in validations if p.exists()},
        adaptations=['Original slots, direction/sorting, claim lock, weather skins, leaf replacement and animation continuation order are retained.',
            'The original appearance animation helper is reused through its existing shared bindings; Unity animation-offset randomness remains separate from common integer randomness.',
            'Only decompiler async syntax, injected owners, subscription syntax and the original out parameter are lowered.'],
        scope='Original native pickup item components. Native resource closure, local reward ownership and complete scene verification remain separate.')
    RECEIPT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Prepared original native pickup items:',len(outputs),'outputs')


if __name__ == '__main__':
    prepare()
