using Cinemachine;
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.World.NativeCamera
{
public class FollowCameraController : MapMeCharacterUIBase
{
	public CinemachineVirtualCamera VirtualCamera;
	[SerializeField]
	private CinemachineBrain mCinemachineBrain;
	[SerializeField]
	private float mZOffset;
	private CinemachineTransposer mCinemachineTransposer;
	private void Awake()
	{
		mCinemachineTransposer = VirtualCamera.GetCinemachineComponent<CinemachineTransposer>();
	}
	protected override void OnEnableAndInited()
	{
		((CinemachineVirtualCameraBase)VirtualCamera).Follow = myMapController.GameObject.transform;
	}
	protected void LateUpdate()
	{
		mCinemachineTransposer.m_FollowOffset.z = mZOffset - ((CinemachineVirtualCameraBase)VirtualCamera).Follow.position.z;
		mCinemachineBrain.ManualUpdate();
	}
}
}
