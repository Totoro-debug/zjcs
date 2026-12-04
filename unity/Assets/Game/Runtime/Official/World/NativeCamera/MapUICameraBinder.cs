using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.World.NativeCamera
{
public class MapUICameraBinder : MonoBehaviour
{
	private void Start()
	{
		MapCameraManager.Instance.BindUICamera(this);
	}
	private void OnDestroy()
	{
		if ((Object)(object)MapCameraManager.Instance != (Object)null)
		{
			MapCameraManager.Instance.UnbindUICamera(this);
		}
	}
}
}
