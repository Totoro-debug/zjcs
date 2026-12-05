// Fixed-source original table controller; presentation/resource boundaries are explicit.
using System;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;
namespace Zjcs.Official.PayInfoTableUI
{
using System.Collections.Generic;
using UnityEngine;

public class PayInfoTableDialog : MonoBehaviour
{
    private IProfessionRuleTipData rules;
    private Func<GameObject,Transform,GameObject> instantiate;
    public void Bind(IProfessionRuleTipData rules, Func<GameObject,Transform,GameObject> instantiate)
    {
        if(gameObject.activeInHierarchy)throw new InvalidOperationException("Bind the inactive original payment table before activation.");
        this.rules=rules??throw new ArgumentNullException(nameof(rules));
        this.instantiate=instantiate??throw new ArgumentNullException(nameof(instantiate));
    }
    private GameObject InstantiateOriginal(GameObject prefab,Transform parent)
    {
        var root=instantiate(prefab,parent);
        root.transform.localPosition=Vector3.zero;
        root.transform.localRotation=Quaternion.identity;
        root.transform.localScale=Vector3.one;
        root.SetActive(true);
        return root;
    }

	[SerializeField]
	private WorldMultiLanguageText mTitleText;

	[SerializeField]
	private RectTransform mDescSlot;

	[SerializeField]
	private WorldMultiLanguageText[] mColumnNameTexts;

	[SerializeField]
	private RectTransform mRowItemSlot;

	[SerializeField]
	private GameObject mDescPrefab;

	[SerializeField]
	private GameObject mRowItemPrefab;

	[SerializeField]
	private Color OddRowColor;

	[SerializeField]
	private Color EvenRowColor;

	private List<TipInfo> mDescItems = new List<TipInfo>();

	private List<PayInfoTableRowItem> mRowItems = new List<PayInfoTableRowItem>();

	private void OnDisable()
	{
		foreach (TipInfo mDescItem in mDescItems)
		{
			((Component)mDescItem).gameObject.SetActive(false);
		}
		foreach (PayInfoTableRowItem mRowItem in mRowItems)
		{
			((Component)mRowItem).gameObject.SetActive(false);
		}
	}

	private void OnDestroy()
	{
		foreach (TipInfo mDescItem in mDescItems)
		{
			Object.Destroy((Object)(object)((Component)mDescItem).gameObject);
		}
		mDescItems.Clear();
		foreach (PayInfoTableRowItem mRowItem in mRowItems)
		{
			Object.Destroy((Object)(object)((Component)mRowItem).gameObject);
		}
		mRowItems.Clear();
	}

	public void Init(string ruleKey, List<string> columnNames, IEnumerable<IEnumerable<ProfessionRuleTextKeyArg>> rows)
	{
		GetRuleInfo(ruleKey, out var titleKey, out var tipKeys);
		mTitleText.SetKey(titleKey);
		InitDesc(tipKeys);
		InitColumnName(columnNames);
		InitRows(rows);
	}

	private void InitDesc(IReadOnlyList<string> tipKeys)
	{
		int count = tipKeys.Count;
		EnsureDescItems(count);
		for (int i = 0; i < count; i++)
		{
			TipInfo tipInfo = mDescItems[i];
			((Component)tipInfo).gameObject.SetActive(true);
			tipInfo.SetKey(tipKeys[i]);
		}
	}

	private void InitColumnName(List<string> columnNames)
	{
		for (int i = 0; i < columnNames.Count; i++)
		{
			mColumnNameTexts[i].SetKey(columnNames[i]);
		}
	}

	private void InitRows(IEnumerable<IEnumerable<ProfessionRuleTextKeyArg>> rows)
	{


		int count = mRowItems.Count;
		int num = 0;
		foreach (IEnumerable<ProfessionRuleTextKeyArg> row in rows)
		{
			PayInfoTableRowItem payInfoTableRowItem;
			if (num >= count)
			{
				payInfoTableRowItem = InstantiateOriginal(mRowItemPrefab, (Transform)(object)mRowItemSlot).GetComponent<PayInfoTableRowItem>();
				mRowItems.Add(payInfoTableRowItem);
			}
			else
			{
				payInfoTableRowItem = mRowItems[num];
				((Component)payInfoTableRowItem).gameObject.SetActive(true);
			}
			if ((num & 1) == 1)
			{
				payInfoTableRowItem.Init(row, OddRowColor);
			}
			else
			{
				payInfoTableRowItem.Init(row, EvenRowColor);
			}
			num++;
		}
	}

	private void GetRuleInfo(string ruleKey, out string titleKey, out IReadOnlyList<string> tipKeys)
	{
		IProfessionRuleTipData ruleTipInfoParser = rules ?? throw new InvalidOperationException("Original payment rule data is unbound.");
		titleKey = ruleTipInfoParser.GetTitleKey(ruleKey);
		tipKeys = ruleTipInfoParser.GetTipsKey(ruleKey);
	}

	private void EnsureDescItems(int count)
	{
		if (mDescItems.Count < count)
		{
			int num = count - mDescItems.Count;
			for (int i = 0; i < num; i++)
			{
				GameObject val = InstantiateOriginal(mDescPrefab, (Transform)(object)mDescSlot);
				mDescItems.Add(val.GetComponent<TipInfo>());
			}
		}
	}
}

}
