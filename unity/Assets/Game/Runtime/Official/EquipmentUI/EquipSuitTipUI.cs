using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.WorldUI;
using Profession = Zjcs.Official.ProfessionUI.Profession;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class EquipSuitTipUI : MonoBehaviour
    {
        [SerializeField] private WorldMultiLanguageText mTitleText;
        [SerializeField] private List<EquipSuitGridItem> mEquipSuitGridItems;
        [SerializeField] private Sprite mEquipItemBgSprite, mNoEquipItemBgSprite;
        [SerializeField] private Color mEquipItemFontColor, mNoEquipItemFontColor;
        [SerializeField] private RankIsMatchDesc mRankDesc;
        private readonly Dictionary<int, EquipmentSuitMemberInfo> mEquipPosSuitInfos = new Dictionary<int, EquipmentSuitMemberInfo>();
        private readonly Dictionary<int, EquipmentSuitMemberInfo> mSuitEquippedSlotToEquips = new Dictionary<int, EquipmentSuitMemberInfo>();
        private RectTransform mRect;
        public IEquipmentSuitServices Services { get; set; }

        public void ShowTip(EquipmentSuitMemberInfo triggerEquip, int suitId, IReadOnlyList<int> equippedSuitEquipIds,
            bool isRankMatch, int equipRank, int putOnPlayerProfession)
        {
            foreach (var item in mEquipSuitGridItems) item.gameObject.SetActive(false);
            if (!Services.TryGetSuitEquips(suitId, out var equipClassIds))
            {
                Debug.LogError("[Equip] Can't find suit id: " + suitId, this);
                return;
            }
            mRankDesc.ShowTip(isRankMatch, equipRank, "ui_daily_dungeon_equip_suit_not_bless_red_desc");
            mTitleText.SetKey(Services.SuitNameKey(suitId));
            mSuitEquippedSlotToEquips.Clear();
            if (equippedSuitEquipIds != null)
                foreach (int itemId in equippedSuitEquipIds)
                {
                    var equip = Services.EquipInfo(itemId);
                    mSuitEquippedSlotToEquips.Add(equip.Position, equip);
                }
            mEquipPosSuitInfos.Clear();
            int profession = GetSuitProfession(triggerEquip, putOnPlayerProfession);
            foreach (int itemId in equipClassIds)
            {
                var equip = Services.EquipInfo(itemId);
                int position = equip.Position;
                if (mSuitEquippedSlotToEquips.ContainsKey(position) || !equip.Professions.Contains(profession)) continue;
                if (!mEquipPosSuitInfos.TryGetValue(position, out var existing))
                    mEquipPosSuitInfos.Add(position, equip);
                else if (existing.Level == equip.Level)
                    Debug.LogError("[Equip] EquipSuitTipUI.ShowTip exist multiple same level equip in same pos. suitId:"
                        + suitId + " pos:" + position + " level:" + equip.Level + " equips:" + existing.ClassId + "," + equip.ClassId, this);
                else if (equip.Level == triggerEquip.Level) mEquipPosSuitInfos[position] = equip;
            }
            foreach (var pair in mSuitEquippedSlotToEquips) mEquipPosSuitInfos.Add(pair.Key, pair.Value);
            int index = 0;
            foreach (var pair in mEquipPosSuitInfos)
            {
                var item = mEquipSuitGridItems[index++];
                item.gameObject.SetActive(true);
                bool equipped = mSuitEquippedSlotToEquips.ContainsKey(pair.Key);
                item.Init(suitId, pair.Value.ClassId, equipped ? mEquipItemFontColor : mNoEquipItemFontColor,
                    equipped ? mEquipItemBgSprite : mNoEquipItemBgSprite);
            }
        }

        private void Start()
        {
            mRect = GetComponent<RectTransform>();
            Services.GlobalPointerDown += OnGameObjectPointerDown;
        }
        private void OnDestroy() => Services.GlobalPointerDown -= OnGameObjectPointerDown;
        private void OnGameObjectPointerDown(Vector2 screenPosition)
        {
            if (!Services.ClickInside(mRect, screenPosition) && gameObject.activeSelf) gameObject.SetActive(false);
        }
        private int GetSuitProfession(EquipmentSuitMemberInfo triggerEquip, int putOnPlayerProfession)
        {
            if (putOnPlayerProfession != (int)Profession.None) return putOnPlayerProfession;
            int profession = Services.Profession;
            if (triggerEquip.Professions.Contains(profession)) return profession;
            // Original ItemType values, not category guesses from item IDs.
            switch (triggerEquip.ItemType)
            {
                case 200: return (int)Profession.Doushi; // Sword
                case 201: return (int)Profession.Shushi; // Wand
                case 202: return (int)Profession.Huwei; // Shield
                case 203: return (int)Profession.Doushi; // Glove
                case 204: return (int)Profession.Shushi; // Book
                case 205: return (int)Profession.Xianzhe; // Ball
                case 210: case 211: case 212: return profession; // Helmet/Clothes/Boot
                default:
                    Debug.LogError("[Equip] GetSuitProfession error, not suit deal type: " + triggerEquip.ItemType, this);
                    return (int)Profession.None;
            }
        }
    }
}
