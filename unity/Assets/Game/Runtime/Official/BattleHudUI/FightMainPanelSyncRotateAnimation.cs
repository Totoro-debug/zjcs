namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using System.Collections.Generic;
using UnityEngine;

public class FightMainPanelSyncRotateAnimation : GameUIBase
{
	[SerializeField]
	private Vector3 mSpeed;

	[SerializeField]
	private List<Transform> mSyncRotateObjects;

	private HashSet<ISyncRotateAnimationProvider> mNewRuntimeSyncProviders;

	private List<ISyncRotateAnimationProvider> mRuntimeSyncProviders;

	private Vector3 mAccRotateValue;

	public void AddSyncProvider(ISyncRotateAnimationProvider syncObjectProvider)
	{
		if (syncObjectProvider != null)
		{
			if (mNewRuntimeSyncProviders == null)
			{
				mNewRuntimeSyncProviders = new HashSet<ISyncRotateAnimationProvider>();
			}
			mNewRuntimeSyncProviders.Add(syncObjectProvider);
			if (mRuntimeSyncProviders == null)
			{
				mRuntimeSyncProviders = new List<ISyncRotateAnimationProvider>();
			}
			mRuntimeSyncProviders.Add(syncObjectProvider);
		}
	}

	public void RemoveSyncProvider(ISyncRotateAnimationProvider syncObjectProvider)
	{
		if (syncObjectProvider != null && mRuntimeSyncProviders != null && mRuntimeSyncProviders.Count != 0)
		{
			mRuntimeSyncProviders.Remove(syncObjectProvider);
		}
	}

	public void RemoveAllSyncProvider()
	{
		if (mNewRuntimeSyncProviders != null)
		{
			mNewRuntimeSyncProviders.Clear();
		}
		if (mRuntimeSyncProviders != null)
		{
			mRuntimeSyncProviders.Clear();
		}
	}

	private void Update()
	{
		if (!NeedUpdate())
		{
			return;
		}
		Vector3 val = mSpeed * Time.deltaTime;
		mAccRotateValue += val;
		if (mSyncRotateObjects != null)
		{
			foreach (Transform mSyncRotateObject in mSyncRotateObjects)
			{
				mSyncRotateObject.Rotate(val, (Space)1);
			}
		}
		if (mRuntimeSyncProviders != null)
		{
			foreach (ISyncRotateAnimationProvider mRuntimeSyncProvider in mRuntimeSyncProviders)
			{
				Transform syncObject = mRuntimeSyncProvider.GetSyncObject();
				if (!((Object)(object)syncObject == (Object)null))
				{
					Vector3 val2 = val;
					if (mNewRuntimeSyncProviders.Contains(mRuntimeSyncProvider))
					{
						syncObject.rotation = Quaternion.identity;
						val2 = mAccRotateValue;
					}
					syncObject.Rotate(val2, (Space)1);
				}
			}
		}
		if (mNewRuntimeSyncProviders != null && mNewRuntimeSyncProviders.Count > 0)
		{
			mNewRuntimeSyncProviders.Clear();
		}
	}

	protected override void OnDisableAndInited()
	{
		RemoveAllSyncProvider();
		base.OnDisableAndInited();
	}

	private bool NeedUpdate()
	{
		if (mSyncRotateObjects != null && mSyncRotateObjects.Count > 0)
		{
			return true;
		}
		if (mRuntimeSyncProviders != null && mRuntimeSyncProviders.Count > 0)
		{
			return true;
		}
		return false;
	}
}

}
