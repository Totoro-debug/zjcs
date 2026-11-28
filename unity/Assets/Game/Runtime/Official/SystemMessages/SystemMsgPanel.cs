namespace Zjcs.Official.SystemMessages
{
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using IStateConfig=Zjcs.Official.World.NativeLabelUI.IStateConfig;
using StateConfigValue=Zjcs.Official.World.NativeLabelUI.StateConfigValue;
using System.Collections;
using UnityEngine;

public class SystemMsgPanel : MonoBehaviour
{
	public ISystemMessageSource Messages { private get; set; }
	public enum Status
	{
		Show,
		Hide
	}

	public float ShowStayTime;

	public MultiLanguageText MsgText;

	public Zjcs.Official.World.NativeLabelUI.StateSwitcher<Status> Switcher;

	private void OnEnable()
	{
		if (Messages != null)
		{
			Messages.OnSystemMsg += HandleOnSystemMsg;
		}
	}

	private void OnDisable()
	{
		if (Messages != null)
		{
			Messages.OnSystemMsg -= HandleOnSystemMsg;
		}
	}

	private void HandleOnSystemMsg(string msg)
	{
		Show(msg);
	}

	private void Show(string msg)
	{
		((MonoBehaviour)this).StopAllCoroutines();
		((MonoBehaviour)this).StartCoroutine(DoShow(msg));
	}

	private IEnumerator DoShow(string msg)
	{
		MsgText.SetKey("{0}", msg);
		Switcher.SetState(Status.Show);
		yield return (object)new WaitForSeconds(ShowStayTime);
		Switcher.SetState(Status.Hide);
	}
}

}
