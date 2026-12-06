using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Zjcs.Official.World.NativeTerrain.Common;
using EcEntityIdentifier = Zjcs.Official.StoryPlayables.EcEntityIdentifier;
namespace Zjcs.Official.MapTracking
{
using Object = UnityEngine.Object;
using System;
using System.Collections.Generic;
using UnityEngine;

public class ShowMapRequire : MonoBehaviour
{
	public ITrackingPanelServices Services { get; set; }
	public static ShowMapRequire Instance;

	public GameObject TrackGo;

	[SerializeField]
	private MonoDictionary<MapEntityGuiderType, GameObject> mDict;

	public void BindPanels(GameObject track, GameObject item, GameObject task)
    {
        TrackGo = track;
        mDict = new MonoDictionary<MapEntityGuiderType, GameObject>();
        mDict.Add(MapEntityGuiderType.Item, item);
        mDict.Add(MapEntityGuiderType.TaskMonster, task);
        mDict.Add(MapEntityGuiderType.PosList, task);
    }
    private HashSet<MapEntityGuiderType> mShowTypes = new HashSet<MapEntityGuiderType>();

	public bool IsShow => mShowTypes.Count != 0;

	private void Awake()
	{
		Instance = this;
	}

	protected void OnDestroy()
	{
		Instance = null;
	}

	public bool Show(MapEntityGuiderData data, Action<bool> OnRequireCompleted, Action OnSwitchNextArea)
	{
		HideAll();
		TrackGo.SetActive(true);
		if (mDict.TryGetValue(data.GuiderType, out var value))
		{
			value.GetComponent<IShowMapRequire>().Show(data, OnRequireCompleted, OnSwitchNextArea);
			mShowTypes.Add(data.GuiderType);
			return true;
		}
		OnRequireCompleted?.Invoke(obj: false);
		UnityEngine.Debug.LogError("Official playable diagnostic");
		return false;
	}

	public void Hide(MapEntityGuiderType guiderType)
	{
		if (mDict.TryGetValue(guiderType, out var value))
		{
			value.GetComponent<IShowMapRequire>().Hide();
			mShowTypes.Remove(guiderType);
		}
	}

	public void HideAll()
	{
		TrackGo.SetActive(false);
		foreach (KeyValuePair<MapEntityGuiderType, GameObject> item in mDict)
		{
			if (item.Value.gameObject.activeSelf)
			{
				item.Value.GetComponent<IShowMapRequire>().Hide();
			}
		}
	}
}

}
