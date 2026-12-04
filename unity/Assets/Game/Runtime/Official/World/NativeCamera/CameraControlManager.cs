using Zjcs.Official.HomeCamera;
using System;
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.World.NativeCamera
{
public class CameraControlManager : ICameraControlManager, IDisposable
{
	private CameraControlBrain mControlBrain;
	public Action<ActiveCameraControlManagerInfo> ActivePublisher { get; set; }
	public Action<InactiveCameraControlManagerInfo> InactivePublisher { get; set; }
	public SafeAction<Vector3> ViewPosUpdated { get; } = new SafeAction<Vector3>();
	public SafeAction<float> ViewSizeUpdated { get; } = new SafeAction<float>();
	public CameraControlBrain ControlBrain => mControlBrain;
	public void Init(CameraControlBrain cameraControlBrain)
	{
		if ((Object)(object)mControlBrain != (Object)null)
		{
			mControlBrain.OnViewPosUpdated -= OnBrainViewPosUpdated;
			mControlBrain.OnViewSizeUpdated -= OnBrainViewSizeUpdated;
		}
		mControlBrain = cameraControlBrain;
		if ((Object)(object)mControlBrain != (Object)null)
		{
			mControlBrain.OnViewPosUpdated += OnBrainViewPosUpdated;
			mControlBrain.OnViewSizeUpdated += OnBrainViewSizeUpdated;
		}
	}
	public void Activate()
	{
		ActivePublisher?.Invoke(new ActiveCameraControlManagerInfo
		{
			CameraControlManager = this
		});
	}
	public void Deactivate()
	{
		InactivePublisher?.Invoke(new InactiveCameraControlManagerInfo
		{
			CameraControlManager = this
		});
	}
	public void Dispose()
	{
		if ((Object)(object)mControlBrain != (Object)null)
		{
			mControlBrain.OnViewPosUpdated -= OnBrainViewPosUpdated;
			mControlBrain.OnViewSizeUpdated -= OnBrainViewSizeUpdated;
		}
		mControlBrain = null;
		ViewPosUpdated.ClearListener();
		ViewSizeUpdated.ClearListener();
	}
	private void OnBrainViewPosUpdated(Vector3 pos)
	{
		ViewPosUpdated.Invoke(pos);
	}
	private void OnBrainViewSizeUpdated(float viewSize)
	{
		ViewSizeUpdated.Invoke(viewSize);
	}
}

public struct ActiveCameraControlManagerInfo
{
	public ICameraControlManager CameraControlManager;
}

public struct InactiveCameraControlManagerInfo
{
	public ICameraControlManager CameraControlManager;
}

}
