using System.Runtime.CompilerServices;
using Cinemachine;
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.World.NativeCamera
{
public class WorldCameraFixedController : WorldCameraBaseController
{
	private float mFixedViewSize;
	private bool mHasFixedViewSize;
	public Vector3 FixedWorldPos { get; set; }
	protected override bool EnableZoomInput => !mHasFixedViewSize;
	protected override bool EnableViewSizeLimit => !mHasFixedViewSize;
	public void SetFixedViewSize(float viewSize)
	{
		mFixedViewSize = viewSize;
		mHasFixedViewSize = true;
		if (mEnable)
		{
			ApplyFixedViewSize(mFixedViewSize, notify: true);
		}
	}
	public void ClearFixedViewSize()
	{
		mFixedViewSize = 0f;
		mHasFixedViewSize = false;
	}
	public override void SetViewPos(Vector3 pos, bool immediately)
	{
		ApplyFixedPos(pos, immediately, notify: true);
	}
	public override void SetViewSize(float viewSize, bool zoom)
	{
		if (!mHasFixedViewSize)
		{
			base.SetViewSize(viewSize, zoom);
		}
		else
		{
			ApplyFixedViewSize(mFixedViewSize, notify: true);
		}
	}
	protected override void OnEnter()
	{
		base.OnEnter();
		((Behaviour)mMonoProxy.DragController).enabled = false;
		SetViewPos(FixedWorldPos, immediately: true);
	}
	protected override void OnExit()
	{
		base.OnExit();
		((Behaviour)mMonoProxy.DragController).enabled = true;
		ClearFixedViewSize();
	}
	protected override Vector3 ClampPos(Vector3 pos)
	{
		return pos;
	}
	private void ApplyFixedPos(Vector3 pos, bool immediately, bool notify)
	{
		((Component)mMonoProxy.CameraFollow).transform.position = pos;
		if (immediately)
		{
			((CinemachineVirtualCameraBase)mMonoProxy.VirCamera).ForceCameraPosition(pos, Quaternion.identity);
		}
		if (notify)
		{
			OnPosUpdated?.Invoke(pos);
		}
	}
	private void ApplyFixedViewSize(float viewSize, bool notify)
	{
		mMonoProxy.VirCamera.m_Lens.OrthographicSize = viewSize;
		ApplyLiveVirtualCameraViewSize(viewSize);
		OnViewSizeChanged();
		UpdateCameraFrame();
		if (notify)
		{
			OnViewSizeUpdated?.Invoke(viewSize);
		}
	}
	private void ApplyLiveVirtualCameraViewSize(float viewSize)
	{
		CinemachineBrain cinemachineBrain = mMonoProxy.CinemachineBrain;
		if (!((Object)(object)cinemachineBrain == (Object)null))
		{
			ICinemachineCamera activeVirtualCamera = cinemachineBrain.ActiveVirtualCamera;
			CinemachineVirtualCamera val = (CinemachineVirtualCamera)(object)((activeVirtualCamera is CinemachineVirtualCamera) ? activeVirtualCamera : null);
			if (val != null && !((Object)(object)val == (Object)(object)mMonoProxy.VirCamera))
			{
				val.m_Lens.OrthographicSize = viewSize;
			}
		}
	}
}
}
