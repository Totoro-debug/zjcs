// Complete current original class; see map-hp-slider-effect receipt.
using System;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.World.Map13EntityRendering;
using Object=UnityEngine.Object;
namespace Zjcs.Official.BattleUnitUI
{
public class HpSliderEffectMap : HpSliderEffect
{
	[Header("本体显隐动画")]
	public bool OnlyUpdateShow;

	public Animator FadeAnimator;

	public string FadeAnimatorInitBoolKey;

	public string FadeAnimatorPlayBoolKey;

	[Header("地图专用的表现控制开关")]
	public bool WhenMapFront;

	private int mFadeAnimatorInitBoolKeyHash;

	private int mFadeAnimatorPlayBoolKeyHash;

	private Func<bool> mFuncIsMapInFront;

    protected IMapHpSliderEffectServices MapRootManagerProxy {get;private set;}
    public void ConfigureMap(IMapHpSliderEffectServices services)
    {MapRootManagerProxy=services??throw new ArgumentNullException(nameof(services));}

	protected override void Awake()
	{
		base.Awake();
		mFadeAnimatorInitBoolKeyHash = Animator.StringToHash(FadeAnimatorInitBoolKey);
		mFadeAnimatorPlayBoolKeyHash = Animator.StringToHash(FadeAnimatorPlayBoolKey);
		mFuncIsMapInFront = IsMapInFront;
	}

	private void OnEnable()
	{
		FadeAnimator.SetBool(mFadeAnimatorInitBoolKeyHash, OnlyUpdateShow);
	}

	protected override bool Play(float preHp)
	{
		if (base.Play(preHp))
		{
			PlayFadeAnim(isPlaying: true);
			return true;
		}
		return false;
	}

	protected override void Stop()
	{
		base.Stop();
		PlayFadeAnim(isPlaying: false);
	}

    protected override async UniTask DoUpdateHpTask(SlicedFilledRender slider,float hpFrom,CancellationToken token)
    {
        if(WhenMapFront)
        {
            if((Object)(object)MapRootManagerProxy.MapRoot==(Object)null || !MapRootManagerProxy.LoadingPanelAvailable)return;
            await UniTask.WaitUntil(mFuncIsMapInFront,(PlayerLoopTiming)8,token,false);
        }
        await base.DoUpdateHpTask(slider,hpFrom,token);
    }

	private void PlayFadeAnim(bool isPlaying)
	{
		if (OnlyUpdateShow)
		{
			FadeAnimator.SetBool(mFadeAnimatorPlayBoolKeyHash, isPlaying);
		}
	}

	private bool IsMapInFront()
	{
		if ((Object)(object)MapRootManagerProxy.MapRoot == (Object)null || !MapRootManagerProxy.LoadingPanelAvailable)
		{
			return false;
		}
		if (MapRootManagerProxy.IsFront)
		{
			return MapRootManagerProxy.SplashHidden;
		}
		return false;
	}
}

}
