using System;
using Object = UnityEngine.Object;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using AutoAlignForSingleMultiLineText = Zjcs.Official.WorldUI.WorldAutoAlignForSingleMultiLineText;
using PopupWindow = Zjcs.Official.WorldUI.WorldPopupWindow;
using LockMaskWithTime = Zjcs.Official.WorldUI.WorldLockMaskWithTime;
using TMPro;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace Zjcs.Official.WorldUI
{
public class WorldConfirmDialog : MonoBehaviour
{
	public MultiLanguageText TitleText;

	public AutoAlignForSingleMultiLineText ContentText;

	public MultiLanguageText HintText;

	public GameObject HintGo;

	public Button ConfirmBtn;

	public Button CancelBtn;

	public MultiLanguageText ConfirmText;

	public MultiLanguageText CancelText;

	public PopupWindow PopupWindow;

	public LockMaskWithTime LockMaskWithTime;

	public float LockTime;

	[Header("超链接")]
	public MonoBehaviour HyperLinkClickListener;

	public float CancelBtnCustomWidth;

	public LayoutElement CancelBtnLayoutElement;

	private Action mCallback;

	private Action mCancelCallback;

	private bool mCallbackExecuted;

	private bool mCallbackAutoExecute = true;

	private bool mCloseOnConfirm = true;

	private void Awake()
	{
		//IL_0013: Unknown result type (might be due to invalid IL or missing references)
		//IL_001d: Expected Obj, but got Unknown
		//IL_0030: Unknown result type (might be due to invalid IL or missing references)
		//IL_003a: Expected Obj, but got Unknown
		((UnityEvent)ConfirmBtn.onClick).AddListener((UnityAction)ConfirmBtnClickHandler);
		((UnityEvent)CancelBtn.onClick).AddListener((UnityAction)CancelBtnClickHandler);
		ContentText.OnTextRefresh += OnContentTextRefresh;
	}

	private void OnDisable()
	{
		if (NeedAutoExcuteCancelCallback())
		{
			mCallbackExecuted = true;
			mCancelCallback?.Invoke();
		}
		ResetDialog();
	}

	public void Init(string contentTextKey, Action callback, Action cancelCallback = null)
	{
		ContentText.SetKey(contentTextKey);
		Init(callback, cancelCallback);
	}

	public void Init(WorldConfirmTextArgs textArgs, Action callback, Action cancelCallback = null)
	{
		ContentText.SetKey(textArgs.Key, textArgs.Args);
		Init(callback, cancelCallback);
	}

	private void Init(Action callback, Action cancelCallback)
	{
		mCallback = callback;
		mCancelCallback = cancelCallback;
		mCallbackExecuted = false;
		mCloseOnConfirm = true;
		if ((Object)(object)HintGo != (Object)null)
		{
			HintGo.SetActive(false);
		}
		InitTextKey();
	}

	private void InitTextKey()
	{
		TitleText.SetKey("confirmation");
		ConfirmText.SetKey("confirm");
		CancelText.SetKey("cancel");
	}

	public void SetCustomWidthBtn()
	{
		CancelBtnLayoutElement.preferredWidth = CancelBtnCustomWidth;
	}

	private void ResetDialog()
	{
		SetCancelBtnShow(show: true);
		SetCloseByClickMask(closeByClickMask: true);
		mCloseOnConfirm = true;
	}

	public void SetTitleTextKey(string textKey)
	{
		TitleText.SetKey(textKey);
	}

	public void SetTitleText(WorldConfirmTextArgs textArgs)
	{
		TitleText.SetKey(textArgs.Key, textArgs.Args);
	}

	public void SetConfirmTextKey(string textKey)
	{
		ConfirmText.SetKey(textKey);
	}

	public void SetCancelTextKey(string textKey)
	{
		CancelText.SetKey(textKey);
	}

	public void SetCancelBtnShow(bool show)
	{
		((Component)CancelBtn).gameObject.SetActive(show);
	}

	public void SetCloseByClickMask(bool closeByClickMask)
	{
		PopupWindow.CloseByClickMask = closeByClickMask;
	}

	public void SetCloseOnConfirm(bool closeOnConfirm)
	{
		mCloseOnConfirm = closeOnConfirm;
	}

	public void SetHintTextKey(WorldConfirmTextArgs textKeyArgWrap)
	{
		if ((Object)(object)HintGo != (Object)null)
		{
			HintText.SetKey(textKeyArgWrap.Key, textKeyArgWrap.Args);
			HintGo.SetActive(true);
		}
	}

	public void SetCancelCallbackAutoExecute(bool auto)
	{
		mCallbackAutoExecute = auto;
	}

	protected virtual void CancelBtnClickHandler()
	{
		mCallbackExecuted = true;
		mCancelCallback?.Invoke();
		CloseThis();
	}

	protected virtual void ConfirmBtnClickHandler()
	{
		mCallback?.Invoke();
		if (mCloseOnConfirm)
		{
			mCallbackExecuted = true;
			CloseThis();
		}
	}

	private void CloseThis()
	{
		if (CloseWindow != null) CloseWindow();
		else PopupWindow.Hide(null);
	}

	private bool NeedAutoExcuteCancelCallback()
	{
		if (mCallbackExecuted)
		{
			return false;
		}
		if (!mCallbackAutoExecute)
		{
			return false;
		}
		return true;
	}

	private void OnContentTextRefresh()
	{
		//IL_0039: Unknown result type (might be due to invalid IL or missing references)
		if (!((Object)(object)HintText == (Object)null) && ((Component)HintText).gameObject.activeSelf)
		{
			TextMeshProUGUI component = ((Component)HintText).GetComponent<TextMeshProUGUI>();
			((TMP_Text)component).alignment = ((TMP_Text)((Component)ContentText).GetComponent<TextMeshProUGUI>()).alignment;
			((TMP_Text)component).ForceMeshUpdate(false, false);
		}
	}

	public void SetConfirmBtnLock(float lockTime = -1f)
	{
		if ((Object)(object)LockMaskWithTime != (Object)null)
		{
			LockMaskWithTime.Init(lockTime);
		}
	}

	[NonSerialized] public Action CloseWindow;
	private void OnDestroy() => ContentText.OnTextRefresh -= OnContentTextRefresh;
	public void Init(string key, object[] args, Action confirm, Action cancel = null)
		=> Init(new WorldConfirmTextArgs(key,args),confirm,cancel);
	public void SetTitleText(string key, params object[] args)
		=> SetTitleText(new WorldConfirmTextArgs(key,args));
	public void SetHintTextKey(string key, params object[] args)
		=> SetHintTextKey(new WorldConfirmTextArgs(key,args));
}
}
