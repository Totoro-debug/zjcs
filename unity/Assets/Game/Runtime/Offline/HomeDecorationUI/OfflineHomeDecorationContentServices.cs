using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.Home;
using Zjcs.Offline.Progression;

namespace Zjcs.Offline.HomeDecorationUI
{
    public interface IOfflineHomeDecorationPresentation
    {
        bool HasFurniture(EFurniture furniture);
        void Preview(HomeSkinPreviewData preview);
        void SelectionSaved();
        void SystemMessage(string textKey);
    }

    // One real character/home save scope supplies all three original contents.
    // The enclosing window closes its contents before disposing this service.
    public class OfflineHomeDecorationContentServices : IHomeDecorationContentServices, IProfessionItemPlayer, IDisposable
    {
        sealed class Item : IProfessionItemData
        {
            internal OfflineHomeDecorationContentServices Owner;
            public int Id => Info.ClassId;
            public long Count => Owner.GetItemAmount(Id);
            public IProfessionItemInfo Info { get; internal set; }
            public Quality GetQuality() => Info.Quality;
            public bool CanExpire() => false;
        }
        readonly OfflineHomeDecorationCatalog catalog;
        readonly OfflineMainlineProgressSession profile;
        readonly OfflineHomeIncomeSession home;
        readonly OfflineHomeProgression transactions;
        readonly IOfflineHomeDecorationPresentation presentation;
        readonly Dictionary<int, Item> items = new Dictionary<int, Item>();
        readonly HashSet<IHomeDecorationItemNewMark> registered = new HashSet<IHomeDecorationItemNewMark>();
        readonly HashSet<IHomeDecorationItemNewMark> additions = new HashSet<IHomeDecorationItemNewMark>();
        Dictionary<int, long> observed;
        bool needUpdate = true, needAdditions, updating, disposed;

        public OfflineHomeDecorationContentServices(OfflineHomeDecorationCatalog catalog,
            OfflineMainlineProgressSession profile, OfflineHomeIncomeSession home, OfficialHomeRules rules,
            IOfflineHomeDecorationPresentation presentation)
        {
            this.catalog = catalog ?? throw new ArgumentNullException(nameof(catalog));
            this.profile = profile ?? throw new ArgumentNullException(nameof(profile));
            this.home = home ?? throw new ArgumentNullException(nameof(home));
            this.presentation = presentation ?? throw new ArgumentNullException(nameof(presentation));
            catalog.BindSelectionRules(rules);
            transactions = new OfflineHomeProgression(rules);
            observed = Counts();
        }
        Dictionary<int, long> Counts() => profile.Save.Player.Inventory.GroupBy(row => row.ItemId)
            .ToDictionary(group => group.Key, group => group.Sum(row => row.Count));
        Item Data(int id)
        {
            if (!items.TryGetValue(id, out var item)) {
                var info = catalog.GetItemInfo(id) ?? throw new InvalidOperationException("Bind the current ItemInfo for " + id);
                items.Add(id, item = new Item { Owner = this, Info = info });
            }
            return item;
        }
        void Alive() { if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeDecorationContentServices)); }
        public IProfessionItemPlayer MainPlayer => this;
        public List<EFurniture> FurnitureSortOrder => catalog.FurnitureSortOrder;
        public List<HomeThemeType> ThemeSortOrder => catalog.ThemeSortOrder;
        public List<HomeEnvironmentType> EnvironmentSortOrder => catalog.EnvironmentSortOrder;
        public IHomeDecorationSkinParser<EFurniture> FurnitureParser => catalog.FurnitureParser;
        public IHomeDecorationSkinParser<HomeThemeType> ThemeParser => catalog.ThemeParser;
        public IHomeDecorationSkinParser<HomeEnvironmentType> EnvironmentParser => catalog.EnvironmentParser;
        public IProfessionItemInfo GetItemInfo(int id) => catalog.GetItemInfo(id);
        public HomeDecorationItemType GetItemType(IProfessionItemInfo info) => catalog.GetItemType(info);
        public EFurniture GetSkinItemFurnitureType(IProfessionItemInfo info) => GetItemType(info) == HomeDecorationItemType.FurnitureSkin
            ? FurnitureParser.Get(info.ClassId).Type : EFurniture.None;
        public HomeThemeType GetThemeType(int id) => ThemeParser.Get(id).Type;
        public HomeEnvironmentType GetEnvironmentType(int id) => EnvironmentParser.Get(id).Type;
        public IEnumerable<IProfessionItemData> FindItemsById(int id) => GetItemAmount(id) > 0
            ? new IProfessionItemData[] { Data(id) } : Array.Empty<IProfessionItemData>();
        public IEnumerable<IProfessionItemData> FindItemsByItemType(HomeDecorationItemType type) => Counts()
            .Where(pair => pair.Value > 0 && GetItemType(GetItemInfo(pair.Key)) == type).Select(pair => Data(pair.Key));
        public long GetItemAmount(int id) => profile.Save.Player.Inventory.Where(row => row.ItemId == id).Sum(row => row.Count);
        public event Action<IProfessionItemData, long, object> OnItemCountUpdate;
        public bool CanGetItemFromMapLocation(object location) => throw new NotSupportedException("Decoration contents do not query map item sources.");
        public bool HasFurniture(EFurniture furniture) => presentation.HasFurniture(furniture);
        public int GetCurFurnitureSkinId(EFurniture type) => home.SkinOf(0, (int)type)?.SkinItemId ?? FurnitureParser.GetDefaultSkin(type).SkinItemId;
        public int GetCurHomeThemeSkinId(HomeThemeType type) => home.SkinOf(1, (int)type)?.SkinItemId ?? ThemeParser.GetDefaultSkin(type).SkinItemId;
        public int GetCurEnvironmentSkinId(HomeEnvironmentType type) => home.SkinOf(2, (int)type)?.SkinItemId ?? EnvironmentParser.GetDefaultSkin(type).SkinItemId;
        public void EquipFurnitureSkin(int id, Action success) => Equip(id, 0, FurnitureParser, success);
        public void EquipHomeTheme(int id, Action success) => Equip(id, 1, ThemeParser, success);
        public void EquipHomeEnvironment(int id, Action success) => Equip(id, 2, EnvironmentParser, success);
        void Equip<T>(int id, int category, IHomeDecorationSkinParser<T> parser, Action success) where T : Enum
        {
            Alive(); Synchronize();
            var skin = parser.Get(id);
            if (skin == null) return;
            if (!transactions.EquipSkin(home, category, Convert.ToInt32(skin.Type), id, GetItemAmount,
                "home:decoration:" + Guid.NewGuid().ToString("N"))) return;
            presentation.SelectionSaved();
            success?.Invoke();
        }
        public void PublishPreview(HomeSkinPreviewData preview) { Alive(); presentation.Preview(preview); }
        public void SystemMessage(string textKey) => presentation.SystemMessage(textKey);
        public bool CanShowNewMark(IProfessionItemInfo info)
        {
            switch (GetItemType(info)) {
                case HomeDecorationItemType.FurnitureSkin: return FurnitureParser.Get(info.ClassId) is var furniture && furniture != null && !furniture.IsDefault;
                case HomeDecorationItemType.HomeThemeSkin: return ThemeParser.Get(info.ClassId) is var theme && theme != null && !theme.IsDefault;
                case HomeDecorationItemType.HomeEnvironmentSkin: return EnvironmentParser.Get(info.ClassId) is var environment && environment != null && !environment.IsDefault;
                default: return false;
            }
        }
        bool CheckUpdating()
        {
            if (updating) Debug.LogError("Can not Do this operation in Updating");
            return updating;
        }
        public void Register(IHomeDecorationItemNewMark mark)
        {
            Alive(); if (CheckUpdating()) return;
            registered.Add(mark); additions.Add(mark); needAdditions = true;
        }
        public void UnRegister(IHomeDecorationItemNewMark mark)
        {
            if (CheckUpdating()) return;
            registered.Remove(mark); additions.Remove(mark);
        }
        public void RemoveNewItem(IProfessionItemData item)
        {
            Alive(); if (CheckUpdating()) return;
            if (!profile.IsNewSessionItem(item.Info.ClassId)) return;
            profile.RemoveNewSessionItem(item.Info.ClassId); needUpdate = true;
        }
        public void Synchronize()
        {
            Alive(); profile.Reload(); var next = Counts();
            var previous = observed; observed = next;
            foreach (int id in previous.Keys.Union(next.Keys)) {
                previous.TryGetValue(id, out long before); next.TryGetValue(id, out long count);
                if (before == count) continue;
                needUpdate = true; OnItemCountUpdate?.Invoke(Data(id), before, null);
            }
        }
        public virtual void LateUpdate()
        {
            Alive();
            // Selected ItemNewMarkManager scheduling. Membership lives in the
            // existing player-session ledger, never in a second decoration ledger.
            if (needUpdate) {
                needUpdate = false;
                if (needAdditions) {
                    needAdditions = false;
                    var all = new HashSet<IHomeDecorationItemNewMark>(registered); all.UnionWith(additions);
                    UpdateMarks(all); additions.Clear();
                } else UpdateMarks(registered);
            } else if (needAdditions) {
                needAdditions = false; UpdateMarks(additions); additions.Clear();
            }
        }
        void UpdateMarks(IEnumerable<IHomeDecorationItemNewMark> marks)
        {
            updating = true;
            foreach (var mark in marks) try { mark.BeforeNewItemUpdate(); } catch (Exception error) { Debug.LogException(error); }
            foreach (var item in Counts().Where(pair => pair.Value > 0 && profile.IsNewSessionItem(pair.Key)).Select(pair => Data(pair.Key)))
                foreach (var mark in marks) try { mark.OnNewItemUpdate(item); } catch (Exception error) { Debug.LogException(error); }
            foreach (var mark in marks) try { mark.AfterNewItemUpdate(); } catch (Exception error) { Debug.LogException(error); }
            updating = false;
        }
        public virtual void Dispose()
        {
            if (disposed) return;
            disposed = true; registered.Clear(); additions.Clear(); OnItemCountUpdate = null;
        }
    }
}
