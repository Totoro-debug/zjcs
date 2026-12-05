using System;
using System.Collections.Generic;
using System.IO;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using UnityEngine;

namespace Zjcs.Presentation.Commerce
{
    [DisallowMultipleComponent]
    public sealed class CommerceFeatureRuntime : MonoBehaviour
    {
        private ProfileSlotCatalog slots;
        private OfficialCommerceAssetCatalog assetCatalog;
        private OfflineMainlineProgressSession profile;
        private OfflineCommerceSession session;
        private OfflineCommerceOffers offers;

        public string ActiveProfileSlotId { get; private set; }
        public string CurrentCharacterName => profile == null ? string.Empty : profile.Save.Player.CharacterName;
        public string PersistentRoot { get; set; }
        public int ProfessionId => profile == null ? 0 : profile.Save.Player.Wardrobe.Profession;
        public OfflineCommerceSession Session => session;
        public OfflineCommerceOffers Offers => offers;
        public OfficialCommerceCatalogView Catalog { get; private set; }
        public TMPro.TMP_FontAsset ChineseTmpFont
        {
            get { EnsureCatalog(); return assetCatalog.ChineseTmpFont; }
        }
        public bool IsOpen => session != null && offers != null;
        public bool OwnsProfile(OfflineMainlineProgressSession value) => value != null && ReferenceEquals(profile, value);
        public long CurrentCashRechargeValue => session == null ? 0 : session.State.CashRechargeValue;
        public long ClaimedRebateVoucherValue => session == null ? 0 : session.State.RebateClaimedVoucherValue;
        public int CurrentRebateVoucher => RebateRules.CurrentVoucher(CurrentCashRechargeValue);
        OfflineCashRebateRules rebateRules;
        OfflineCashRebateRules RebateRules => rebateRules ?? (rebateRules = OfflineCashRebateRules.LoadDefault());

        public IReadOnlyList<string> ExistingCharacterSlots()
        {
            if (slots == null) slots = new ProfileSlotCatalog(string.IsNullOrEmpty(PersistentRoot) ? Zjcs.Offline.State.UserDataStorage.Root : PersistentRoot);
            var result = new List<string>();
            foreach (string slotId in slots.GetSlotIds())
            {
                try
                {
                    OfflineMainlineProgressSession.OpenForCommerce(slots, slotId);
                    result.Add(slotId);
                }
                catch (FileNotFoundException) { }
                catch (InvalidDataException) { }
            }
            return result;
        }

        public void OpenProfile(string slotId)
        {
            if (!ProfileSlotCatalog.TryParseSlotId(slotId))
                throw new ArgumentException("A selected existing profile slot is required.", nameof(slotId));

            EnsureCatalog();
            BindProfile(slotId, OfflineMainlineProgressSession.OpenForCommerce(slots, slotId));
        }

        public void OpenProfile(string slotId, OfflineMainlineProgressSession selectedProfile)
        {
            EnsureCatalog();
            if (selectedProfile == null || !selectedProfile.OwnsProfile(slots, slotId))
                throw new ArgumentException("Bind the actual selected profile from this save root and slot.", nameof(selectedProfile));
            BindProfile(slotId, selectedProfile);
        }

        void BindProfile(string slotId, OfflineMainlineProgressSession selectedProfile)
        {
            var nextSession = OfflineCommerceSession.Open(slots, slotId, DateTime.Now, selectedProfile);
            var nextOffers = new OfflineCommerceOffers(Catalog, Catalog.Data.settings.voucherItemId, nextSession);
            // A failed read/validation cannot leave the previous open session
            // attached to a different character or partially replaced owner.
            profile = selectedProfile;
            session = nextSession;
            offers = nextOffers;
            ActiveProfileSlotId = slotId;
        }

        /// <summary>
        /// Advances the local day/week checkpoint while the window stays open. Returns true when
        /// the session state (and therefore the visible lists) changed.
        /// </summary>
        public bool Tick()
        {
            if (session == null) return false;
            string before = JsonUtility.ToJson(session.State);
            if (!session.Advance(DateTime.Now)) return false;
            return JsonUtility.ToJson(session.State) != before;
        }

        public OfficialCommercePrefabRenderer CreatePrefabRenderer()
        {
            EnsureCatalog();
            return new OfficialCommercePrefabRenderer(assetCatalog);
        }

        public Sprite FindSprite(string sourcePath)
        {
            EnsureCatalog();
            return assetCatalog.FindSprite(sourcePath);
        }

        public AnimationClip AccumulatedPayPanelShow
        {
            get
            {
                EnsureCatalog();
                return assetCatalog.AccumulatedPayPanelShow;
            }
        }

        public Sprite FindItemSprite(int itemId)
        {
            EnsureCatalog();
            return assetCatalog.FindItemSprite(itemId);
        }

        public AudioClip FindAudio(string eventName)
        {
            EnsureCatalog();
            return assetCatalog.FindAudio(eventName);
        }

        public GameObject InstantiateOfficialPrefab(string prefabKey, Transform parent,
            Action<string, GameObject> bindButton = null)
        {
            RequireOpenProfile();
            return CreatePrefabRenderer().Create(prefabKey, parent, bindButton);
        }

        public CommerceOffer Quote(string kind, int id, int groupId)
        {
            RequireOpenProfile();
            return offers.Quote(kind, id, groupId);
        }

        public CommercePaymentMethod PaymentMethod(CommerceOffer offer)
        {
            RequireOpenProfile();
            return offers.PaymentMethod(offer);
        }

        public CommerceTransactionResult Purchase(CommerceOffer offer)
        {
            RequireOpenProfile();
            if (offer == null) return new CommerceTransactionResult(CommerceTransactionCode.SoldOut, "商品不存在或已售罄。");
            return offers.Purchase(offer, offers.PaymentMethod(offer));
        }

        public CommerceTransactionResult Purchase(CommerceOffer offer, CommercePaymentMethod method)
        {
            RequireOpenProfile();
            if (offer == null) return new CommerceTransactionResult(CommerceTransactionCode.SoldOut, "商品不存在或已售罄。");
            return offers.Purchase(offer, method);
        }

        public CommerceTransactionResult ConfirmPurchase(string kind, int id, int groupId)
        {
            RequireOpenProfile();
            CommerceOffer current = Quote(kind, id, groupId);
            return current == null
                ? new CommerceTransactionResult(CommerceTransactionCode.SoldOut, "商品不存在或已售罄。")
                : offers.Purchase(current, offers.PaymentMethod(current));
        }

        public CommerceTransactionResult ClaimDailyFree()
        {
            RequireOpenProfile();
            return offers.ClaimDailyFree();
        }

        public CommerceTransactionResult ClaimWeeklyFree(int id, int groupId)
        {
            RequireOpenProfile();
            return offers.ClaimWeeklyFree(id, groupId);
        }

        public CommerceTransactionResult ClaimFirstAward(int day)
        {
            RequireOpenProfile();
            return offers.ClaimFirstAward(day, profile.Save.Player.Wardrobe.Profession);
        }

        public CommerceTransactionResult ActivateFirstPurchase()
        {
            RequireOpenProfile();
            return offers.ActivateFirstPurchase();
        }

        public CommerceTransactionResult ClaimCashRebate()
        {
            RequireOpenProfile();
            if (!session.Advance(DateTime.Now))
                return new CommerceTransactionResult(CommerceTransactionCode.PersistenceFailed, "返利存档刷新失败，请重试。");
            if (RebateRules.VoucherItemId != Catalog.Data.settings.voucherItemId)
                return new CommerceTransactionResult(CommerceTransactionCode.InvalidRewards, "返利代金券配置不一致。");
            return OfflineCommerceTransaction.ClaimCashRebate(session.State,
                RebateRules.VoucherItemId, RebateRules.CurrentAwards(CurrentCashRechargeValue), session.Persist);
        }

        public CommerceTransactionResult ClaimAccumulated(int level)
        {
            RequireOpenProfile();
            return offers.ClaimAccumulated(level);
        }

        public CommerceTransactionResult Exchange(long amount)
        {
            RequireOpenProfile();
            return offers.Exchange(amount);
        }

        public void CloseProfile()
        {
            profile = null;
            session = null;
            offers = null;
            ActiveProfileSlotId = null;
        }

        private void EnsureCatalog()
        {
            if (slots == null) slots = new ProfileSlotCatalog(string.IsNullOrEmpty(PersistentRoot) ? Zjcs.Offline.State.UserDataStorage.Root : PersistentRoot);
            if (assetCatalog == null) assetCatalog = OfficialCommerceAssetCatalog.LoadDefault();
            if (Catalog == null) Catalog = new OfficialCommerceCatalogView(assetCatalog.Load());
        }

        private void RequireOpenProfile()
        {
            if (session == null || offers == null || profile == null)
                throw new InvalidOperationException("Open an existing character profile before using the commerce feature.");
        }
    }
}

