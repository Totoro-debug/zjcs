using System;
using TMPro;
using UnityEngine;
using Zjcs.Official.EquipmentUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryNodes;
using StoryNodeRegister = Zjcs.Official.StoryNodes.StoryNodeRegister;

namespace Zjcs.Offline.EquipmentUI
{
    // One scene-container injection path for the formal list, comparison,
    // detail and their pooled native rows. The owner supplies actual transports.
    public sealed class OfflineEquipmentNativeBindings
    {
        public IProfessionItemIconContext Items;
        public IEquipmentIconServices Icons;
        public IItemIconAttachmentManager Attachments;
        public IEquipmentDetailServices Details;
        public IEquipmentCompareServices Compare;
        public IEquipmentPropertyServices Properties;
        public IEquipmentGemServices Gems;
        public IEquipmentSuitServices Suits;
        public IEquipmentRedDotServices RedDots;
        public IItemDetailBindings ItemDetails;
        public IProfessionPropertyBindings PropertyText;
        public IProfessionUpgradeBindings PlayerUi;
        public IProfessionWindowService Windows;
        public IStoryNodeRegisterMgr StoryNodes;
        public Func<bool> IsHome;
        public Func<string, string> Localize;
        public Func<TMP_FontAsset> Font;
        public IProfessionSoundHost Sound;
        public Action<GameObject> BindCommon;
    }

    public static class OfflineEquipmentNativeBinding
    {
        public static void Bind(GameObject root, OfflineEquipmentNativeBindings services)
        {
            if (!root || services == null) throw new ArgumentNullException();
            if (root.activeInHierarchy)
                throw new InvalidOperationException("Inject the original equipment hierarchy before activation.");
            if (services.BindCommon == null || services.StoryNodes == null || services.Windows == null)
                throw new ArgumentException("The equipment scene container is incomplete.");
            services.BindCommon(root);
            OfflineEquipmentIconBinding.Bind(root, services.Items, services.Icons, services.Attachments,
                services.Localize, services.Font, services.Sound);
            foreach (var node in root.GetComponentsInChildren<StoryNodeRegister>(true))
                node.NodeRegisterManager = services.StoryNodes;
            foreach (var close in root.GetComponentsInChildren<CloseWindowBtn>(true)) close.Init(services.Windows);
            foreach (var player in root.GetComponentsInChildren<ProfessionPlayerUIBase>(true)) player.Configure(services.PlayerUi);
            foreach (var item in root.GetComponentsInChildren<ProfessionPlayerPropItem>(true)) item.Configure(services.PropertyText);
            foreach (var button in root.GetComponentsInChildren<ProfessionBlessPropBtn>(true)) button.Configure(services.PropertyText);
            foreach (var item in root.GetComponentsInChildren<ItemDetailDialog>(true)) item.Bind(services.ItemDetails);
            foreach (var detail in root.GetComponentsInChildren<EquipDetailDialog>(true)) detail.Services = services.Details;
            foreach (var compare in root.GetComponentsInChildren<CharacterPanelEquipComparePanel>(true)) compare.Services = services.Compare;
            foreach (var panel in root.GetComponentsInChildren<EquipPropPanel>(true)) panel.Services = services.Properties;
            foreach (var row in root.GetComponentsInChildren<EquipMutillPropItem>(true)) row.Services = services.Properties;
            foreach (var row in root.GetComponentsInChildren<EquipSpecialPropItem>(true)) row.Services = services.Properties;
            foreach (var group in root.GetComponentsInChildren<EquipSuitPropsGroupUI>(true))
            { group.Services = services.Properties; group.Texts = services.Details; }
            foreach (var tip in root.GetComponentsInChildren<EquipSuitTipUI>(true)) tip.Services = services.Suits;
            foreach (var row in root.GetComponentsInChildren<EquipSuitGridItem>(true)) row.Texts = services.Details;
            foreach (var row in root.GetComponentsInChildren<RankIsMatchDesc>(true)) row.Texts = services.Details;
            foreach (var row in root.GetComponentsInChildren<PlayerGemPropItem>(true)) row.Services = services.Gems;
            foreach (var row in root.GetComponentsInChildren<PlayerGemBlessPropItem>(true)) row.Services = services.Gems;
            foreach (var dot in root.GetComponentsInChildren<EquipPanelHaveBetterRedDotItem>(true)) dot.Services = services.RedDots;
            foreach (var dot in root.GetComponentsInChildren<EquipCompareRedDotItem>(true))
                dot.EquipScore = item => services.Compare.EquipScore((IEquipmentIconItem)item);
            foreach (var dot in root.GetComponentsInChildren<ProfessionRedDotInHomeItem>(true)) dot.IsHome = services.IsHome;
        }
    }
}
