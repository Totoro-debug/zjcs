// Current original QuickBuyItemOptions with the existing local icon/player boundary.
using System;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;

namespace Zjcs.Official.HomeCurrencyWindowsUI
{
    public sealed class QuickBuyItemOptions:MonoBehaviour
    {
        [SerializeField] GameObject mEnhancedItemGo;
        [SerializeField] RectTransform mNormalIconSlot;
        [SerializeField] RectTransform mEnhancedIconSlot;
        [SerializeField] MultiLanguageText mNormalCountTxt;
        [SerializeField] MultiLanguageText mEnhancedCountTxt;
        [SerializeField] GameObject mNormalSelectedGo;
        [SerializeField] GameObject mEnhancedSelectedGo;
        IHomeCurrencyWindowServices mServices;
        ItemIcon mNormalIcon,mEnhancedIcon;
        Action<ItemIcon> mOnItemSelected;
        bool IsShowingEnhanced=>mEnhancedItemGo.activeSelf;
        public void Initialize(IHomeCurrencyWindowServices services,int normalItemId,int enhancedItemId,bool showEnhanced,Action<ItemIcon> onItemSelected)
        {
            mServices=services;mOnItemSelected=onItemSelected;mEnhancedItemGo.SetActive(showEnhanced);
            RecycleIcons();mNormalIcon=CreateItemIcon(normalItemId,mNormalIconSlot);
            if(showEnhanced) { mEnhancedIcon=CreateItemIcon(enhancedItemId,mEnhancedIconSlot);ConfigureSelectableIcon(mNormalIcon);ConfigureSelectableIcon(mEnhancedIcon); }
            else mNormalIcon?.SetClickPopupInfoDialog();
        }
        public bool ContainsItem(int itemId)
        {
            if(!mNormalIcon||mNormalIcon.myInfo.ClassId!=itemId)return mEnhancedIcon&&mEnhancedIcon.myInfo.ClassId==itemId;
            return true;
        }
        public void RefreshCurrentCount(IHomeCurrencyWindowPlayer player)
        {
            if(mNormalIcon)mNormalCountTxt.Format(CultureNumberArg.Compact(player.GetItemAmount(mNormalIcon.myInfo.ClassId)));
            if(mEnhancedIcon)mEnhancedCountTxt.Format(CultureNumberArg.Compact(player.GetItemAmount(mEnhancedIcon.myInfo.ClassId)));
        }
        public void RefreshSelection(int selectedItemId)
        {
            mNormalSelectedGo.SetActive(IsShowingEnhanced&&mNormalIcon&&mNormalIcon.myInfo.ClassId==selectedItemId);
            mEnhancedSelectedGo.SetActive(IsShowingEnhanced&&mEnhancedIcon&&mEnhancedIcon.myInfo.ClassId==selectedItemId);
        }
        public void RecycleIcons()
        {
            if(mNormalIcon)mServices.RecycleIcon(mNormalIcon);mNormalIcon=null;
            if(mEnhancedIcon)mServices.RecycleIcon(mEnhancedIcon);mEnhancedIcon=null;
        }
        ItemIcon CreateItemIcon(int itemId,RectTransform slot)
        {
            var itemInfo=mServices.GetItemInfo(itemId);var quickBuyInfo=mServices.GetQuickBuyInfo(itemId);
            if(itemInfo==null||quickBuyInfo==null) { Debug.LogError("QuickBuyItemOptions.CreateItemIcon 道具或快捷购买配置缺失 "+itemId);return null; }
            var player=mServices.Player;var icon=mServices.GetIcon(itemInfo,slot);
            icon.HideAllAttachment();icon.HideBottomText();icon.SetCount(quickBuyInfo.GetAwardItemCount(player.Level,player.SubRank));return icon;
        }
        void ConfigureSelectableIcon(ItemIcon icon) { if(!icon)return;icon.HideText();icon.SetClickListener(mOnItemSelected); }
    }
}
