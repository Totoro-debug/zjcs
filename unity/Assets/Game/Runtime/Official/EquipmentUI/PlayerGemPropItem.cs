using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class PlayerGemPropItem : MonoBehaviour
    {
        public GameObject myEmptyGo, myPropGo;
        public WorldStateSwitcher<bool> IsSpecialPropStateSwitcher;
        public Image myGemIconImage;
        public WorldMultiLanguageText myGemNameText, myGemPropNameText, myGemPropValueText, mSpecialPropText;
        public bool IsCompare;
        [SerializeField] private Image mBgImage;
        private int mItemRank, mServerRank;
        private bool mIsSpecial;
        private readonly ProfessionResourceOperationBag mDisposable = new ProfessionResourceOperationBag();
        public IEquipmentGemServices Services { get; set; }

        private sealed class TextDecorator
        {
            private readonly object text;
            private readonly IWorldTextProcessor processor;
            public TextDecorator(object text, IWorldTextProcessor processor) { this.text = text; this.processor = processor; }
            public override string ToString() => processor == null ? text.ToString() : processor.Process(text.ToString());
        }
        private sealed class ItemName
        {
            private readonly IEquipmentGemServices services;
            private readonly int itemId;
            public ItemName(IEquipmentGemServices services, int itemId) { this.services = services; this.itemId = itemId; }
            public override string ToString() => services.Text(services.ItemNameKey(itemId));
        }
        private void OnDisable() => mDisposable.Clear();
        private void OnDestroy() => mDisposable.Dispose();
        public void Init(int classId, int rank, bool isCompare = false)
        {
            var info = Services.Gem(classId);
            IsCompare = isCompare;
            bool empty = info == null;
            if (myEmptyGo) myEmptyGo.SetActive(empty);
            if (myPropGo) myPropGo.SetActive(!empty);
            if (!empty) { mServerRank = rank; Init(info, null); }
        }
        public void Init(EquipmentGemDefinition info, IWorldTextProcessor textProcessor)
        {
            mIsSpecial = info.IsSpecialProp;
            IsSpecialPropStateSwitcher.SetState(mIsSpecial);
            mItemRank = info.Rank;
            if (myGemNameText)
            {
                if (IsCompare) myGemNameText.Format(Services.Text("GemItem.Rank", info.ItemRank));
                else myGemNameText.Format(new TextDecorator(new ItemName(Services, info.ClassId), textProcessor));
            }
            if (myGemIconImage) myGemIconImage.sprite = mDisposable.Add(Services.Resources.LoadAsset<Sprite>(info.Icon)).Result;
            if (mIsSpecial)
            {
                if (mSpecialPropText) mSpecialPropText.Format(Services.SpecialPropertyDescription(info.ClassId));
                return;
            }
            if (myGemPropNameText) myGemPropNameText.Format(new TextDecorator(Services.PropertyName(info.PropType), textProcessor));
            long property = Services.PropertyValue(info.PropId, info.ItemRank, info.PropType);
            if (myGemPropValueText)
                myGemPropValueText.Format(new TextDecorator(Services.DisplayPropertyValue(info.PropType, property), textProcessor));
        }
        public void SetBgVisible(bool visible) { if (mBgImage) mBgImage.enabled = visible; }
    }
}
