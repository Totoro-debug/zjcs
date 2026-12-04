using UnityEngine;
using Object = UnityEngine.Object;
using UnityEngine.Events;
namespace Zjcs.Official.World.NativeCamera
{
public class AudioListenerFollowZ : MonoBehaviour
{
	public DragControllerBase DragControllerBase;
	public Transform FollowTarget;
	public float OffsetZ;
	public ICameraControlManager CameraControlManager { get; set; }
	private void Awake()
	{
		CameraControlManager.ViewPosUpdated.AddListener(OnPosUpdated);
		((UnityEvent<Vector2>)DragControllerBase.OnPosChanged).AddListener((UnityAction<Vector2>)OnPosChanged);
		UpdateZ();
	}
	private void OnDestroy()
	{
		CameraControlManager.ViewPosUpdated.RemoveListener(OnPosUpdated);
		if ((Object)(object)DragControllerBase != (Object)null)
		{
			((UnityEvent<Vector2>)DragControllerBase.OnPosChanged).RemoveListener((UnityAction<Vector2>)OnPosChanged);
		}
	}
	private void OnPosUpdated(Vector3 _)
	{
		UpdateZ();
	}
	private void OnPosChanged(Vector2 pos)
	{
		UpdateZ();
	}
	private void UpdateZ()
	{
		Vector3 position = FollowTarget.position;
		position.z = ZSetUtils.YToZ(position.y) + OffsetZ;
		((Component)this).transform.position = position;
	}
}
}
