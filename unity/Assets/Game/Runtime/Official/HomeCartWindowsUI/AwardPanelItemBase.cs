// Fixed official source current source; shared original award presentation.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using ItemAwardIcon=Zjcs.Official.HomeAwardUI.HomeAwardIcon;
using ItemInfo=Zjcs.Official.HomeAwardUI.ItemInfo;
using ItemType=Zjcs.Official.HomeAwardUI.ItemType;
namespace Zjcs.Official.HomeCartWindowsUI
{
public abstract class AwardPanelItemBase : MonoBehaviour
{
    public IHomeAwardPanelServices AwardServices { protected get; set; }
    // Existing cart hosts retain their original binding API.
    public IHomeCartWindowServices Services {
        set => AwardServices=value==null?null:new HomeCartAwardPanelServices(value);
    }
	public abstract void Init(AwardData awardData, Action<ItemAwardIcon, AwardData> initItemIcon, bool isSelf = true);

	public abstract void Show();

	public abstract void Hide();
}
}
