using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.World.NativeCamera
{
public class WorldCameraIniter : MapMeCharacterUIBase
{
	[SerializeField]
	private bool mUseCustomInitialCameraController;
	[SerializeField]
	private WorldCameraInitialControllerType mInitialControllerType;
	public IWorldCameraPlayer WorldPlayer { get; set; }
	public CameraControlBrain ControlBrain;
	public new ICameraMapCharacters MapMyCharacterManager { get; set; }
	public IWorldCameraRootManager RootManager { get; set; }
	protected override void Start()
	{
		base.Start();
		RootManager.SetCameraControlBrain(ControlBrain);
	}
	protected override void OnDestroy()
	{
		RootManager.SetCameraControlBrain(null);
		base.OnDestroy();
	}
	protected override void OnEnableAndInited()
	{
		ControlBrain.Init(MapMyCharacterManager.MyMeUiCharacter.GameObject.transform);
		InitCameraMode();
		WorldPlayer.OnWorldCameraModeChange += OnWorldCameraModeChange;
	}
	protected override void OnDisableAndInited()
	{
		base.OnDisableAndInited();
		if (WorldPlayer != null)
		{
			WorldPlayer.OnWorldCameraModeChange -= OnWorldCameraModeChange;
		}
	}
	private void OnWorldCameraModeChange(WorldCameraMode cameraMode)
	{
		if (!IsMember() && !mUseCustomInitialCameraController)
		{
			ChangeCameraMode(cameraMode, immediately: false);
		}
	}
	private void InitCameraMode()
	{
		if (IsMember())
		{
			ChangeCameraMode(WorldCameraMode.Follow, immediately: true);
		}
		else if (mUseCustomInitialCameraController)
		{
			ApplyCustomInitialCameraController();
		}
		else
		{
			ChangeCameraMode(WorldPlayer.WorldCameraMode, immediately: true);
		}
	}
	private void ApplyCustomInitialCameraController()
	{
		switch (mInitialControllerType)
		{
		case WorldCameraInitialControllerType.Fixed:
			ApplyInitialController<WorldCameraFixedController>(WorldCameraInitialControllerType.Fixed);
			return;
		case WorldCameraInitialControllerType.None:
			UnityEngine.Debug.LogError("Official playable diagnostic");
			return;
		}
		UnityEngine.Debug.LogError("Official playable diagnostic");
	}
	private void ApplyInitialController<T>(WorldCameraInitialControllerType controllerType) where T : ICameraController, new()
	{
		if (TryGetInitialControllerBridge(controllerType, out var bridge) && bridge.TryPrepareInitialController(ControlBrain))
		{
			ControlBrain.SetController<T>(immediately: true);
		}
	}
	private bool TryGetInitialControllerBridge(WorldCameraInitialControllerType controllerType, out IWorldCameraInitialControllerBridge bridge)
	{
		MonoBehaviour[] components = ((Component)this).GetComponents<MonoBehaviour>();
		for (int i = 0; i < components.Length; i++)
		{
			if (components[i] is IWorldCameraInitialControllerBridge worldCameraInitialControllerBridge && worldCameraInitialControllerBridge.InitialControllerType == controllerType)
			{
				bridge = worldCameraInitialControllerBridge;
				return true;
			}
		}
		bridge = null;
		UnityEngine.Debug.LogError("Official playable diagnostic");
		return false;
	}
	private bool IsMember()
	{
		return myMapController.IsTeamMember;
	}
	private void ChangeCameraMode(WorldCameraMode cameraMode, bool immediately)
	{
		switch (cameraMode)
		{
		case WorldCameraMode.Free:
			ControlBrain.SetController<WorldCameraDragController>(immediately);
			break;
		case WorldCameraMode.Complex:
			ControlBrain.SetController<WorldCameraComplexController>(immediately);
			break;
		case WorldCameraMode.Follow:
			ControlBrain.SetController<WorldCameraFollowController>(immediately);
			break;
		case WorldCameraMode.Ahead:
			ControlBrain.SetController<WorldCameraLookAheadController>(immediately);
			break;
		default:
			ControlBrain.SetController<WorldCameraDragController>(immediately);
			break;
		}
	}
}
}
