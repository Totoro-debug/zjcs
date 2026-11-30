using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class EquipPropPanel : MonoBehaviour
    {
        public PropUpgradeEffectAgent EffectAgent;
        public ProfessionPlayerPropItem MainPropItem, SecPropItem;
        public GameObject SecPropLockObj;
        [SerializeField] private EquipSuitPropsGroupUI mEquipSuitPropsGroupUI;
        [SerializeField] private EquipMutillPropItem mOtherPropPrefab;
        public GameObject OtherPropGo, OtherPropGroup, OtherPropLockObj;
        public WorldMultiLanguageText OtherPropLockText;
        public GameObject GemPropObj;
        public Transform GemPropItemSlot;
        public PlayerGemPropItem GemPropItemPrefab;
        private readonly List<EquipMutillPropItem> mSpecialPropItems = new List<EquipMutillPropItem>();
        private readonly List<PlayerGemPropItem> mGemPropItems = new List<PlayerGemPropItem>();
        private PlayerEquipPropContext mEquipPropContext;
        private bool mIsCompare;
        public IEquipmentPropertyServices Services { get; set; }

        private void Awake() { EffectAgent.AddPropItem(MainPropItem); EffectAgent.AddPropItem(SecPropItem); }
        public void Init(PlayerEquipPropContext context, int nextUpgradeLevel = -1,
            bool instant = true, bool isCompare = false, IReadOnlyList<int> inlaidGems = null)
        {
            mEquipPropContext = context;
            mIsCompare = isCompare;
            if (context.EffectSpecialPropIdList == null) context.EffectSpecialPropIdList = new List<int>();
            if (context.EquipParam.InlayGems == null) context.EquipParam.InlayGems = new Dictionary<int, int>();
            if (context.EquipItemData == null) context.EquipItemData = Services.CreateContextItem(context);
            Refresh(context, nextUpgradeLevel == -1 ? context.UpgradeLevel : nextUpgradeLevel, instant);
            SetInlaidGem(inlaidGems);
        }
        private void Refresh(PlayerEquipPropContext context, int nextUpgradeLevel, bool instant)
        {
            bool maximum = context.UpgradeLevel >= Services.MaxUpgradeLevel;
            if (MainPropItem)
            {
                MainPropItem.gameObject.SetActive(true);
                var current = Services.MainProperty(context, context.UpgradeLevel);
                var next = Services.MainProperty(context, nextUpgradeLevel);
                MainPropItem.Init(current.Type, current.Value, maximum ? -1 : next.Value, instant, null, context.IsRankMatch);
                MainPropItem.InitBlessPropBtn(context.EquipInfo.Rank, context.ServerRank, current.Type,
                    current.Value - current.BlessValue, current.RawBlessValue, context.EquipParam.BlessLevel > 0);
            }
            if (SecPropItem)
            {
                SecPropItem.gameObject.SetActive(true);
                var current = Services.SecondaryProperty(context, context.UpgradeLevel);
                var next = Services.SecondaryProperty(context, nextUpgradeLevel);
                SecPropItem.Init(context.EquipParam.SecPropType, current.Value, maximum ? -1 : next.Value, instant, null, context.IsRankMatch);
                SecPropItem.InitBlessPropBtn(context.EquipInfo.Rank, context.ServerRank, current.Type,
                    current.Value - current.BlessValue, current.RawBlessValue, context.EquipParam.BlessLevel > 0);
            }
            if (SecPropLockObj) SecPropLockObj.SetActive(false);
            if (OtherPropLockObj) OtherPropLockObj.SetActive(false);
            if (mEquipSuitPropsGroupUI)
            {
                bool hasSuit = context.EquipParam.EquipSuitId != 0;
                mEquipSuitPropsGroupUI.gameObject.SetActive(hasSuit);
                if (hasSuit) mEquipSuitPropsGroupUI.Refresh(context);
            }
            var props = context.EquipParam.OtherProps.Values.ToList();
            if (!context.EquipParam.HasSorted)
                props.Sort((left, right) => left.AttributeType.CompareTo(right.AttributeType));
            if (!OtherPropGo || !OtherPropGroup) return;
            OtherPropGo.SetActive(props.Count > 0);
            if (props.Count == 0) return;
            OtherPropGroup.SetActive(true);
            foreach (var item in mSpecialPropItems) item.gameObject.SetActive(false);
            for (int index = 0; index < props.Count; index++)
            {
                if (index >= mSpecialPropItems.Count)
                    mSpecialPropItems.Add(Services.InstantiateUi(mOtherPropPrefab.gameObject, OtherPropGroup.transform).GetComponent<EquipMutillPropItem>());
                var item = mSpecialPropItems[index];
                item.gameObject.SetActive(true);
                item.Init(new PlayerEquipValueContext(props[index], context, true), index, instant, maximum);
            }
        }
        private void SetInlaidGem(IReadOnlyList<int> gems)
        {
            if (!GemPropObj) return;
            bool active = false;
            foreach (var item in mGemPropItems) item.gameObject.SetActive(false);
            int index = 0;
            foreach (int gem in gems ?? System.Array.Empty<int>())
            {
                if (!Services.ItemExists(gem)) continue;
                if (index >= mGemPropItems.Count)
                {
                    var instance = Services.InstantiateUi(GemPropItemPrefab.gameObject, GemPropItemSlot);
                    mGemPropItems.Add(instance.GetComponent<PlayerGemPropItem>());
                }
                var item = mGemPropItems[index];
                item.gameObject.SetActive(true);
                item.Init(gem, mEquipPropContext.ServerRank, mIsCompare);
                item.SetBgVisible(index % 2 == 0);
                active = true; index++;
            }
            GemPropObj.SetActive(active);
        }
        public void InitPreview(EquipmentDetailInfo info, int level, int upgradeLevel, int blessLevel, int serverRank)
        {
            if (MainPropItem) MainPropItem.gameObject.SetActive(false);
            if (SecPropItem) SecPropItem.gameObject.SetActive(false);
            if (SecPropLockObj) SecPropLockObj.SetActive(true);
            if (GemPropObj) GemPropObj.SetActive(false);
            if (OtherPropGroup) OtherPropGroup.SetActive(false);
            if (OtherPropLockObj)
            {
                var range = Services.OtherPropertyCountRange(info);
                if (range.minimum == range.maximumExclusive - 1 && range.minimum == 0)
                { OtherPropGo.SetActive(false); return; }
                OtherPropLockObj.SetActive(true);
                if (range.minimum == range.maximumExclusive - 1)
                    OtherPropLockText.SetKey("ui_EquipDetailDialog_otherPropLock", range.minimum);
                else OtherPropLockText.SetKey("ui_EquipDetailDialog_otherPropLockMulti", range.minimum, range.maximumExclusive - 1);
            }
            if (!mEquipSuitPropsGroupUI) return;
            if (info.SuitId == null || info.SuitId.Count == 0 || !info.SuitId.Any(pair => pair.Key != 0))
                mEquipSuitPropsGroupUI.gameObject.SetActive(false);
            else mEquipSuitPropsGroupUI.Preview(info);
        }
        public void PlayEffect() => EffectAgent.StartPlayEffect();
    }
}
