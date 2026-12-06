// Selected official native visitor entrance; see its source receipt.
using System;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Spine.Unity;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.MapTracking;
using Zjcs.Official.WorldUI;
namespace Zjcs.Official.HomeVisitorEntrance
{
public class CountRedDotSprite : CountRedDotBase
{
	[SerializeField]
	private WorldStateSwitcher<bool> mIsMaxStateSwitcher;

	[SerializeField]
	private long mMaxCount = 99L;

	public override void SetCount(long count)
	{
		try
		{
			bool flag = count >= mMaxCount;
			mIsMaxStateSwitcher.SetState(flag);
			if (!flag)
			{
				mCountLanguage.SetKey("{0}", count);
			}
		}
		catch (Exception exception)
		{
			Debug.LogError("CountRedDotSprite set count error: " + exception);
		}
	}
}
}
