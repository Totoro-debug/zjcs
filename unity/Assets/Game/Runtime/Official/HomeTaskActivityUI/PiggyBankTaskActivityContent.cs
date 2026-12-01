namespace Zjcs.Official.HomeTaskActivityUI
{
using Object = UnityEngine.Object;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.ProfessionUI;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class PiggyBankTaskActivityContent : MonoBehaviour
{
	public IHomeTaskActivityServices Services { get; set; }

	[SerializeField]
	private Button mNavBtn;

	[SerializeField]
	private string mNavKey;

	private void Awake()
	{
		((UnityEvent)mNavBtn.onClick).AddListener((UnityAction)OnClickNav);
	}

	private void OnDestroy()
	{
		((UnityEvent)mNavBtn.onClick).RemoveListener((UnityAction)OnClickNav);
	}

	private void OnClickNav()
	{
		Services.Navigate(mNavKey);
	}
}

}
