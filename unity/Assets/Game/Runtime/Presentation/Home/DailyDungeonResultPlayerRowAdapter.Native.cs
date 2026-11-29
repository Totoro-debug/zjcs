using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.BattleResultUI;
using Zjcs.Official.TeamUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class DailyDungeonResultPlayerRowAdapter : MonoBehaviour
    {
        public const string ResourcePath = "Dungeons/UI/DailyDungeonEndPanelItem";
        public OfficialDungeonResultChestView ChestUI;
        public TeamPlayerIcon PlayerIcon;
        public GameObject ShowContentObj;
        public WorldMultiLanguageText NameText;
        public WorldStateSwitcher<bool> PlayerNameStateSwitcher;
        public Material DyeMaterial;
        [SerializeField] private HorizontalOrVerticalLayoutGroup mLayoutGroup;
        [SerializeField] private DailyDungeonResultAwardSlotAdapter mAwardSlotPrefab;
        [SerializeField] private RectTransform mAwardSlotRoot;
        [SerializeField] private DailyDungeonAwardAutoScroll mAwardAutoScroll;
        [SerializeField] private float mAwardShowInterval;
        [SerializeField] private int mAwardScrollMinCount;
        [SerializeField] private float mDefaultAwardSlotScale;
        [SerializeField] private WorldStateSwitcher<bool> mOutputAdditionStateSwitcher;
        [SerializeField] private WorldStateSwitcher<bool> mExtraAwardStateSwitcher;
        [SerializeField] private FightThumbsUpUI mFightThumbsUpUI;
        private IDisposable nativeAppearanceScope;

        internal void SetNativePlayerName(string name)
        {
            NameText.SetKey("{0}",name);
            PlayerNameStateSwitcher.SetState(true);
        }

        internal void ConfigureNativeChest(DailyDungeonChestCatalog catalog, int chestId,
            Action<GameObject> playOpen, Action<GameObject> playGrade, Action opened)
        {
            if (!ChestUI || !mAwardSlotPrefab || !mAwardSlotRoot || !mAwardAutoScroll)
                throw new InvalidOperationException("Current native result player fields are unbound.");
            nativeAppearanceScope ??= OfflineUiBindingModule.Register(transform,new OfflineUiBindings {
                SkinClip=new OfflineProfessionNativeSkinClipBindings(
                    Zjcs.Official.ProfessionUI.ProfessionAppearanceSkinClipBindings.Current)
            });
            ChestUI.Configure(Resources.Load<PartnerNativeUiSkeletonAsset>(
                catalog.chests.Single(value => value.chestId == chestId).resource),playOpen,playGrade,opened);
        }

        internal DailyDungeonResultAwardSlotAdapter CreateNativeAwardSlot()
        {
            var slot=Instantiate(mAwardSlotPrefab,mAwardSlotRoot,false);
            slot.transform.localScale=Vector3.one*mDefaultAwardSlotScale;
            slot.AwardGo.SetActive(false);
            return slot;
        }

        internal IEnumerator ShowNativeAwardSlots(IReadOnlyList<DailyDungeonResultAwardSlotAdapter> awards)
        {
            if (awards.Count<=mAwardScrollMinCount)mAwardAutoScroll.LockDrag();
            bool scrollStarted=false;
            for (int i=0;i<awards.Count;i++)
            {
                awards[i].ShowAward();
                if (!scrollStarted&&i+1>mAwardScrollMinCount)
                {
                    scrollStarted=true;
                    float spacing=mLayoutGroup?mLayoutGroup.spacing:0;
                    mAwardAutoScroll.Play(mAwardAutoScroll.CalcDurationByStep(
                        ((RectTransform)awards[i].transform).rect.height+spacing,mAwardShowInterval));
                }
                if (mAwardShowInterval>0&&i+1<awards.Count)yield return new WaitForSeconds(mAwardShowInterval);
            }
        }
    }
}
