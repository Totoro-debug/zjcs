using System.Collections.Generic;
using System.Runtime.CompilerServices;
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.World.NativeCamera
{
public class StoryPlayEnvStoryCamera : StoryPlayEnvBase<StoryPlayEnvStoryCameraParam>
{
	private Dictionary<int, bool> mCameraOpenStatus = new Dictionary<int, bool>();
	public IStoryCameraHandle StoryHandleProxy { get; set; }
	public float EnterStoryCameraViewSize { get; private set; }
	public Vector3 EnterStoryCameraViewPos { get; private set; }
	public override void Apply(StoryPlayEnvStoryCameraParam param)
	{
		if (param.IsForce)
		{
			if (!param.IsEnter)
			{
				mCameraOpenStatus.Clear();
			}
			RefreshStoryMode(param.IsEnter);
		}
		else
		{
			SetStoryCamera(param.IsEnter, param.NodeId);
		}
	}
	public override void Reset()
	{
		base.Reset();
		mCameraOpenStatus.Clear();
		ExitStoryMode();
	}
	public void SetStoryCamera(bool isOpen, int nodeId)
	{
		if (isOpen)
		{
			mCameraOpenStatus[nodeId] = isOpen;
		}
		else
		{
			mCameraOpenStatus.Remove(nodeId);
		}
		RefreshCameraDragStatus();
	}
	private void RefreshCameraDragStatus()
	{
		foreach (KeyValuePair<int, bool> item in mCameraOpenStatus)
		{
			if (item.Key != -1)
			{
				RefreshStoryMode(item.Value);
				return;
			}
		}
		bool isOpen = true;
		if (mCameraOpenStatus.TryGetValue(-1, out var value))
		{
			isOpen = value;
		}
		RefreshStoryMode(isOpen);
	}
	private void RefreshStoryMode(bool isOpen)
	{
		if (isOpen)
		{
			EnterStoryMode();
		}
		else
		{
			ExitStoryMode();
		}
	}
	public void EnterStoryMode()
	{
		CameraControlBrain cameraControlBrain = StoryHandleProxy.CameraControlBrain;
		if ((Object)(object)cameraControlBrain == (Object)null)
		{
		}
		else
		{
			EnterStoryCameraViewPos = cameraControlBrain.GetViewPos();
			EnterStoryCameraViewSize = cameraControlBrain.GetViewSize();
			cameraControlBrain.EnterStoryController();
		}
	}
	public void ExitStoryMode()
	{
		if ((Object)(object)StoryHandleProxy.CameraControlBrain != (Object)null)
		{
			StoryHandleProxy.CameraControlBrain.ExitStoryController();
		}
	}
	public override bool IsOverwrite(StoryPlayEnvStoryCameraParam oldParam, StoryPlayEnvStoryCameraParam newParam)
	{
		return false;
	}
}
}
