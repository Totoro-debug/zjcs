// Original property tooltip controllers; explicit scene input, resource and window boundaries.
using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomePlayerPanelUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.SkillsUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Object = UnityEngine.Object;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Rank = System.Int32;
namespace Zjcs.Official.PropertyTooltipUI {

public class PopTipNormal : MonoBehaviour
{
    public IPropertyTooltipServices Services { get; set; }
	[SerializeField]
	private RectTransform mTransform;

	[SerializeField]
	private MultiLanguageText mDesc;

	[SerializeField]
	private bool mNeedAdaptPos = true;

	private Canvas mCanvas;

	private CanvasScaler mCanvasScaler;

	private void OnEnable()
	{
		Services.HookGlobalPointerDown(OnGameObjectPointerDown);
	}

	private void OnDisable()
	{
		Services.UnhookGlobalPointerDown(OnGameObjectPointerDown);
	}

	public void Init(string desc, Vector3 mousePosition)
	{
		mDesc.SetKey(desc);
		SetPos(mousePosition);
	}

	public void Init(Vector3 mousePosition)
	{
		SetPos(mousePosition);
	}

	private void SetPos(Vector3 mousePosition)
	{
		if ((Object)(object)mCanvas == (Object)null)
		{
			mCanvas = ((Component)this).GetComponentInParent<Canvas>();
			mCanvasScaler = ((Component)this).GetComponentInParent<CanvasScaler>();
		}
		RectTransform val = (RectTransform)((Component)mTransform).transform;
		Transform transform = ((Component)this).transform;
		Vector2 val2 = default;
		RectTransformUtility.ScreenPointToLocalPointInRectangle((RectTransform)(object)((transform is RectTransform) ? transform : null), (Vector2)mousePosition, mCanvas.worldCamera, out val2);
		Vector2 realCanvasSize = PartnerAdventureUiUtils.GetRealCanvasSize(mCanvas, mCanvasScaler, out var _);
		if (mNeedAdaptPos)
		{
			PartnerAdventureUiUtils.SetRectPopPosInScreen(val, val2, realCanvasSize);
		}
		else
		{
			val.anchoredPosition = val2;
		}
	}

	public void SetPosAtTarget(Vector3 screenPos, Vector2 pivot, Vector2 offset = default(Vector2))
	{
		if ((Object)(object)mCanvas == (Object)null)
		{
			mCanvas = ((Component)this).GetComponentInParent<Canvas>();
			mCanvasScaler = ((Component)this).GetComponentInParent<CanvasScaler>();
		}
		RectTransform val = (RectTransform)((Component)mTransform).transform;
		Transform transform = ((Component)this).transform;
		Vector2 val2 = default;
		RectTransformUtility.ScreenPointToLocalPointInRectangle((RectTransform)(object)((transform is RectTransform) ? transform : null), (Vector2)screenPos, mCanvas.worldCamera, out val2);
		val.pivot = pivot;
		val.anchoredPosition = val2 + offset;
	}

	private void OnGameObjectPointerDown(Vector2 screenPosition)
	{
		if (!PartnerAdventureUiUtils.CheckIfClickInsideUI((RectTransform)((Component)mTransform).transform, screenPosition, mCanvas.worldCamera))
		{
			Services.Close(((Component)this).gameObject);
		}
	}
}

}
