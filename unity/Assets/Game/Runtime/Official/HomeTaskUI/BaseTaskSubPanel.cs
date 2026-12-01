// Fixed official task panel; state and window operations remain explicit host services.
using System;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using TabGroup = Zjcs.Official.WorldUI.WorldTabGroup;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
namespace Zjcs.Official.HomeTaskUI
{
using UnityEngine;

public class BaseTaskSubPanel : MonoBehaviour
{
	public IHomeTaskPanelServices Services { get; set; }
	public GameObject TaskPartialListGo;

	private ITaskPartialList mTaskPartialList;

	protected TaskType[] mSelectedTypes;

	public void Init()
	{
		mTaskPartialList = TaskPartialListGo.GetComponent<ITaskPartialList>();
		mTaskPartialList.Init();
	}

	public virtual void Setup(TaskType[] taskTypes)
	{
		mSelectedTypes = taskTypes;
	}

	public virtual void Show()
	{
		if (!((Component)this).gameObject.activeSelf)
		{
			((Component)this).gameObject.SetActive(true);
		}
		mTaskPartialList.Show(mSelectedTypes);
	}

	public virtual void Close()
	{
		mTaskPartialList.Clear();
		if (((Component)this).gameObject.activeSelf)
		{
			((Component)this).gameObject.SetActive(false);
		}
	}
}
}
