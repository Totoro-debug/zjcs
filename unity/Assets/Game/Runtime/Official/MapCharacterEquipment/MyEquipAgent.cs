using Object = UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryAttachment;

namespace Zjcs.Official.MapCharacterEquipment
{
using Object = UnityEngine.Object;
using System;
using System.Collections.Generic;
using UnityEngine;

public class MyEquipAgent : MyComponent<MapEquipAgentData>
{
	public class EquipViewInfo
	{
		public MapEquipItem myItem;

		public MapEquipInfo myInfo;

		public EquipPos myPos;

		public List<EquipPart> myEquipParts;
	}

	public AttachAgent myAttachAgent;

	public SkinnedMeshRenderer myRenderer;

	public SpriteRenderer[] Weapons;

	public SpriteRenderer[] SecondWeapons;

	private Dictionary<PlayerViewPart, EquipViewInfo> myInfoDict = new Dictionary<PlayerViewPart, EquipViewInfo>();

	private ProfessionResourceOperationBag mDisposableBag;

	public IMapEquipResources ResourceLoader { get; set; }
	public IMapEquipParsers ParsersContext { get; set; }

	protected override void Awake()
	{
		base.Awake();
		mDisposableBag = new ProfessionResourceOperationBag();
	}

	protected override void OnDestroy()
	{
		mDisposableBag.Dispose();
		base.OnDestroy();
	}

	public EquipViewInfo GetViewInfo(PlayerViewPart viewPart)
	{
		myInfoDict.TryGetValue(viewPart, out var value);
		return value;
	}

	public override void OnStart(bool newEntity)
	{
		base.OnStart(newEntity);
		int profession = ParsersContext.GetProfession(myEntity.Entity);
		if (Weapons != null && Component.Equips != null)
		{
			UpdateEquip(EquipPos.Weapon, profession, Weapons);
		}
		if (SecondWeapons != null && Component.Equips != null)
		{
			UpdateEquip(EquipPos.SecondWeapon, profession, SecondWeapons);
		}
	}

	private void UpdateEquip(EquipPos equipPos, int profession, SpriteRenderer[] equips)
	{
		IMapEquipParsers equipTypeInfoParser = ParsersContext;
		MapEquipItem equipItem = Component.GetEquipItem(equipPos);
		bool flag = equipItem != null && equipTypeInfoParser.CanEquip(profession, equipItem.Info.ItemType, equipPos) == 0;
		Sprite sprite = null;
		if (flag)
		{
			sprite = mDisposableBag.Add(ResourceLoader.LoadSprite(equipItem.Info.Icon)).Result;
		}
		foreach (SpriteRenderer val in equips)
		{
			((Component)val).gameObject.SetActive(flag);
			if (flag)
			{
				val.sprite = sprite;
			}
		}
	}

	public void UpdateViewParts()
	{
		HashSet<PlayerViewPart> hashSet = new HashSet<PlayerViewPart>();
		Dictionary<PlayerViewPart, EquipViewInfo> dictionary = new Dictionary<PlayerViewPart, EquipViewInfo>();
		HashSet<PlayerViewPart> hashSet2 = new HashSet<PlayerViewPart>();
		foreach (EquipPos value2 in Enum.GetValues(typeof(EquipPos)))
		{
			MapEquipItem equipItem = Component.GetEquipItem(value2);
			if (equipItem == null)
			{
				continue;
			}
			MapEquipInfo equipInfo = ParsersContext.GetEquipInfo(equipItem.Id);
			if (equipInfo.ViewParts.Count == 0)
			{
				continue;
			}
			foreach (PlayerViewPart viewPart in equipInfo.ViewParts)
			{
				if (!hashSet.Contains(viewPart))
				{
					hashSet.Add(viewPart);
					EquipViewInfo viewInfo = GetViewInfo(viewPart);
					if (viewInfo != null && viewInfo.myItem.ItemIndex == equipItem.ItemIndex)
					{
						hashSet2.Add(viewPart);
						continue;
					}
					EquipViewInfo equipViewInfo = new EquipViewInfo();
					equipViewInfo.myItem = equipItem;
					equipViewInfo.myInfo = equipInfo;
					equipViewInfo.myPos = value2;
					dictionary.Add(viewPart, equipViewInfo);
				}
			}
		}
		foreach (PlayerViewPart item in new List<PlayerViewPart>(myInfoDict.Keys))
		{
			if (hashSet2.Contains(item))
			{
				continue;
			}
			foreach (EquipPart myEquipPart in myInfoDict[item].myEquipParts)
			{
				myEquipPart.Takeoff();
			}
			myInfoDict.Remove(item);
		}
		Dictionary<ulong, Equip> dictionary2 = new Dictionary<ulong, Equip>();
		foreach (KeyValuePair<PlayerViewPart, EquipViewInfo> item2 in dictionary)
		{
			ulong itemIndex = item2.Value.myItem.ItemIndex;
			if (!dictionary2.TryGetValue(itemIndex, out var value))
			{
				GameObject result = mDisposableBag.Add(ResourceLoader.LoadPrefab($"Equip/{item2.Value.myInfo.ClassId}.prefab")).Result;
				if ((Object)(object)result == (Object)null)
				{
					Debug.LogError("equip prefab not equip:" + item2.Value.myInfo.ClassId);
					continue;
				}
				value = Object.Instantiate<GameObject>(result).GetComponent<Equip>();
				dictionary2.Add(itemIndex, value);
			}
			item2.Value.myEquipParts = value.Attach(this, item2.Key);
			myInfoDict.Add(item2.Key, item2.Value);
		}
		foreach (KeyValuePair<ulong, Equip> item3 in dictionary2)
		{
			Object.Destroy((Object)(object)((Component)item3.Value).gameObject);
		}
		Combine();
	}

	private void Combine()
	{
		List<CombineInstance> list = new List<CombineInstance>();
		List<Material> list2 = new List<Material>();
		new List<Transform>();
		foreach (KeyValuePair<PlayerViewPart, EquipViewInfo> item2 in myInfoDict)
		{
			foreach (EquipPart myEquipPart in item2.Value.myEquipParts)
			{
				EquipPartCombine equipPartCombine = myEquipPart as EquipPartCombine;
				if (!((Object)(object)equipPartCombine == (Object)null))
				{
					list2.AddRange(((Renderer)equipPartCombine.myRenderer).sharedMaterials);
					for (int i = 0; i < equipPartCombine.myRenderer.sharedMesh.subMeshCount; i++)
					{
						CombineInstance item = default;
						item.mesh = equipPartCombine.myRenderer.sharedMesh;
						item.subMeshIndex = i;
						list.Add(item);
					}
				}
			}
		}
		if (list.Count > 0)
		{
			myRenderer.sharedMesh = new Mesh();
			myRenderer.sharedMesh.CombineMeshes(list.ToArray(), false, false);
			((Renderer)myRenderer).materials = list2.ToArray();
		}
	}
}
}
