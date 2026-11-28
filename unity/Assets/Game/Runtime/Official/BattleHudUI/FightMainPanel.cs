namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using System;
using System.Collections.Generic;
using UnityEngine;

public class FightMainPanel : GameUIBase, IFightMainPanel, IFightMainPanelCommonContext
{
	public IBattleHudServices Host { get; set; }

	private const int kMaxFlushRound = 3;

	private static readonly IReadOnlyList<CommonMutexConfig> kDefaultCommonModuleMutexConfigs = new CommonMutexConfig[2]
	{
		new BulletScreenMutexSkillConfig(),
		new BulletScreenMutexChatConfig()
	};

	[SerializeField]
	private List<FightPanelModuleSlotProxy> mCommonModuleSlotProxies;

	public FightMainPanelSyncRotateAnimation SyncRotateAnimation;

	[SerializeField]
	private FightMainPanelExtBehaviour mExtBehaviour;

	private readonly List<IFightPanelModule> mCommonModules = new List<IFightPanelModule>();

	private IFightPanelBusinessModule mBusinessModule;

	private readonly List<GameObject> mInstantiatedCommonModuleRoots = new List<GameObject>();

	private readonly Dictionary<Type, IFightPanelModuleService> mCommonModuleServices = new Dictionary<Type, IFightPanelModuleService>();

	private readonly HashSet<Type> mCheckedMutexTargets = new HashSet<Type>();

	private readonly List<Animator> mSlotAnimators = new List<Animator>();

	private bool mIsFlushing;

	private bool mIsFlushDirty;

	private DisposableBag mResourceDisposableBag;

	public IBattleHudSettingsConfig mSettings { private get; set; }

	public IBattleHudResourceLoader ResourceLoader { private get; set; }

	BattleHudFight IFightMainPanel.MyGame => myGame;

	IBattleHudFightSettings IFightMainPanel.FightSettings => mSettings.Value;

	FightMainPanelExtBehaviour IFightMainPanelCommonContext.ExtBehaviour => mExtBehaviour;

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		LoadCommonModules();
		InitCommonModules();
		ActivateCommonModules();
		CollectBusinessModules();
		InitBusinessModules();
		ActivateBusinessModules();
		RequestFlush();
	}

	protected override void OnDisableAndInited()
	{
		if ((Object)(object)SyncRotateAnimation != (Object)null)
		{
			SyncRotateAnimation.RemoveAllSyncProvider();
		}
		DeactivateBusinessModules();
		DeactivateCommonModules();
		DisposeBusinessModules();
		DisposeCommonModules();
		DestroyInstantiatedCommonModules();
		mResourceDisposableBag.Clear();
		base.OnDisableAndInited();
	}

	protected override void OnDestroy()
	{
		mResourceDisposableBag.Dispose();
		base.OnDestroy();
	}

	void IFightMainPanelCommonContext.RequestFlushVisibility()
	{
		RequestFlush();
	}

	private void RequestFlush()
	{
		if (mIsFlushing)
		{
			mIsFlushDirty = true;
			return;
		}
		for (int i = 0; i < 3; i++)
		{
			mIsFlushDirty = false;
			FlushModuleVisibility();
			if (!mIsFlushDirty)
			{
				return;
			}
		}
		mIsFlushDirty = false;
		GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(47, 1, out var enabled);
		if (enabled)
		{
			message.AppendLiteral("[FightMainPanel] flush not converged, maxRound:");
			message.AppendFormatted(3, 0, null, "kMaxFlushRound");
		}
		Log.Error(ref message, null, "RequestFlush", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 115);
	}

	private void FlushModuleVisibility()
	{
		mIsFlushing = true;
		try
		{
			IReadOnlyList<CommonMutexConfig> commonModuleMutexConfigs = GetCommonModuleMutexConfigs();
			CheckMutexTargets(commonModuleMutexConfigs);
			for (int i = 0; i < mCommonModules.Count; i++)
			{
				IFightPanelModule fightPanelModule = mCommonModules[i];
				if (fightPanelModule == null || fightPanelModule.VisibilityOwner != EVisibilityOwner.Panel)
				{
					continue;
				}
				bool flag;
				GLoggerErrorInterpolatedStringHandler message;
				bool enabled;
				try
				{
					flag = fightPanelModule.EvaluateVisible();
				}
				catch (Exception exception)
				{
					message = new GLoggerErrorInterpolatedStringHandler(48, 1, out enabled);
					if (enabled)
					{
						message.AppendLiteral("[FightMainPanel] EvaluateVisible failed, module:");
						message.AppendFormatted(fightPanelModule.GetType().Name, 0, null, "module.GetType().Name");
					}
					Log.Error(exception, ref message, null, "FlushModuleVisibility", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 145);
					continue;
				}
				bool flag2;
				try
				{
					flag2 = IsAllowedByMutex(commonModuleMutexConfigs, fightPanelModule);
				}
				catch (Exception exception2)
				{
					message = new GLoggerErrorInterpolatedStringHandler(49, 1, out enabled);
					if (enabled)
					{
						message.AppendLiteral("[FightMainPanel] IsAllowedByMutex failed, module:");
						message.AppendFormatted(fightPanelModule.GetType().Name, 0, null, "module.GetType().Name");
					}
					Log.Error(exception2, ref message, null, "FlushModuleVisibility", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 157);
					continue;
				}
				bool visible = flag & flag2;
				try
				{
					fightPanelModule.ApplyVisible(visible);
				}
				catch (Exception exception3)
				{
					message = new GLoggerErrorInterpolatedStringHandler(45, 1, out enabled);
					if (enabled)
					{
						message.AppendLiteral("[FightMainPanel] ApplyVisible failed, module:");
						message.AppendFormatted(fightPanelModule.GetType().Name, 0, null, "module.GetType().Name");
					}
					Log.Error(exception3, ref message, null, "FlushModuleVisibility", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 169);
				}
			}
		}
		finally
		{
			mIsFlushing = false;
		}
	}

	private void CheckMutexTargets(IReadOnlyList<CommonMutexConfig> configs)
	{
		for (int i = 0; i < configs.Count; i++)
		{
			CommonMutexConfig commonMutexConfig = configs[i];
			if (commonMutexConfig == null)
			{
				continue;
			}
			try
			{
				CheckMutexTarget(commonMutexConfig);
			}
			catch (Exception exception)
			{
				GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(49, 1, out var enabled);
				if (enabled)
				{
					message.AppendLiteral("[FightMainPanel] CheckMutexTargets failed, index:");
					message.AppendFormatted(i, 0, null, "i");
				}
				Log.Error(exception, ref message, null, "CheckMutexTargets", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 200);
			}
		}
	}

	private void CheckMutexTarget(CommonMutexConfig config)
	{
		Type targetModuleType = config.TargetModuleType;
		if (targetModuleType == null || !mCheckedMutexTargets.Add(targetModuleType))
		{
			return;
		}
		foreach (IFightPanelModule mCommonModule in mCommonModules)
		{
			if (mCommonModule != null && targetModuleType.IsInstanceOfType(mCommonModule) && mCommonModule.VisibilityOwner != EVisibilityOwner.Panel)
			{
				GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(52, 1, out var enabled);
				if (enabled)
				{
					message.AppendLiteral("[FightMainPanel] mutex target is self-owned, module:");
					message.AppendFormatted(mCommonModule.GetType().Name, 0, null, "module.GetType().Name");
				}
				Log.Error(ref message, null, "CheckMutexTarget", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 222);
			}
		}
	}

	private IReadOnlyList<CommonMutexConfig> GetCommonModuleMutexConfigs()
	{
		try
		{
			IReadOnlyList<CommonMutexConfig> readOnlyList = mBusinessModule?.GetCommonModuleMutexConfigs();
			if (readOnlyList != null)
			{
				return readOnlyList;
			}
		}
		catch (Exception exception)
		{
			string value = mBusinessModule?.GetType().Name;
			GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(68, 1, out var enabled);
			if (enabled)
			{
				message.AppendLiteral("[FightMainPanel] GetCommonModuleMutexConfigs failed, businessModule:");
				message.AppendFormatted(value, 0, null, "businessModuleName");
			}
			Log.Error(exception, ref message, null, "GetCommonModuleMutexConfigs", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 241);
		}
		return kDefaultCommonModuleMutexConfigs;
	}

	private bool IsAllowedByMutex(IReadOnlyList<CommonMutexConfig> configs, IFightPanelModule module)
	{
		for (int i = 0; i < configs.Count; i++)
		{
			CommonMutexConfig commonMutexConfig = configs[i];
			if (commonMutexConfig != null && commonMutexConfig.TargetModuleType.IsInstanceOfType(module) && !commonMutexConfig.IsVisibleAllowed(this))
			{
				return false;
			}
		}
		return true;
	}

	public T GetModule<T>() where T : class, IFightPanelModuleService
	{
		if (mCommonModuleServices.TryGetValue(typeof(T), out var value))
		{
			return value as T;
		}
		return null;
	}

	void IFightMainPanelCommonContext.AddSyncRotateAnimationProvider(ISyncRotateAnimationProvider provider)
	{
		if ((Object)(object)SyncRotateAnimation != (Object)null)
		{
			SyncRotateAnimation.AddSyncProvider(provider);
		}
	}

	void IFightMainPanelCommonContext.RemoveSyncRotateAnimationProvider(ISyncRotateAnimationProvider provider)
	{
		if ((Object)(object)SyncRotateAnimation != (Object)null)
		{
			SyncRotateAnimation.RemoveSyncProvider(provider);
		}
	}

	private void LoadCommonModules()
	{
		mCommonModules.Clear();
		mCommonModuleServices.Clear();
		mCheckedMutexTargets.Clear();
		mInstantiatedCommonModuleRoots.Clear();
		if (mCommonModuleSlotProxies == null)
		{
			return;
		}
		for (int i = 0; i < mCommonModuleSlotProxies.Count; i++)
		{
			FightPanelModuleSlotProxy fightPanelModuleSlotProxy = mCommonModuleSlotProxies[i];
			GLoggerErrorInterpolatedStringHandler message;
			bool enabled;
			if (!fightPanelModuleSlotProxy.HasSlot)
			{
				if (fightPanelModuleSlotProxy.HasAsset)
				{
					message = new GLoggerErrorInterpolatedStringHandler(44, 2, out enabled);
					if (enabled)
					{
						message.AppendLiteral("[FightMainPanel] slot is null, index:");
						message.AppendFormatted(i, 0, null, "i");
						message.AppendLiteral(", guid:");
						message.AppendFormatted(fightPanelModuleSlotProxy.AssetGuidProxy.AssetGuid, 0, null, "proxy.AssetGuidProxy.AssetGuid");
					}
					Log.Error(ref message, null, "LoadCommonModules", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 322);
				}
			}
			else if (fightPanelModuleSlotProxy.HasAsset)
			{
				GameObject result = BattleHudDisposable.AddTo<IBattleHudAssetHandle<GameObject>>(ResourceLoader.LoadAssetByGuid<GameObject>(fightPanelModuleSlotProxy.AssetGuidProxy.AssetGuid), ref mResourceDisposableBag).Result;
				IFightPanelModule fightPanelModule = GetCommonModuleFromSlot(fightPanelModuleSlotProxy.Slot, result);
				if (fightPanelModule == null)
				{
					fightPanelModule = InstantiateCommonModule(result, fightPanelModuleSlotProxy.Slot);
				}
				if (fightPanelModule == null)
				{
					message = new GLoggerErrorInterpolatedStringHandler(47, 2, out enabled);
					if (enabled)
					{
						message.AppendLiteral("[FightMainPanel] no module found, index:");
						message.AppendFormatted(i, 0, null, "i");
						message.AppendLiteral(", guid:");
						message.AppendFormatted(fightPanelModuleSlotProxy.AssetGuidProxy.AssetGuid, 0, null, "proxy.AssetGuidProxy.AssetGuid");
					}
					Log.Error(ref message, null, "LoadCommonModules", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 340);
				}
				else
				{
					RegisterCommonModule(fightPanelModule);
				}
			}
			else if (RegisterCommonModules(((Component)fightPanelModuleSlotProxy.Slot).gameObject) == 0)
			{
				message = new GLoggerErrorInterpolatedStringHandler(49, 2, out enabled);
				if (enabled)
				{
					message.AppendLiteral("[FightMainPanel] no module on slot, index:");
					message.AppendFormatted(i, 0, null, "i");
					message.AppendLiteral(", slot:");
					message.AppendFormatted(((Object)fightPanelModuleSlotProxy.Slot).name, 0, null, "proxy.Slot.name");
				}
				Log.Error(ref message, null, "LoadCommonModules", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 350);
			}
		}
		RebindSlotAnimators();
	}

	private void RebindSlotAnimators()
	{
		if (mInstantiatedCommonModuleRoots.Count == 0)
		{
			return;
		}
		mSlotAnimators.Clear();
		foreach (GameObject mInstantiatedCommonModuleRoot in mInstantiatedCommonModuleRoots)
		{
			if ((Object)(object)mInstantiatedCommonModuleRoot == (Object)null)
			{
				continue;
			}
			Transform parent = mInstantiatedCommonModuleRoot.transform.parent;
			if (!((Object)(object)parent == (Object)null))
			{
				Animator componentInParent = ((Component)parent).GetComponentInParent<Animator>(true);
				if ((Object)(object)componentInParent != (Object)null && !mSlotAnimators.Contains(componentInParent))
				{
					mSlotAnimators.Add(componentInParent);
				}
			}
		}
		foreach (Animator mSlotAnimator in mSlotAnimators)
		{
			mSlotAnimator.Rebind();
		}
		mSlotAnimators.Clear();
	}

	private IFightPanelModule InstantiateCommonModule(GameObject prefab, Transform slot)
	{
		if ((Object)(object)prefab == (Object)null || (Object)(object)slot == (Object)null)
		{
			return null;
		}
		GameObject val = BattleHudUIUtils.Instantiate(prefab, slot, EUIInstantiateFlag.AutoActive);
		mInstantiatedCommonModuleRoots.Add(val);
		return GetCommonModule(val);
	}

	private IFightPanelModule GetCommonModuleFromSlot(Transform slot, GameObject prefab)
	{
		if ((Object)(object)slot == (Object)null || (Object)(object)prefab == (Object)null)
		{
			return null;
		}
		IFightPanelModule commonModule = GetCommonModule(prefab);
		if (commonModule == null)
		{
			return null;
		}
		Type type = commonModule.GetType();
		IFightPanelModule commonModule2 = GetCommonModule(((Component)slot).gameObject);
		if (commonModule2 != null && commonModule2.GetType() == type)
		{
			return commonModule2;
		}
		for (int i = 0; i < slot.childCount; i++)
		{
			IFightPanelModule commonModule3 = GetCommonModule(((Component)slot.GetChild(i)).gameObject);
			if (commonModule3 != null && commonModule3.GetType() == type)
			{
				return commonModule3;
			}
		}
		return null;
	}

	private IFightPanelModule GetCommonModule(GameObject go)
	{
		if ((Object)(object)go == (Object)null)
		{
			return null;
		}
		Component[] components = go.GetComponents<Component>();
		for (int i = 0; i < components.Length; i++)
		{
			if (components[i] is IFightPanelModule result)
			{
				return result;
			}
		}
		return null;
	}

	private int RegisterCommonModules(GameObject go)
	{
		if ((Object)(object)go == (Object)null)
		{
			return 0;
		}
		int num = 0;
		Component[] components = go.GetComponents<Component>();
		for (int i = 0; i < components.Length; i++)
		{
			if (components[i] is IFightPanelModule module)
			{
				RegisterCommonModule(module);
				num++;
			}
		}
		return num;
	}

	private void RegisterCommonModule(IFightPanelModule module)
	{
		if (module != null && !mCommonModules.Contains(module))
		{
			mCommonModules.Add(module);
			RegisterCommonModuleService(module);
		}
	}

	private void RegisterCommonModuleService(IFightPanelModule module)
	{
		if (!(module is IFightPanelModuleService fightPanelModuleService))
		{
			return;
		}
		Type[] interfaces = fightPanelModuleService.GetType().GetInterfaces();
		foreach (Type type in interfaces)
		{
			if (type == typeof(IFightPanelModuleService) || !typeof(IFightPanelModuleService).IsAssignableFrom(type))
			{
				continue;
			}
			if (mCommonModuleServices.TryGetValue(type, out var value))
			{
				GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(43, 2, out var enabled);
				if (enabled)
				{
					message.AppendLiteral("[FightMainPanel] service conflict, ");
					message.AppendFormatted(type.Name, 0, null, "interfaceType.Name");
					message.AppendLiteral(", exist:");
					message.AppendFormatted(value.GetType().Name, 0, null, "exist.GetType().Name");
				}
				Log.Error(ref message, null, "RegisterCommonModuleService", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 513);
			}
			mCommonModuleServices[type] = fightPanelModuleService;
		}
	}

	private void InitCommonModules()
	{
		foreach (IFightPanelModule mCommonModule in mCommonModules)
		{
			try
			{
				mCommonModule.Init(this);
			}
			catch (Exception exception)
			{
				GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(50, 1, out var enabled);
				if (enabled)
				{
					message.AppendLiteral("[FightMainPanel] InitCommonModules failed, module:");
					message.AppendFormatted(mCommonModule.GetType().Name, 0, null, "module.GetType().Name");
				}
				Log.Error(exception, ref message, null, "InitCommonModules", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 530);
			}
		}
	}

	private void ActivateCommonModules()
	{
		foreach (IFightPanelModule mCommonModule in mCommonModules)
		{
			try
			{
				mCommonModule.OnActivate();
			}
			catch (Exception exception)
			{
				GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(54, 1, out var enabled);
				if (enabled)
				{
					message.AppendLiteral("[FightMainPanel] ActivateCommonModules failed, module:");
					message.AppendFormatted(mCommonModule.GetType().Name, 0, null, "module.GetType().Name");
				}
				Log.Error(exception, ref message, null, "ActivateCommonModules", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 545);
			}
		}
	}

	private void DeactivateCommonModules()
	{
		for (int num = mCommonModules.Count - 1; num >= 0; num--)
		{
			IFightPanelModule fightPanelModule = mCommonModules[num];
			try
			{
				fightPanelModule.OnDeactivate();
			}
			catch (Exception exception)
			{
				GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(56, 1, out var enabled);
				if (enabled)
				{
					message.AppendLiteral("[FightMainPanel] DeactivateCommonModules failed, module:");
					message.AppendFormatted(fightPanelModule.GetType().Name, 0, null, "module.GetType().Name");
				}
				Log.Error(exception, ref message, null, "DeactivateCommonModules", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 561);
			}
		}
	}

	private void DisposeCommonModules()
	{
		for (int num = mCommonModules.Count - 1; num >= 0; num--)
		{
			IFightPanelModule fightPanelModule = mCommonModules[num];
			try
			{
				fightPanelModule.OnDispose();
			}
			catch (Exception exception)
			{
				GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(53, 1, out var enabled);
				if (enabled)
				{
					message.AppendLiteral("[FightMainPanel] DisposeCommonModules failed, module:");
					message.AppendFormatted(fightPanelModule.GetType().Name, 0, null, "module.GetType().Name");
				}
				Log.Error(exception, ref message, null, "DisposeCommonModules", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 577);
			}
		}
		mCommonModules.Clear();
		mCommonModuleServices.Clear();
	}

	private void DestroyInstantiatedCommonModules()
	{
		foreach (GameObject mInstantiatedCommonModuleRoot in mInstantiatedCommonModuleRoots)
		{
			if ((Object)(object)mInstantiatedCommonModuleRoot != (Object)null)
			{
				Object.Destroy((Object)(object)mInstantiatedCommonModuleRoot);
			}
		}
		mInstantiatedCommonModuleRoots.Clear();
	}

	private void CollectBusinessModules()
	{
		mBusinessModule = null;
		Component[] componentsInChildren = ((Component)this).GetComponentsInChildren<Component>(true);
		for (int i = 0; i < componentsInChildren.Length; i++)
		{
			if (!(componentsInChildren[i] is IFightPanelBusinessModule fightPanelBusinessModule))
			{
				continue;
			}
			if (mBusinessModule != null)
			{
				GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(52, 2, out var enabled);
				if (enabled)
				{
					message.AppendLiteral("[FightMainPanel] Multiple business modules found: ");
					message.AppendFormatted(mBusinessModule.GetType().Name, 0, null, "mBusinessModule.GetType().Name");
					message.AppendLiteral(", ");
					message.AppendFormatted(fightPanelBusinessModule.GetType().Name, 0, null, "module.GetType().Name");
				}
				Log.Error(ref message, null, "CollectBusinessModules", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 612);
			}
			else
			{
				mBusinessModule = fightPanelBusinessModule;
			}
		}
	}

	private void InitBusinessModules()
	{
		IFightPanelBusinessModule fightPanelBusinessModule = mBusinessModule;
		try
		{
			fightPanelBusinessModule?.Init(this);
		}
		catch (Exception exception)
		{
			GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(52, 1, out var enabled);
			if (enabled)
			{
				message.AppendLiteral("[FightMainPanel] InitBusinessModules failed, module:");
				message.AppendFormatted(fightPanelBusinessModule.GetType().Name, 0, null, "module.GetType().Name");
			}
			Log.Error(exception, ref message, null, "InitBusinessModules", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 629);
		}
	}

	private void ActivateBusinessModules()
	{
		IFightPanelBusinessModule fightPanelBusinessModule = mBusinessModule;
		try
		{
			fightPanelBusinessModule?.OnActivate();
		}
		catch (Exception exception)
		{
			GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(56, 1, out var enabled);
			if (enabled)
			{
				message.AppendLiteral("[FightMainPanel] ActivateBusinessModules failed, module:");
				message.AppendFormatted(fightPanelBusinessModule.GetType().Name, 0, null, "module.GetType().Name");
			}
			Log.Error(exception, ref message, null, "ActivateBusinessModules", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 642);
		}
	}

	private void DeactivateBusinessModules()
	{
		IFightPanelBusinessModule fightPanelBusinessModule = mBusinessModule;
		try
		{
			fightPanelBusinessModule?.OnDeactivate();
		}
		catch (Exception exception)
		{
			GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(58, 1, out var enabled);
			if (enabled)
			{
				message.AppendLiteral("[FightMainPanel] DeactivateBusinessModules failed, module:");
				message.AppendFormatted(fightPanelBusinessModule.GetType().Name, 0, null, "module.GetType().Name");
			}
			Log.Error(exception, ref message, null, "DeactivateBusinessModules", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 655);
		}
	}

	private void DisposeBusinessModules()
	{
		IFightPanelBusinessModule fightPanelBusinessModule = mBusinessModule;
		try
		{
			fightPanelBusinessModule?.OnDispose();
		}
		catch (Exception exception)
		{
			GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(55, 1, out var enabled);
			if (enabled)
			{
				message.AppendLiteral("[FightMainPanel] DisposeBusinessModules failed, module:");
				message.AppendFormatted(fightPanelBusinessModule.GetType().Name, 0, null, "module.GetType().Name");
			}
			Log.Error(exception, ref message, null, "DisposeBusinessModules", "/Volumes/Data/Projects/idleXX_cn_release_android/Client/Assets/Scripts/UI/Fight/MainPanel/FightMainPanel.cs", 668);
		}
		mBusinessModule = null;
	}
}

}
