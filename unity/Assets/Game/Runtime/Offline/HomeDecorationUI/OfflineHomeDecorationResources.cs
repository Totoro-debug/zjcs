using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Object = UnityEngine.Object;

namespace Zjcs.Offline.HomeDecorationUI
{
    // Owns the original dynamic assets and fonts for one decoration window.
    // The canonical item services and player session remain borrowed.
    public sealed class OfflineHomeDecorationResources : IDisposable
    {
        sealed class ShortName : ArgBase
        {
            readonly Func<string> text;
            public ShortName(Func<string> text) { this.text = text; }
            public override string ToString()
            {
                string value = text();
                return value.Length <= 4 ? value : value.Substring(value.Length - 4);
            }
        }
        sealed class Info : IProfessionItemInfo
        {
            readonly Dictionary<string, object> row;
            readonly OfflineHomeDecorationTexts texts;
            public Info(Dictionary<string, object> row, OfflineHomeDecorationTexts texts) { this.row = row; this.texts = texts; }
            public int ClassId => Convert.ToInt32(row["ClassId"]);
            public string Icon => (string)row["RawIcon"];
            public string IconEffect => (string)row["IconEffect"];
            public Quality Quality => (Quality)Convert.ToInt32(row["Quality"]);
            public bool CanOverlap => (bool)row["CanOverlap"];
            public object GetFakeIcon() => new ShortName(() => texts.Text("item_" + ClassId + "_name"));
        }
        sealed class Icons : IProfessionItemIconContext
        {
            readonly OfflineHomeDecorationResources resources;
            readonly IProfessionItemIconContext canonical;
            public Icons(OfflineHomeDecorationResources resources, IProfessionItemIconContext canonical, IProfessionItemPlayer player)
            { this.resources = resources; this.canonical = canonical; Player = player; }
            public ItemIconConfig Config => canonical.Config;
            public Object GrayConfig => canonical.GrayConfig;
            public IProfessionItemColors Colors => canonical.Colors;
            public IProfessionItemPlayer Player { get; }
            public IProfessionItemInfo GetItemInfo(int id) => resources.Catalog.GetItemInfo(id);
            public object Compact(long count) => canonical.Compact(count);
            public object CultureText(string key) => new CultureTextArg(resources.Texts.Text(key), Array.Empty<object>(), false);
            public string GetItemNameKey(int id) => "item_" + id + "_name";
            public bool TryGetSourceData(int id, out IReadOnlyList<IProfessionItemSource> sources) => canonical.TryGetSourceData(id, out sources);
            public bool CanMerge(int id, bool recursion) => canonical.CanMerge(id, recursion);
            public object GetLocationInfos(int id) => canonical.GetLocationInfos(id);
            public void SetUIGray(Object config, GameObject root, bool gray) => canonical.SetUIGray(config, root, gray);
            public void SetSoundSwitch(ProfessionItemSoundSwitch sound, GameObject emitter) => canonical.SetSoundSwitch(sound, emitter);
            public GameObject Instantiate(GameObject prefab, Transform parent, EUIInstantiateFlag flag = EUIInstantiateFlag.All)
                => canonical.Instantiate(prefab, parent, flag);
            public void InstantiateAsync(string prefab, Transform parent, Action<GameObject> callback) => canonical.InstantiateAsync(prefab, parent, callback);
            public void PopupInfoDialog(IProfessionItemData item, IWindowOperator owner, long required, Action<GameObject> callback)
                => canonical.PopupInfoDialog(item, owner, required, callback);
            public void PopupInfoDialog(IProfessionItemInfo info, IWindowOperator owner, long required, Action<GameObject> callback)
                => canonical.PopupInfoDialog(info, owner, required, callback);
        }
        readonly OfflineProfessionImageCatalog images;
        bool disposed;
        public OfflineHomeDecorationCatalog Catalog { get; }
        public OfflineHomeDecorationTexts Texts { get; }
        public FontAssetFontService Fonts { get; }
        public IProfessionImageResourceLoader Images { get; }
        public ItemIconAttachmentManager Attachments { get; }
        public OfflineHomeHudAssets Hud { get; }

        public OfflineHomeDecorationResources()
        {
            Texts = OfflineHomeDecorationTexts.LoadDefault();
            var rows = OfficialCurrentHomeRuleAssetCatalog.LoadDefault().Rows("item")
                .ToDictionary(row => Convert.ToInt32(row["ClassId"]));
            Catalog = new OfflineHomeDecorationCatalog(OfficialCurrentHomeRuleAssetCatalog.LoadDefault(),
                id => rows.TryGetValue(id, out var row) ? new Info(row, Texts) : null);
            Hud = OfflineHomeHudAssets.LoadDefault();
            Fonts = Hud.CreateFontService();
            try {
                Fonts.Initialize();
                var common = OfflineHomeCurrencyAssets.LoadDefault();
                var wearing = common.attachmentConfig.Templates.Single(row => row.Type == ItemIconAttachmentType.WearingHomeSkin);
                images = ScriptableObject.CreateInstance<OfflineProfessionImageCatalog>();
                images.Entries = Resources.Load<OfflineProfessionImageCatalog>("Home/Decoration/Images").Entries
                    .Concat(common.images.Entries).Concat(new[] { new OfflineProfessionImageCatalog.Entry {
                        Path = "DecorationWearingAttachment", AssetGuid = wearing.GuidProxy.AssetGuid,
                        Asset = Resources.Load<GameObject>("Home/Decoration/UI/HomeSkinWearingIconGo") } }).ToArray();
                Images = new OfflineProfessionImageResourceLoader(images);
                Attachments = new ItemIconAttachmentManager(Images, () => common.attachmentConfig, new GAction());
            } catch { Dispose(); throw; }
        }
        public IProfessionItemIconContext BindIcons(IProfessionItemIconContext canonical, IProfessionItemPlayer player)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeDecorationResources));
            return new Icons(this, canonical ?? throw new ArgumentNullException(nameof(canonical)),
                player ?? throw new ArgumentNullException(nameof(player)));
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            Attachments?.Dispose(); Fonts?.Dispose();
            if (images) Object.Destroy(images);
        }
    }
}
