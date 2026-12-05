using System;
using System.Linq;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Offline.AppearancePreviewUI;
using Zjcs.Offline.HomeAppearanceItems;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.PayRebatePageUI;
using Zjcs.Official.PayRebateUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Presentation.Commerce;

namespace Zjcs.Presentation.Home
{
    // A single native take page owns its confirmation, committed award and item
    // navigation. Scene character/animation services outlive Released.
    public sealed class OfflineHomePayRebateTake : IDisposable
    {
        readonly CommerceFeatureRuntime runtime;
        readonly OfflineMainlineProgressSession profile;
        readonly OfflinePartnerActorUiRuntime actors;
        readonly OfflineNativePlayerSequenceBindings sequences;
        readonly OfflineHomeCurrencyWindows windows;
        readonly Action<string> message;
        readonly OfflineHomeBedAwards items;
        readonly OfflineHomePayRebateWindows content;
        readonly OfflineAppearanceItemWindows appearances;
        readonly OfflineHomeAwardPanel awards;
        CommercePayRebateTakeServices services;
        GameObject main;
        bool shown, disposed, subscribed, releasing, released;
        public GameObject Main => main;
        public bool Released { get { ReleaseResources(); return released; } }

        public OfflineHomePayRebateTake(CommerceFeatureRuntime runtime, OfflineMainlineProgressSession profile,
            HomeFeatureRuntime home, OfflinePartnerActorUiRuntime actors, OfflineNativePlayerSequenceBindings sequences,
            OfflineHomeCurrencyWindows windows, Canvas canvas, ProfessionAppearanceTables tables,
            Action<AudioClip,GameObject> postSound, Func<string,string> fallback, Action<string> message)
        {
            this.runtime = runtime && runtime.OwnsProfile(profile) ? runtime
                : throw new ArgumentException("Bind the actual open commerce/profile pair.", nameof(runtime));
            this.profile = profile;
            if (!home || !ReferenceEquals(home.Profile, profile)) throw new ArgumentException("Bind the same real home profile.", nameof(home));
            this.actors = actors ?? throw new ArgumentNullException(nameof(actors));
            if (!actors.OwnsProfile(profile)) throw new ArgumentException("Bind the same actual appearance profile.", nameof(actors));
            this.sequences = sequences ?? throw new ArgumentNullException(nameof(sequences));
            this.windows = windows ?? throw new ArgumentNullException(nameof(windows));
            this.message = message ?? throw new ArgumentNullException(nameof(message));
            if (fallback == null) throw new ArgumentNullException(nameof(fallback));
            try {
                var images = Resources.Load<OfflineProfessionImageCatalog>("HomeAirship/Rebate/RebateItemImages");
                if (!images) throw new InvalidOperationException("Original rebate item images are unavailable.");
                items = new OfflineHomeBedAwards(home, canvas, postSound, new[] { 16, 36000, 36100 }, images);
                var factory = new OfflineHomeAppearanceItemIcons(() => actors.PlayerAppearance.MainPlayer.Sex, () => DateTime.UtcNow);
                items.ExtraItemInfo = factory.TryGetInfo;
                items.ExtraItemIconPrefab = factory.TryGetPrefab;
                items.BindExtraItemIcon = icon => {
                    factory.BindIcon(icon);
                    if (icon.ClickSound && icon.ClickSound.AkEvent != null) icon.ClickSound.AkEvent.InstanceHost = items;
                };
                items.TryExtraText = factory.TryText;
                items.ExtraAudioClip = factory.TrySound;
                content = new OfflineHomePayRebateWindows(windows, items, fallback);
                var preview = new OfflineAppearancePreviewServices(actors.PlayerAppearance, tables, factory.TryGetInfo,
                    id => factory.TryGetInfo(id)?.PartInfo as AppendAppearanceInfo,
                    (graphic,name,loop) => graphic.GetComponent<Zjcs.Official.CombatAppearance.AppearanceUI>().PlayAnimation(name,loop));
                var previewIcons = new OfflineAppearancePreviewIcons((id,parent) => items.GetIcon(factory.TryGetInfo(id),parent), items.RecycleIcon);
                appearances = new OfflineAppearanceItemWindows(windows, factory, preview, previewIcons,
                    root => { actors.BindTree(root); sequences.BindTree(root); },
                    instantiate => new OfflineNativeItemDetails("HomeAirship/Rebate/rebate-item-details", items,
                        new OfflineProfessionImageResourceLoader(images), instantiate, windows.Close, fallback), items.Text, message);
                items.OpenItemDetail = (info,owner,required,initialized) => {
                    if (!appearances.TryOpen(info,owner,required,initialized)
                        && !content.TryOpenItem(info.ClassId,owner,required,initialized))
                        throw new InvalidOperationException("Bind the actual rebate award detail: " + info.ClassId);
                };
                var awardServices = new OfflineHomeAwardPanelServices(
                    () => !disposed && runtime.OwnsProfile(profile) && actors.OwnsProfile(profile), items,
                    items.IsIgnoreShowAward, _ => false, _ => { }, windows.Close);
                awards = new OfflineHomeAwardPanel(windows, awardServices, items.Text);
                windows.WindowClosed += Closed; subscribed = true;
            }
            catch { Dispose(); throw; }
        }

        public GameObject Show()
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineHomePayRebateTake));
            if (shown) return main;
            shown = true;
            services = new CommercePayRebateTakeServices(runtime, actors, content.AppearanceIcon,
                content.ShowRules, content.ShowFormula, content.ShowAppearance, ShowConfirmation, ShowAward, windows.Close, profile);
            main = content.Open("PayRebateTakePanel", "pay-rebate-take-texts", root => {
                actors.BindTree(root); sequences.BindTree(root); root.GetComponent<PayRebateTakePanel>().Bind(services);
            }, root => root.GetComponent<PayRebateTakePanel>().Init());
            return main;
        }

        public void Tick()
        {
            if (!disposed && main) { bool current = services.IsAvailable; }
            ReleaseResources();
        }

        void ShowConfirmation(IWindowOperator owner)
        {
            var original = content.Texts("pay-rebate-confirmation-texts");
            content.Open("PayRebateConfirmTakeDialog", "pay-rebate-confirmation-texts",
                root => root.GetComponent<PayRebateConfirmTakeDialog>().Bind(new CommercePayRebateConfirmationServices(runtime,
                    () => !disposed && main && services.IsAvailable, windows.Close, message, services.NotifyAward)),
                _ => { }, owner, localize: key => CommercePayRebateConfirmationServices.Localize(key,original));
        }

        GameObject ShowAward(IWindowOperator owner, PayRebateAward award)
            => awards.Show(award.Rewards.Select(row => new AwardData { Catalog = items, AwardId = row.Key, Amount = row.Value }).ToList(),owner);

        void Closed(GameObject root)
        {
            services?.NotifyWindowClosed(root);
            if (ReferenceEquals(main,root)) { main = null; Dispose(); }
            ReleaseResources();
        }

        void ReleaseResources()
        {
            if (released || releasing || !disposed || !(content?.Released ?? true) || !(awards?.Released ?? true)
                || !(appearances?.Released ?? true)) return;
            releasing = true;
            ReleaseAfterDestroy().Forget();
        }

        async UniTaskVoid ReleaseAfterDestroy()
        {
            // WindowClosed follows Object.Destroy's request. Native graphics and
            // model parts finish OnDestroy at the end of that frame; retain the
            // icon owner and external character lifetime until they have done so.
            await UniTask.NextFrame();
            if (subscribed) { subscribed = false; windows.WindowClosed -= Closed; }
            items?.Dispose();
            released = true;
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true; services?.NotifyUnavailable();
            content?.Dispose(); awards?.Dispose(); appearances?.Dispose(); ReleaseResources();
        }
    }
}
