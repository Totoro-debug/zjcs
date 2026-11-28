namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using UnityEngine;

public abstract class FightPanelModuleBase : MonoBehaviour, IFightPanelModule
{
	private DisposableBag mDisposableBag;

	public IBattleHudFightRoot mFightRoot { protected get; set; }

	public IBattleHudResourceLoader ResourceLoader { private get; set; }

	protected IFightMainPanelCommonContext Panel { get; private set; }

	protected BattleHudFight myGame
	{
		get
		{
			if (mFightRoot == null || !mFightRoot.HasFightRoot)
			{
				return null;
			}
			return mFightRoot.Fight;
		}
	}

	public abstract EVisibilityOwner VisibilityOwner { get; }

	public virtual void Init(IFightMainPanelCommonContext panel)
	{
		Panel = panel;
		mDisposableBag = default;
	}

	public virtual void OnActivate()
	{
	}

	public virtual void OnDeactivate()
	{
	}

	public virtual void OnDispose()
	{
		mDisposableBag.Dispose();
		Panel = null;
	}

	public virtual bool EvaluateVisible()
	{
		return true;
	}

	public virtual void ApplyVisible(bool visible)
	{
		if (((Component)this).gameObject.activeSelf != visible)
		{
			((Component)this).gameObject.SetActive(visible);
			OnVisibleChanged(visible);
		}
	}

	public virtual void OnVisibleChanged(bool visible)
	{
	}

	protected void SetModuleVisible(bool visible)
	{
		((Component)this).gameObject.SetActive(visible);
	}

	protected T GetOrInstantiate<T>(AssetGuidProxy<GameObject> assetGuid, Transform parent, T component) where T : Component
	{
		if ((Object)(object)component != (Object)null)
		{
			return component;
		}
		GLoggerErrorInterpolatedStringHandler message;
		bool enabled;
		if (assetGuid == null || !assetGuid.IsValid)
		{
			message = new GLoggerErrorInterpolatedStringHandler(70, 1, out enabled);
			if (enabled)
			{
				message.AppendLiteral("[FightPanelModuleBase] GetOrInstantiate invalid asset guid, component:");
				message.AppendFormatted(typeof(T).Name, 0, null, "typeof(T).Name");
			}
			Log.Error(ref message, null, "GetOrInstantiate", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/Module/FightPanelModule.cs", 186);
			return default;
		}
		if ((Object)(object)parent == (Object)null)
		{
			message = new GLoggerErrorInterpolatedStringHandler(66, 1, out enabled);
			if (enabled)
			{
				message.AppendLiteral("[FightPanelModuleBase] GetOrInstantiate parent is null, component:");
				message.AppendFormatted(typeof(T).Name, 0, null, "typeof(T).Name");
			}
			Log.Error(ref message, null, "GetOrInstantiate", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/Module/FightPanelModule.cs", 192);
			return default;
		}
		return BattleHudUIUtils.Instantiate<T>(BattleHudDisposable.AddTo<IBattleHudAssetHandle<GameObject>>(ResourceLoader.LoadAssetByGuid<GameObject>(assetGuid.AssetGuid), ref mDisposableBag).Result, parent, EUIInstantiateFlag.AutoActive);
	}
}

}
