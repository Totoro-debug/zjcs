// Complete current original class; see current-chat-tips receipt.
namespace Zjcs.Official.ChatTips
{
using Object=UnityEngine.Object;
using IWindowOperator=Zjcs.Official.ProfessionUI.IWindowOperator;
using UITouchPass=Zjcs.Official.PartnersUI.UITouchPass;
using ChatInfo=Zjcs.Official.ChatTips.IChatInfo;
using ChatContentDataDialog=Zjcs.Official.ChatTips.IChatContentDataDialog;
using ChatContentDataEmoji=Zjcs.Official.ChatTips.IChatContentDataEmoji;
using ChatContentDataSystem=Zjcs.Official.ChatTips.IChatContentDataSystem;
using ChatContentDataSendRedPacket=Zjcs.Official.ChatTips.IChatContentDataSendRedPacket;
using ChatHyperLinkData=Zjcs.Official.ChatTips.IChatHyperLinkData;
using SystemMsgDetailDataStrategy=Zjcs.Official.ChatTips.IChatSystemDetailStrategy;
using ChatSystemMsgRuleInfo=Zjcs.Official.ChatTips.IChatSystemRule;
using AutoAlignForSingleMultiLineText=Zjcs.Official.WorldUI.WorldAutoAlignForSingleMultiLineText;
using Zjcs.Official.UiTips;
using Zjcs.Official.ChatEmoji;
using Zjcs.Official.WorldToUI;
using System;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;

public class ChatHyperLinkClickListener : MonoBehaviour, IPointerClickHandler, IEventSystemHandler, IWindowOperator
{
	private TextMeshProUGUI mText;

	private UITouchPass mUiTouchPass;

	private bool mInHyperLink;


	public GameObject Operator => ((Component)this).gameObject;

    private IChatContentServices Services { get; set; }
    public void Configure(IChatContentServices services)
    {
        if(gameObject.activeInHierarchy)throw new InvalidOperationException("Bind original chat link listener before Awake.");
        Services=services??throw new ArgumentNullException(nameof(services));
    }

	private void Awake()
	{
		mText = ((Component)this).GetComponent<TextMeshProUGUI>();
		mUiTouchPass = ((Component)this).GetComponent<UITouchPass>();
		if (mUiTouchPass)
		{
			mUiTouchPass.EventLimit = TouchPassEventLimit;
		}
	}

	public void OnPointerClick(PointerEventData eventData)
	{
		mInHyperLink = false;
		Vector3 val = new Vector3(eventData.position.x, eventData.position.y, 0f);
		int num = TMP_TextUtilities.FindIntersectingLink((TMP_Text)(object)mText, val, eventData.pressEventCamera);
		if (num < 0)
		{
			return;
		}
		TMP_LinkInfo val2 = ((TMP_Text)mText).textInfo.linkInfo[num];
		if (!int.TryParse(val2.GetLinkID(), out var result))
		{
			return;
		}
		mInHyperLink = true;
		ChatInfo chatMsg = ((Component)this).GetComponentInParent<IChatMsgProvider>().GetChatMsg();
		if (chatMsg != null)
		{
			Dictionary<int, ChatHyperLinkData> hyperLinkInfos = chatMsg.HyperLinkInfos;
			if (hyperLinkInfos != null && hyperLinkInfos.TryGetValue(result, out var value))
			{
				ChatHyperLinkClickHandler hyperLinkClickHandler = Services.CreateHyperLinkHandler(value.Type);
				hyperLinkClickHandler.SetData(chatMsg, value, this);
				hyperLinkClickHandler.OnClick();
			}
		}
	}

	private bool TouchPassEventLimit(PointerEventData data, UITouchPass.EventType type)
	{
		if (type == UITouchPass.EventType.PointerClick)
		{
			return mInHyperLink;
		}
		return false;
	}
}
}
