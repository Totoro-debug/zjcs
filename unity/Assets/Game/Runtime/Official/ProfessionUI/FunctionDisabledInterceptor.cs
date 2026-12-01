// Migrated from the fixed official source; dependency services are bound by the window host.
namespace Zjcs.Official.ProfessionUI
{
using Object = UnityEngine.Object;
using NoDrawingRayCast = Zjcs.Official.WorldUI.NoDrawingRayCast;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using CultureNumberArg = Zjcs.Official.World.NativeLabelUI.Framework.CultureNumberArg;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class FunctionDisabledInterceptor : MonoBehaviour
{
	public IProfessionFunctionDisabledServices Services { get; set; }
	[SerializeField]

	private ServerFunctionType mServerFunctionType;

	[SerializeField]
	private string mDisabledTipKey;

	[SerializeField]
	private Button mInterceptButton;

	[SerializeField]
	private NoDrawingRayCast mRayCast;

	public void OnEnable()
	{
		Services.OnFunctionDisabledUpdate += OnFunctionDisableUpdate;
		((UnityEvent)mInterceptButton.onClick).AddListener((UnityAction)OnIntercept);
		CheckIntercept();
	}

	private void OnDisable()
	{
		Services.OnFunctionDisabledUpdate -= OnFunctionDisableUpdate;
		((UnityEvent)mInterceptButton.onClick).RemoveListener((UnityAction)OnIntercept);
	}

	private void CheckIntercept()
	{
		((Graphic)mRayCast).raycastTarget = Services.CheckFunctionDisabled(mServerFunctionType);
	}

	private void OnIntercept()
	{
		Services.SystemMessage(mDisabledTipKey);
	}

	private void OnFunctionDisableUpdate(ServerFunctionType functionType)
	{
		if (functionType == mServerFunctionType)
		{
			CheckIntercept();
		}
	}
}

}
