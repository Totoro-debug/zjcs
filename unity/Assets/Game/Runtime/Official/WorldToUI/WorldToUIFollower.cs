// Complete current original implementation; see world-to-ui-followers receipt.
namespace Zjcs.Official.WorldToUI
{
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;
using System.Collections.Generic;
using UnityEngine;

public class WorldToUIFollower : MonoBehaviour, IGameObjectPoolItem
{
	[SerializeField]
	private RectTransform mRectTransform;

	private List<WorldToUIFollowerAttachment> mAttachments;

	private Transform mTargetTransform;

	private WorldToUIFollowerBatchUpdater mUpdater;

	public Transform TargetTransform => mTargetTransform;

	public RectTransform RectTransform => mRectTransform;

	public void Init(Transform targetTransform, WorldToUIFollowerBatchUpdater batchUpdater)
	{
		mTargetTransform = targetTransform;
		mUpdater = batchUpdater;
	}

	public void RegisterAttachment(WorldToUIFollowerAttachment attachment)
	{
		((Component)attachment).transform.SetParent(((Component)this).transform, false);
		mAttachments.Add(attachment);
		attachment.BindFollower(this);
	}

	public void UnregisterAttachment(WorldToUIFollowerAttachment attachment)
	{
		mAttachments.Remove(attachment);
		if (mAttachments.Count <= 0)
		{
			mUpdater.RemoveFollower(this);
		}
	}

	public void Clear()
	{
		foreach (WorldToUIFollowerAttachment mAttachment in mAttachments)
		{
			mAttachment.UnbindFollower(needReverseUnbind: false);
			mAttachment.FireOnUnbind();
		}
		mAttachments.Clear();
	}

	public void OnGameObjectPoolReset()
	{
		if (mAttachments == null)
		{
			mAttachments = new List<WorldToUIFollowerAttachment>();
		}
		mAttachments.Clear();
	}

	public void OnGameObjectPoolClear()
	{
		Clear();
	}
}
}
