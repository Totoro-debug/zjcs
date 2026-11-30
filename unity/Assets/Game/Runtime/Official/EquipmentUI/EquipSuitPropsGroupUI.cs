using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class EquipSuitPropsGroupUI : MonoBehaviour, IWindowOperator
    {
        [SerializeField] private WorldMultiLanguageText mSuitStatus;
        [SerializeField] private HyperLinkClickListener mHyperLinkClickListener;
        [SerializeField] private EquipSuitTipUI mEquipSuitTipUI;
        [SerializeField] private List<EquipSuitPropItem> mEquipSuitPropItems;
        [SerializeField] private WorldStateSwitcher<bool> mEquipSuitPreviewStateSwitcher;
        [SerializeField] private WorldStateSwitcher<bool> mEquipSuitCanBlessingStateSwitcher;
        [SerializeField] private WorldMultiLanguageText mPreviewText;
        private IProfessionHyperLinkHandler mHyperLinkClickHandler;
        private int mSuitId, mEquipRank;
        private bool mIsRankMatch;
        private IReadOnlyList<int> mSuitEquippedClassIds;
        private PlayerEquipPropContext mContext;
        public IEquipmentPropertyServices Services { get; set; }
        public IEquipmentDetailTextServices Texts { get; set; }
        public GameObject Operator => gameObject;

        private sealed class Link : IProfessionHyperLinkHandler
        {
            private readonly Action callback;
            public Link(Action callback) { this.callback = callback; }
            public void SetParamByStr(string value) { }
            public void OnClick() => callback();
        }
        private void Start()
        {
            mHyperLinkClickHandler = new Link(() => Services.PopupSuit(this, mContext,
                mSuitId, mSuitEquippedClassIds, mIsRankMatch, mEquipRank));
            mHyperLinkClickListener.SetHandler(mHyperLinkClickHandler);
        }
        private void OnDestroy() => mHyperLinkClickHandler = null;
        public void Refresh(PlayerEquipPropContext context)
        {
            mContext = context;
            Refresh(context.EquipParam.EquipSuitId, context.EquipedSuitIds,
                context.EquipInfo.Rank == context.ServerRank, context.EquipInfo.Rank);
        }
        public void Refresh(int suitId, IReadOnlyList<int> equippedIds, bool rankMatch, int rank)
        {
            Reset();
            mEquipSuitPreviewStateSwitcher.SetState(false);
            mSuitId = suitId; mIsRankMatch = rankMatch; mEquipRank = rank;
            mSuitEquippedClassIds = equippedIds;
            int count = mEquipSuitPropItems != null ? (equippedIds?.Count ?? 0) : 0;
            var attributes = Services.SuitAttributes(suitId);
            if (attributes == null)
            {
                Debug.LogError("Can't find equip suit id: " + suitId, this);
                return;
            }
            int maximum = 0, index = 0;
            foreach (var attribute in attributes)
            {
                int threshold = attribute.Key;
                maximum = Mathf.Max(maximum, threshold);
                var item = mEquipSuitPropItems[index++];
                item.gameObject.SetActive(true);
                item.InitItem(count >= threshold, threshold, Services.SuitProperty(suitId, threshold), rankMatch, mContext);
            }
            mEquipSuitCanBlessingStateSwitcher.SetState(rankMatch);
            string counter = Services.Format("ui_space_before_value", $"[{count}/{maximum}]");
            mSuitStatus.SetKey("{0}", "<link=0><u>" + Texts.SuitName(suitId) + counter + "</u></link>");
        }
        public void Preview(EquipmentDetailInfo info)
        {
            Reset();
            mEquipSuitPreviewStateSwitcher.SetState(true);
            mPreviewText.SetKey(info.SuitId.Any(pair => pair.Key == 0)
                ? "ui_EquipDetailDialog_suitPropLock_hasNone" : "ui_EquipDetailDialog_suitPropLock");
        }
        private void Reset()
        {
            mSuitId = 0;
            foreach (var item in mEquipSuitPropItems) item.gameObject.SetActive(false);
        }
    }
}
