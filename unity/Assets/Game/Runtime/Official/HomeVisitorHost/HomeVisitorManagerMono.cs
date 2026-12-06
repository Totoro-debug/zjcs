// Selected official native visitor host; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Pool;
using Zjcs.Official.HomeVisitorViews;
using Zjcs.Official.HomeVisitorMotion;
using Zjcs.Official.HomeVisitorSpots;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorHost
{
public class HomeVisitorManagerMono : MonoBehaviour
{
    public IHomeVisitorHostServices Services { get; set; }
	[SerializeField]
	private Transform mSlot;

	[SerializeField]
	private HomeVisitorSpotManager mSpotManager;

	[SerializeField]
	private MonoDictionary<HomeVisitorType, HomeVisitorView> mVisitorViewDict;

	private LinkedList<IHomeVisitorData> mHomeVisitorWaitList = new LinkedList<IHomeVisitorData>();

	private ObjectPool<HomeVisitorController> mControllerPool;

	private List<HomeVisitorController> mControllers = new List<HomeVisitorController>();

	private Dictionary<int, HomeVisitorController> mDisPlayVisitorDict = new Dictionary<int, HomeVisitorController>();

	private List<IDisposable> mDisposableBag;

	private void Awake()
	{
		mControllerPool = new ObjectPool<HomeVisitorController>((Func<HomeVisitorController>)(() => new HomeVisitorController()), (Action<HomeVisitorController>)null, (Action<HomeVisitorController>)((HomeVisitorController controller) =>
		{
			controller.Clear();
		}), (Action<HomeVisitorController>)null, true, 10, 10000);
		mDisposableBag = default;
	}

	private void OnEnable()
	{
		mDisposableBag = new List<IDisposable>();
		mDisposableBag.Add(Services.SubscribePostHomeChange(OnPostHomeChange));
		mDisposableBag.Add(Services.SubscribeVisitorAdd(OnVisitorAdd));
		mDisposableBag.Add(Services.SubscribeVisitorRemove(OnVisitorRemove));
		mDisposableBag.Add(Services.SubscribeVisitorRefresh(OnVisitorRefresh));
		TryInitAll();
	}

	private void OnDisable()
	{
		if (mDisposableBag != null)
        {
            foreach (var subscription in mDisposableBag) subscription?.Dispose();
            mDisposableBag.Clear();
        }
	}

	private void Update()
	{
		if (mControllers.Count != 0)
		{
			float deltaTime = Time.deltaTime;
			for (int num = mControllers.Count - 1; num >= 0; num--)
			{
				mControllers[num].Update(deltaTime);
			}
		}
	}

	private void OnPostHomeChange()
	{
		TryInitAll();
	}

	private void OnVisitorAdd(IHomeVisitorData visitorData)
	{
		if (visitorData is HomePlayerVisitorData homePlayerVisitorData && homePlayerVisitorData.PlayerId == Services.MainPlayerId)
		{
			AddDisplayVisitor(visitorData, immediately: false, (HomeVisitorController controller) =>
			{
				controller.SetCreatePos();
			});
		}
		else
		{
			mHomeVisitorWaitList.AddLast(visitorData);
			TryDisplayVisitor();
		}
	}

	private void OnVisitorRemove(IHomeVisitorData visitorData)
	{
		if (mHomeVisitorWaitList.Remove(visitorData) || !mDisPlayVisitorDict.TryGetValue(visitorData.Index, out var controller))
		{
			return;
		}
		controller.Disappear(() =>
		{
			if ((Object)(object)controller.View != (Object)null)
			{
				Object.Destroy((Object)(object)((Component)controller.View).gameObject);
			}
			mControllers.Remove(controller);
			mControllerPool.Release(controller);
			mDisPlayVisitorDict.Remove(visitorData.Index);
			TryDisplayVisitor();
		});
	}

	private void OnVisitorRefresh()
	{
		TryInitAll();
	}

	private void TryInitAll()
	{
		mSpotManager.InitIfNeeded();
		mHomeVisitorWaitList.Clear();
		foreach (IHomeVisitorData visitor in Services.VisitorList)
		{
			mHomeVisitorWaitList.AddLast(visitor);
		}
		ReleaseAll();
		int maxDisplayVisitorCount = Services.MaxDisplayVisitorCount;
		while (mDisPlayVisitorDict.Count < maxDisplayVisitorCount && mHomeVisitorWaitList.Count > 0)
		{
			LinkedListNode<IHomeVisitorData> first = mHomeVisitorWaitList.First;
			mHomeVisitorWaitList.Remove(first);
			AddDisplayVisitor(first.Value, immediately: true, (HomeVisitorController controller) =>
			{
				controller.MoveSpotImmediately();
			});
		}
	}

	private void TryDisplayVisitor()
	{
		if (mHomeVisitorWaitList.Count != 0 && mDisPlayVisitorDict.Count < Services.MaxDisplayVisitorCount)
		{
			LinkedListNode<IHomeVisitorData> first = mHomeVisitorWaitList.First;
			mHomeVisitorWaitList.Remove(first);
			AddDisplayVisitor(first.Value, immediately: false, (HomeVisitorController controller) =>
			{
				controller.SetCreatePos();
			});
		}
	}

	private void AddDisplayVisitor(IHomeVisitorData visitorData, bool immediately, Action<HomeVisitorController> onInit = null)
	{
		if (mDisPlayVisitorDict.ContainsKey(visitorData.Index))
		{
			return;
		}
		HomeVisitorView visitorViewPrefab = GetVisitorViewPrefab(visitorData.VisitorType);
		if ((Object)(object)visitorViewPrefab == (Object)null)
		{
			Debug.LogError("not exist visitor prefab for type:" + (visitorData.VisitorType));
		}
		else
		{
			HomeVisitorView homeVisitorView = Services.Instantiate(visitorViewPrefab, mSlot, false);
			homeVisitorView.Init(visitorData);
			HomeVisitorController homeVisitorController = mControllerPool.Get();
			homeVisitorController.Init(homeVisitorView, mSpotManager, immediately, onInit);
			mDisPlayVisitorDict.Add(visitorData.Index, homeVisitorController);
			mControllers.Add(homeVisitorController);
		}
	}

	private void ReleaseAll()
	{
		int num = default;
		HomeVisitorController homeVisitorController = default;
		foreach (KeyValuePair<int, HomeVisitorController> item in mDisPlayVisitorDict)
		{
			num = item.Key;
            homeVisitorController = item.Value;
			HomeVisitorController homeVisitorController2 = homeVisitorController;
			Object.Destroy((Object)(object)((Component)homeVisitorController2.View).gameObject);
			mControllerPool.Release(homeVisitorController2);
		}
		mDisPlayVisitorDict.Clear();
		mControllers.Clear();
	}

	private HomeVisitorView GetVisitorViewPrefab(HomeVisitorType visitorType)
	{
		if (mVisitorViewDict.TryGetValue(visitorType, out var value))
		{
			return value;
		}
		Debug.LogError("没有配置访客类型对应的Prefab：" + (visitorType));
		return null;
	}
}
}
