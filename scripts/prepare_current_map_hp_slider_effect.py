"""Restore the full current map HP effect and verify its shared battle base."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta
from prepare_unity_story_playable_requests import method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/BattleUnitUI'
RECEIPT=ROOT/'assets/reference/official-map/current-map-hp-slider-effect-source-manifest.json'
BASE_ASYNC='''protected virtual async UniTask DoUpdateHpTask(SlicedFilledRender slider, float hpFrom, CancellationToken token)
    {
        mCurrentValue = hpFrom;
        float changeHp = Value - mCurrentValue;
        float passTime = 0f;
        while (passTime <= OnceUpdateDurationS)
        {
            mCurrentValue = hpFrom + changeHp * passTime / OnceUpdateDurationS;
            if (mCurrentValue < Value) mCurrentValue = Mathf.Clamp(mCurrentValue, mCurrentValue, Value);
            else mCurrentValue = Mathf.Clamp(mCurrentValue, Value, mCurrentValue);
            float sizeX = GetSizeX(mCurrentValue);
            slider.FillAmount = sizeX;
            if (changeHp > 0f) EffectFollow(sizeX * myMaxSizeX - HpAddEffectTsf.parent.localPosition.x);
            await UniTask.NextFrame(token, false);
            passTime += Time.deltaTime;
        }
        Stop();
    }'''

def normalize(text):return re.sub(r'\s+','',re.sub(r'//[^\n]*','',text))
def clean(text):
    text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
    return re.sub(r'(?m)^\s*\[Rename\([^\n]*\n','',text)

def verify_base(code):
    original=(code/'HpSliderEffect.cs').read_text('utf-8-sig')
    text='public class HpSliderEffect : MonoBehaviour\n{\n'+original[original.index('\tpublic SlicedFilledRender ShieldSlider;'):]
    text=clean(text)
    a=text.index('\t[AsyncStateMachine(');b=text.index('\n\tprotected virtual void Stop()',a)
    text=text[:a]+BASE_ASYNC+'\n'+text[b:]
    text=text.replace('UniTaskExtensions.Forget(DoUpdateHpTask(slicedFilledRender, hpFrom, mCancellationToken.Token));','DoUpdateHpTask(slicedFilledRender, hpFrom, mCancellationToken.Token).Forget();')
    installed=method((DEST/'HpSliderEffect.cs').read_text('utf8'),'public class HpSliderEffect')
    if normalize(text)!=normalize(installed):raise ValueError('Shared full HP effect differs from adapted current source')
    return dict(complete_class_tokens_sha256=sha(normalize(text).encode()),
        state_machine_sha256=sha(method(original,'private struct _003CDoUpdateHpTask_003Ed__26').encode()))

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code/client-source'
    inputs=source.verify_code_files([code/'HpSliderEffect.cs',code/'HpSliderEffectMap.cs'])
    base=verify_base(code)
    original=(code/'HpSliderEffectMap.cs').read_text('utf-8-sig')
    text='public class HpSliderEffectMap : HpSliderEffect\n{\n'+original[original.index('\t[Header("本体显隐动画")]'):]
    text=clean(text)
    a=text.index('\t[Inject]');b=text.index('\n\tprotected override void Awake()',a)
    text=text[:a]+'''    protected IMapHpSliderEffectServices MapRootManagerProxy {get;private set;}
    public void ConfigureMap(IMapHpSliderEffectServices services)
    {MapRootManagerProxy=services??throw new ArgumentNullException(nameof(services));}
'''+text[b:]
    a=text.index('\t[AsyncStateMachine(');b=text.index('\n\tprivate void PlayFadeAnim',a)
    text=text[:a]+'''    protected override async UniTask DoUpdateHpTask(SlicedFilledRender slider,float hpFrom,CancellationToken token)
    {
        if(WhenMapFront)
        {
            if((Object)(object)MapRootManagerProxy.MapRoot==(Object)null || !MapRootManagerProxy.LoadingPanelAvailable)return;
            await UniTask.WaitUntil(mFuncIsMapInFront,(PlayerLoopTiming)8,token,false);
        }
        await base.DoUpdateHpTask(slider,hpFrom,token);
    }
'''+text[b:]
    text=text.replace('LoadingPanelManager.Instance == null','!MapRootManagerProxy.LoadingPanelAvailable')
    text=text.replace('LoadingPanelManager.Instance.SplashStatus == SplashStatus.Hide','MapRootManagerProxy.SplashHidden')
    header='''// Complete current original class; see map-hp-slider-effect receipt.
using System;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.World.Map13EntityRendering;
using Object=UnityEngine.Object;
namespace Zjcs.Official.BattleUnitUI
{
'''
    target=DEST/'HpSliderEffectMap.cs';target.write_text('\n'.join(l.rstrip() for l in (header+text+'\n}\n').splitlines())+'\n','utf8',newline='\n');meta(target)
    meta(DEST/'MapHpSliderEffectServices.cs')
    for p in (Path(__file__),DEST/'HpSliderEffect.cs',ROOT/'scripts/fixtures/map_hp_slider_effect_checks.cs',
        ROOT/'scripts/prepare_current_map_hp_slider_effect_validation.py'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for f in (target,DEST/'MapHpSliderEffectServices.cs') for p in (f,Path(str(f)+'.meta'))}
    proof=dict(manifest=source.version,inputs=inputs,outputs=outputs,shared_base=base,
        async_state_machine_sha256=sha(method(original,'private struct _003CDoUpdateHpTask_003Ed__16').encode()),
        scope='Complete original map HP effect with the original async state machine reconstructed. Reuses the verified complete shared battle HP effect. Preserves map/loading availability guards, LastPostLateUpdate wait, base animation/cancellation, init/play animator bools and stop order. Real map/loading bindings and full player hierarchy still require integration.')
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
