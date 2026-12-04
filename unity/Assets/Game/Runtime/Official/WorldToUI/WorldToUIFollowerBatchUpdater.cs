// Complete current original implementation; see world-to-ui-followers receipt.
namespace Zjcs.Official.WorldToUI
{
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class WorldToUIFollowerBatchUpdater : MonoBehaviour
{
	private struct TransformPair
	{
		public Transform TargetTransform;
		public Transform FollowerTransform;
		public TransformPair(Transform targetTransform,Transform followerTransform){TargetTransform=targetTransform;FollowerTransform=followerTransform;}
	}

	private List<TransformPair> mTransformPairs;

	[SerializeField]
	private float mDefaultCameraOrthographicSize = 5f;

	private Camera mMainCamera;

	private float mCanvasHeightScale;

	private Matrix4x4 mFillMatrix;

	[SerializeField]
	private Canvas mCanvas;

	[SerializeField]
	private WorldToUIFollowerPool mPool;

	[SerializeField]
	private Transform mViewPort;

	private Dictionary<Transform, (int index, WorldToUIFollower follower)> mTargetFollowersDict;

	private int mCounter;

	private bool mIsInit;

	private bool mIsShow = true;

    private IWorldToUIManager WorldToUIManager { get; set; }
    public void Configure(IWorldToUIManager manager)
    {
        if(gameObject.activeInHierarchy)throw new System.InvalidOperationException("Bind the inactive original world-to-UI updater.");
        WorldToUIManager=manager??throw new System.ArgumentNullException(nameof(manager));
    }

	private void Awake()
	{
		mTargetFollowersDict = new Dictionary<Transform, (int, WorldToUIFollower)>();
		mTransformPairs = new List<TransformPair>();
		mIsShow = true;
	}

	private void OnEnable()
	{
		WorldToUIManager.RegisterUpdater(this);
	}

	private void OnDisable()
	{
		if (WorldToUIManager != null)
		{
			WorldToUIManager.UnregisterUpdater(this);
		}
	}

	private void Start()
	{
		mIsInit = false;
	}

	public void Show()
	{
		mIsShow = true;
		((Component)mViewPort).transform.localScale = Vector3.one;
	}

	public void Hide()
	{
		mIsShow = false;
		((Component)mViewPort).transform.localScale = Vector3.zero;
	}

	public void AddAttachment(Transform target, WorldToUIFollowerAttachment attatchment)
	{
		if (!mIsInit)
		{
			PreProcessionData();
		}
		if ((Object)(object)target == (Object)null)
		{
			Debug.LogError("无法跟踪空的物件， "+attatchment.gameObject.name);
		}
		else
		{
			if (!mTargetFollowersDict.TryGetValue(target, out (int, WorldToUIFollower) value))
			{
				RegisterTarget(target, out value);
			}
			value.Item2.RegisterAttachment(attatchment);
		}
	}

	public void RemoveFollower(WorldToUIFollower follower)
	{
		UnregisterTarget(follower.TargetTransform);
	}

	private void RegisterTarget(Transform target, out (int index, WorldToUIFollower follower) followerInfo)
	{
		WorldToUIFollower worldToUIFollower = mPool.BorrowFollower(mViewPort);
		worldToUIFollower.Init(target, this);
		mTransformPairs.Add(new TransformPair(target, ((Component)worldToUIFollower).transform));
		followerInfo = (index: mCounter, follower: worldToUIFollower);
		mTargetFollowersDict.Add(target, followerInfo);
		mCounter++;
	}

	private void UnregisterTarget(Transform target)
	{
		var (num, follower) = mTargetFollowersDict[target];
		mTargetFollowersDict.Remove(target);
		mCounter--;
		if (num != mCounter)
		{
			mTransformPairs[num] = mTransformPairs[mCounter];
			Transform targetTransform = mTransformPairs[mCounter].TargetTransform;
			WorldToUIFollower item = mTargetFollowersDict[targetTransform].follower;
			mTargetFollowersDict[targetTransform] = (num, item);
		}
		mTransformPairs.RemoveAt(mCounter);
		mPool.RecycleFollower(follower);
	}

	private void PreProcessionData()
	{
		Camera main = Camera.main;
		if (!((Object)(object)main == (Object)null))
		{
			mMainCamera = main;
			Canvas rootCanvas = mCanvas.rootCanvas;
			Rect pixelRect = rootCanvas.pixelRect;
			float scaleFactor = rootCanvas.scaleFactor;
			float y = ((Component)rootCanvas).GetComponent<CanvasScaler>().referenceResolution.y;
			Rect rect = ((Component)rootCanvas).GetComponent<RectTransform>().rect;
			float height = rect.height;
			mCanvasHeightScale = height / y;
			mFillMatrix = new Matrix4x4(new Vector4(pixelRect.width / scaleFactor * 0.5f, 0f, 0f, 0f), new Vector4(0f, pixelRect.height / scaleFactor * 0.5f, 0f, 0f), Vector4.zero, new Vector4(0f, 0f, 0f, 1f / scaleFactor));
			mIsInit = true;
		}
	}

	private void LateUpdate()
	{
		if (mCounter <= 0)
		{
			return;
		}
		if (!mIsInit || (Object)(object)mMainCamera == (Object)null)
		{
			PreProcessionData();
		}
		else
		{
			if (!mIsShow)
			{
				return;
			}
			Vector3 one = Vector3.one;
			float orthographicSize = mMainCamera.orthographicSize;
			one.x = (one.y = mDefaultCameraOrthographicSize / orthographicSize * mCanvasHeightScale);
			Matrix4x4 val = mFillMatrix * mMainCamera.projectionMatrix * mMainCamera.worldToCameraMatrix;
			Vector3 position = ((Component)mMainCamera).transform.position;
			float aspect = mMainCamera.aspect;
			float num = (orthographicSize + 0.5f) * (orthographicSize + 0.5f);
			float num2 = num * aspect * aspect;
			for (int i = 0; i < mCounter; i++)
			{
				TransformPair transformPair = mTransformPairs[i];
				Vector3 position2 = transformPair.TargetTransform.position;
				Vector3 val2 = position2 - position;
				if (val2.x * val2.x < num2 && val2.y * val2.y < num)
				{
					Transform followerTransform = transformPair.FollowerTransform;
					followerTransform.localScale = one;
					followerTransform.localPosition = val.MultiplyPoint3x4(position2);
				}
				else
				{
					transformPair.FollowerTransform.localScale = Vector3.zero;
				}
			}
		}
	}
}
}
