using System.Collections.Generic;
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.World.NativeCamera
{
public class MapCameraManager : MonoBehaviour
{
	public enum CameraType
	{
		Follow,
		Free,
		Explore,
		Fix
	}
	public static MapCameraManager Instance;
	public List<CameraType> myCameraTypes;
	public List<GameObject> myCameraControllers;
	public Camera MapCamera;
	public Camera MapUICamera { get; private set; }
	private void Awake()
	{
		Instance = this;
	}
	private void OnDestroy()
	{
		Instance = null;
		if ((Object)(object)MapUICamera != (Object)null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
			MapUICamera = null;
		}
	}
	public void SetCameraType(CameraType cType)
	{
		int num = myCameraTypes.IndexOf(cType);
		if (num < 0)
		{
			return;
		}
		for (int i = 0; i < myCameraControllers.Count; i++)
		{
			if (i == num)
			{
				myCameraControllers[i].SetActive(true);
			}
			else
			{
				myCameraControllers[i].SetActive(false);
			}
		}
	}
	public GameObject GetCurCameraController()
	{
		foreach (GameObject myCameraController in myCameraControllers)
		{
			if (myCameraController.activeSelf)
			{
				return myCameraController;
			}
		}
		return null;
	}
	public GameObject GetCameraController(CameraType cType)
	{
		int num = myCameraTypes.IndexOf(cType);
		if (num < 0 || num >= myCameraControllers.Count)
		{
			return null;
		}
		return myCameraControllers[num];
	}
	public void BindUICamera(MapUICameraBinder mapUICamera)
	{
		if ((Object)(object)MapUICamera == (Object)null)
		{
			MapUICamera = ((Component)mapUICamera).GetComponent<Camera>();
		}
	}
	public void UnbindUICamera(MapUICameraBinder mapUICamera)
	{
		Camera component = ((Component)mapUICamera).GetComponent<Camera>();
		if ((Object)(object)MapUICamera == (Object)(object)component)
		{
			MapUICamera = null;
		}
	}
}
}
