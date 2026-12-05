// Migrated selected source; see current-window-queue-source-manifest.json.

namespace Zjcs.Official.WindowOperations
{
using Object = UnityEngine.Object;
using System.Collections.Generic;
using UnityEngine;

public class WindowQueuePrioritySettings : ScriptableObject, ISerializationCallbackReceiver
{
	[Header("优先级按顺序排，排在前面的优先级更高")]
	[SerializeField]
	private List<string> mWindowQueuePrioritySettings;

	private Dictionary<string, WindowPrioritySetting> mWindowName2Priority;

	public bool TryGetWindowPrioritySetting(string windowName, out WindowPrioritySetting prioritySetting)
	{
		return mWindowName2Priority.TryGetValue(windowName, out prioritySetting);
	}

	public void OnBeforeSerialize()
	{
	}

	public void OnAfterDeserialize()
	{
		mWindowName2Priority = new Dictionary<string, WindowPrioritySetting>();
		int count = mWindowQueuePrioritySettings.Count;
		for (int i = 0; i < count; i++)
		{
			string text = mWindowQueuePrioritySettings[i];
			if (text != null)
			{
				mWindowName2Priority[text] = new WindowPrioritySetting
				{
					Priority = i
				};
			}
		}
	}
}

}
