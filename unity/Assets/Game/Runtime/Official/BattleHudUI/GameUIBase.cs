namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using System;
using UnityEngine;

public class GameUIBase : UIBase
{
	protected bool myInited;

	private BattleHudFight mGame;

	public IBattleHudFightRoot mFightRoot { protected get; set; }

	protected BattleHudFight myGame
	{
		get
		{
			if ((Object)(object)mGame != (Object)null)
			{
				return mGame;
			}
			if (mFightRoot.HasFightRoot)
			{
				mGame = mFightRoot.Fight;
			}
			return mGame;
		}
	}

	protected override void Start()
	{
		base.Start();
		if (mFightRoot.HasFightRoot)
		{
			if (mFightRoot.Initialized)
			{
				Instance_OnGameInited();
			}
			mFightRoot.OnInitialized += new Action(Instance_OnGameInited);
		}
	}

	protected override void OnDestroy()
	{
		base.OnDestroy();
		if (mFightRoot.HasFightRoot)
		{
			mFightRoot.OnInitialized -= new Action(Instance_OnGameInited);
		}
	}

	private void Instance_OnGameInited()
	{
		if (mFightRoot.HasFightRoot && !((Object)(object)mFightRoot.Fight == (Object)null))
		{
			InitWrapper(null);
		}
	}
}

}
