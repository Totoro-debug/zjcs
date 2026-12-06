using System;
using System.Collections.Generic;
using System.Linq;
using Cysharp.Threading.Tasks;
using TMPro;
using UnityEngine;
using Zjcs.Offline.HomeAirship;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeNativeAssets;
using Zjcs.Official.HomeAirship;
using Zjcs.Official.HomeActivityEntryUI;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeFunctionMenuUI;
using Zjcs.Official.SystemMessages;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;

namespace Zjcs.Offline.HomeAirshipUI
{
    // One original AirShipBanner owns its rotating native instances and leases.
    public sealed class OfflineHomeAirshipActivitySource : IOfflineAirshipActivitySource, IWorldLanguageSpriteServices, IDisposable
    {
        private sealed class Subscription : IDisposable
        {
            Action release;
            public Subscription(Action release) { this.release = release; }
            public void Dispose() { var callback = release; release = null; callback?.Invoke(); }
        }
        private sealed class SpriteLease : IWorldLanguageSpriteHandle
        {
            public Sprite Result { get; private set; }
            private Action release;
            public SpriteLease(Sprite sprite, Action release) { Result = sprite; this.release = release; }
            public void Release(bool tryUnloadAsset) => Dispose();
            public void Dispose() { var callback=release; release=null; Result=null; callback?.Invoke(); }
        }
        private sealed class Frame
        {
            public GameObject Root;
            public IDisposable Resource, FontBinding;
            public Action ReleaseFonts;
            public bool Releasing;
        }
        private sealed class Lifetime : MonoBehaviour
        {
            internal Action Released;
            private void OnDestroy() { var release=Released; Released=null; release?.Invoke(); }
        }
        private readonly OfflineHomeAirshipIntroductions pages;
        private readonly OfflineHomeAirshipConfiguration configuration;
        private readonly OfflineHomeAirshipBannerAssets assets;
        private readonly HomeNativePrefabLoader loader = new HomeNativePrefabLoader();
        private readonly HashSet<WorldMultiLanguageSpriteRenderer> registered = new HashSet<WorldMultiLanguageSpriteRenderer>();
        private readonly List<Frame> frames = new List<Frame>();
        private readonly IHomeActivityEntryTipServices additional;
        private readonly Func<ActivityEntryType, int, bool> openAdditional;
        private readonly Func<string, string> additionalText;
        private readonly HashSet<Subscription> subscriptions = new HashSet<Subscription>();
        private bool disposed;
        private int spriteHandles;
        public string CurrentLanguage => "zh_CN";
        public bool Released => disposed && frames.Count == 0 && registered.Count == 0 && spriteHandles == 0;
        public int FrameCount => frames.Count;
        public OfflineHomeAirshipActivitySource(OfflineHomeAirshipIntroductions pages,
            OfflineHomeAirshipConfiguration configuration, OfflineHomeAirshipBannerAssets assets)
            : this(pages, configuration, assets, null, null, null) { }
        public OfflineHomeAirshipActivitySource(OfflineHomeAirshipIntroductions pages,
            OfflineHomeAirshipConfiguration configuration, OfflineHomeAirshipBannerAssets assets,
            IHomeActivityEntryTipServices additional, Func<ActivityEntryType, int, bool> openAdditional,
            Func<string, string> additionalText)
        {
            this.pages=pages??throw new ArgumentNullException(nameof(pages));
            this.configuration=configuration??throw new ArgumentNullException(nameof(configuration));
            this.assets=assets?assets:throw new ArgumentNullException(nameof(assets));
            if ((additional == null) != (openAdditional == null)) throw new ArgumentException("Bind both the actual additional entries and their page owner.");
            this.additional = additional; this.openAdditional = openAdditional; this.additionalText = additionalText;
        }
        public IDisposable Subscribe(Action changed)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeAirshipActivitySource));
            if (changed == null) throw new ArgumentNullException(nameof(changed));
            Subscription subscription = null;
            subscription = new Subscription(() => {
                if (additional != null) additional.ActivitiesUpdated -= changed;
                subscriptions.Remove(subscription);
            });
            subscriptions.Add(subscription);
            if (additional != null) additional.ActivitiesUpdated += changed;
            return subscription;
        }
        public IEnumerable<AirshipActivityEntry> Entries()
        {
            if(disposed) yield break;
            foreach(int id in pages.ActivityIds)
            {
                var entry=configuration.MatchActivity((int)ActivityEntryType.LinkageActivityPreview,id);
                if(entry!=null && pages.CanOpen(id)) yield return entry;
            }
            if (additional != null && additional.HasPlayer)
                foreach (var row in additional.ActivityEntryDatas) {
                    var entry = configuration.MatchActivity((int)row.Type, row.Id);
                    if (entry != null) yield return entry;
                }
        }
        private bool HasAdditional(AirshipActivityEntry entry) => additional != null && additional.HasPlayer
            && additional.ActivityEntryDatas.Any(value => (int)value.Type == entry.EntryType && value.Id == entry.ActivityId);
        private void RequireOwnedEntry(AirshipActivityEntry entry)
        {
            if(disposed || entry==null || configuration.MatchActivity(entry.EntryType,entry.ActivityId)==null
                || (entry.EntryType == (int)ActivityEntryType.LinkageActivityPreview ? !pages.CanOpen(entry.ActivityId) : !HasAdditional(entry)))
                throw new InvalidOperationException("The original Airship entry has no active native page owner.");
        }
        public void Click(AirshipActivityEntry entry)
        {
            RequireOwnedEntry(entry);
            if (entry.EntryType == (int)ActivityEntryType.LinkageActivityPreview) pages.Show(entry.ActivityId);
            else openAdditional((ActivityEntryType)entry.EntryType, entry.ActivityId);
        }
        public string SubtitleKey(AirshipActivityEntry entry)
        { RequireOwnedEntry(entry); return $"activity_entry_{(ActivityEntryType)entry.EntryType}_{entry.ActivityId}_subTitle"; }
        private string Text(string key) => pages.TryGetText(key,out string text) || assets.TryGetTitle(key,out text) ? text : additionalText?.Invoke(key) ?? key;
        public GameObject LoadBanner(AirshipActivityEntry entry, Transform slot)
        {
            RequireOwnedEntry(entry);
            var handle=loader.LoadPrefab(configuration.BannerPrefabPath(entry.EntryType,entry.ActivityId));
            if(!handle.Result) { handle.Dispose(); throw new InvalidOperationException("The original Airship banner is unbound."); }
            var frame=new Frame { Resource=handle }; frames.Add(frame);
            try
            {
                using(var factory=new HomeNativePrefabFactory(root=>{
                    frame.Root=root;
                    root.AddComponent<Lifetime>().Released=()=>Release(frame).Forget();
                    foreach(var image in root.GetComponentsInChildren<WorldMultiLanguageSpriteRenderer>(true)) image.Services=this;
                    var fonts=OfflineHomeHudAssets.LoadDefault().CreateFontService(); frame.ReleaseFonts=fonts.Dispose; fonts.Initialize();
                    frame.FontBinding=new SystemMessageFontBinding(root);
                    foreach(var text in root.GetComponentsInChildren<TMP_Text>(true)) fonts.SetupFont(text.font);
                    foreach(var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)) text.Localizer=Text;
                    var item=root.GetComponentInChildren<AirshipActivityBannerItem>(true);
                    if(!item) throw new InvalidOperationException("The original Airship activity banner controller is missing.");
                    item.Init(entry);
                })) return factory.Instantiate(handle.Result,slot,false);
            }
            catch { if(frame.Root) { frame.Root.SetActive(false);Object.Destroy(frame.Root); } Release(frame).Forget();throw; }
        }
        public void Register(WorldMultiLanguageSpriteRenderer item) => registered.Add(item);
        public void Unregister(WorldMultiLanguageSpriteRenderer item) => registered.Remove(item);
        public IWorldLanguageSpriteHandle LoadSprite(string path)
        {
            if(disposed) throw new ObjectDisposedException(nameof(OfflineHomeAirshipActivitySource));
            spriteHandles++;
            return new SpriteLease(assets.FindLanguageSprite(path),()=>spriteHandles--);
        }
        private async UniTask Release(Frame frame)
        {
            if(frame.Releasing)return;
            frame.Releasing=true;
            while(frame.Root) await UniTask.NextFrame();
            try
            {
                try { frame.ReleaseFonts?.Invoke(); }
                finally { try { frame.FontBinding?.Dispose(); } finally { frame.Resource?.Dispose(); } }
            }
            finally { frames.Remove(frame); if(disposed&&frames.Count==0)loader.Dispose(); }
        }
        public void ReleaseBanners()
        {
            foreach(var frame in frames.ToArray())
            {
                if(frame.Root) { frame.Root.SetActive(false);Object.Destroy(frame.Root); }
                Release(frame).Forget();
            }
        }
        public void Dispose()
        {
            if(disposed)return;
            disposed=true; foreach (var subscription in subscriptions.ToArray()) subscription.Dispose();
            ReleaseBanners();if(frames.Count==0)loader.Dispose();
        }
    }
}
