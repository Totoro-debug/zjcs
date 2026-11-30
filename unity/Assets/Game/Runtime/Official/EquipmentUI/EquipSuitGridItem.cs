using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class EquipSuitGridItem : MonoBehaviour
    {
        [SerializeField] private Image mBg;
        [SerializeField] private WorldMultiLanguageText mText;
        public IEquipmentDetailTextServices Texts { get; set; }

        public void Init(int suitId, int equipClassId, Color fontColor, Sprite bgImage)
        {
            string suitName = Texts.SuitName(suitId);
            string itemName = Texts.ItemName(equipClassId);
            string description = Texts.Format("ui_equip_attribuate_suit", itemName, suitName);
            mText.SetKey("{0}", description);
            mText.Color = fontColor;
            mBg.sprite = bgImage;
        }
    }
}
