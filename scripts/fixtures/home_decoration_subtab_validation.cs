using System;
using System.Collections.Generic;
using System.Reflection;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using UnityEngine.UI;
using Zjcs.Official.HomeUI;
using Zjcs.Official.HomeEntityCreation;

namespace UnityEngine
{
    public class Object { }
    public class MonoBehaviour : Object { }
    public sealed class SerializeField : Attribute { }
}
namespace UnityEngine.Events
{
    public delegate void UnityAction<T>(T value);
    public class UnityEvent<T>
    {
        event UnityAction<T> listeners;
        public void AddListener(UnityAction<T> listener) { listeners += listener; }
        public void RemoveListener(UnityAction<T> listener) { listeners -= listener; }
        public void Invoke(T value) { listeners?.Invoke(value); }
    }
}
namespace UnityEngine.UI
{
    public sealed class ToggleGroup { }
    public sealed class Toggle
    {
        public ToggleGroup group;
        bool value;
        public readonly UnityEngine.Events.UnityEvent<bool> onValueChanged = new UnityEngine.Events.UnityEvent<bool>();
        public bool isOn { get { return value; } set { if (this.value != value) { this.value = value; onValueChanged.Invoke(value); } } }
    }
}
namespace Zjcs.Official.ProfessionUI
{
    public class UIBase
    {
        protected void InitWrapper(Action action) { action(); }
        protected virtual void OnEnableAndInited() { }
        protected virtual void OnDisableAndInited() { }
    }
    public interface IProfessionItemInfo { int ClassId { get; } }
    public interface IProfessionItemData { IProfessionItemInfo Info { get; } }
}
namespace Zjcs.Official.WorldUI
{
    public sealed class WorldMultiLanguageText { public string Key; public void SetKey(string key) { Key = key; } }
    public sealed class WorldStateSwitcher<T> { public T State; public void SetState(T state) { State = state; } }
}

public static class HomeDecorationSubTabChecks
{
    enum Category { Bed, Desk }
    sealed class Info : IProfessionItemInfo { public int ClassId { get; set; } }
    sealed class Item : IProfessionItemData { public IProfessionItemInfo Info { get; set; } }
    sealed class Tab : HomeSkinSubTabItem<Category>
    {
        public int FilterCalls;
        public void Enable() { OnEnableAndInited(); }
        public void Disable() { OnDisableAndInited(); }
        protected override bool OnNewItemUpdate(IProfessionItemInfo info)
        {
            FilterCalls++;
            return info.ClassId == (mEnumType == Category.Bed ? 4215 : 4216) && ServicesCanShow(info);
        }
        public Func<IProfessionItemInfo, bool> ServicesCanShow;
    }
    sealed class Services : IHomeDecorationSubTabServices
    {
        public bool CanShow;
        public int Registrations, Unregistrations;
        public IHomeDecorationItemNewMark Registered, Unregistered;
        public HomeDecorationItemType ItemType;
        public int ParserCalls, WearabilityCalls;
        public void Register(IHomeDecorationItemNewMark marker) { Registered = marker; Registrations++; }
        public void UnRegister(IHomeDecorationItemNewMark marker) { Unregistered = marker; Unregistrations++; }
        public bool CanShowNewMark(IProfessionItemInfo info) { WearabilityCalls++; return CanShow; }
        public HomeDecorationItemType GetItemType(IProfessionItemInfo info) { return info.ClassId == 999 ? 0 : ItemType; }
        public EFurniture GetSkinItemFurnitureType(IProfessionItemInfo info) { ParserCalls++; return info.ClassId == 1 ? EFurniture.Bed : EFurniture.Desk; }
        public HomeThemeType GetThemeType(int id) { ParserCalls++; return id == 1 ? HomeThemeType.House : HomeThemeType.Background; }
        public HomeEnvironmentType GetEnvironmentType(int id) { ParserCalls++; return id == 1 ? HomeEnvironmentType.Weather : HomeEnvironmentType.None; }
        public IEnumerable<IProfessionItemData> FindItemsById(int id) { throw new Exception("Subtabs do not query owned copies"); }
        public void RemoveNewItem(IProfessionItemData item) { throw new Exception("Subtabs do not consume new marks"); }
    }
    static int checks;
    static void Require(bool value, string message) { if (!value) throw new Exception(message); checks++; }
    static void CheckCategory<T>(HomeSkinSubTabItem<T> tab, T category, HomeDecorationItemType itemType, string nameKey) where T : Enum
    {
        var services = new Services { CanShow = true, ItemType = itemType };
        tab.Services = services; tab.ItemToggle = new Toggle();
        tab.NameText = new WorldMultiLanguageText(); tab.NewMarkStateSwitcher = new WorldStateSwitcher<bool>();
        tab.Init(category, new ToggleGroup(), false, null);
        tab.GetType().GetMethod("OnEnableAndInited", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(tab, null);
        Require(tab.NameText.Key == nameKey, "The original category uses its exact official language key: " + nameKey);
        tab.BeforeNewItemUpdate();
        tab.OnNewItemUpdate(new Item { Info = new Info { ClassId = 999 } }); tab.AfterNewItemUpdate();
        Require(!tab.NewMarkStateSwitcher.State && services.ParserCalls == 0 && services.WearabilityCalls == 0,
            "Wrong item types are rejected before category parser and player eligibility calls");
        tab.OnNewItemUpdate(new Item { Info = new Info { ClassId = 2 } }); tab.AfterNewItemUpdate();
        Require(!tab.NewMarkStateSwitcher.State && services.ParserCalls == 1 && services.WearabilityCalls == 0,
            "A decoration in another slot never asks the player to wear it");
        services.CanShow = false;
        tab.OnNewItemUpdate(new Item { Info = new Info { ClassId = 1 } }); tab.AfterNewItemUpdate();
        Require(!tab.NewMarkStateSwitcher.State && services.WearabilityCalls == 1,
            "A matching category preserves the player's failed eligibility decision");
        services.CanShow = true;
        tab.OnNewItemUpdate(new Item { Info = new Info { ClassId = 1 } }); tab.AfterNewItemUpdate();
        Require(tab.NewMarkStateSwitcher.State && services.WearabilityCalls == 2,
            "An eligible matching decoration marks its original category");
        tab.GetType().GetMethod("OnDisableAndInited", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(tab, null);
        Require(services.Registrations == 1 && services.Unregistrations == 1,
            "Concrete category disable follows the shared marker lifecycle");
    }
    static void CheckMainTab()
    {
        var services = new Services { ItemType = HomeDecorationItemType.FurnitureSkin };
        var tab = new HomeSkinMainTabItem { Services = services, ItemType = HomeDecorationItemType.FurnitureSkin,
            TabType = HomeSkinType.Furniture, NewMarkStateSwitcher = new WorldStateSwitcher<bool>() };
        var field = typeof(HomeSkinMainTabItem).GetField("mFunctionTypeStr", BindingFlags.Instance | BindingFlags.NonPublic);
        foreach (var pair in new[] { ("HomeFurnitureSkin", 158), ("HomeThemeSkin", 159), ("HomeEnvironmentSkin", 165) }) {
            field.SetValue(tab, pair.Item1);
            Require((int)tab.FunctionType == pair.Item2, "Main tab parses its official function type: " + pair.Item1);
        }
        field.SetValue(tab, "UnknownDecorationFunction");
        bool invalid = false;
        try { var ignored = tab.FunctionType; } catch (ArgumentException) { invalid = true; }
        Require(invalid, "An invalid original function string is rejected by Enum.Parse");
        typeof(HomeSkinMainTabItem).GetMethod("OnEnable", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(tab, null);
        Require(services.Registered == tab && services.Registrations == 1, "Main tab registers its own marker");
        tab.BeforeNewItemUpdate(); tab.OnNewItemUpdate(new Item { Info = new Info { ClassId = 999 } }); tab.AfterNewItemUpdate();
        Require(!tab.NewMarkStateSwitcher.State && services.WearabilityCalls == 0, "Main tab rejects another item type before eligibility");
        tab.OnNewItemUpdate(new Item { Info = new Info { ClassId = 1 } }); tab.AfterNewItemUpdate();
        Require(!tab.NewMarkStateSwitcher.State && services.WearabilityCalls == 1, "A matching main category preserves failed eligibility");
        services.CanShow = true;
        tab.OnNewItemUpdate(new Item { Info = new Info { ClassId = 1 } }); tab.AfterNewItemUpdate();
        Require(tab.NewMarkStateSwitcher.State && services.WearabilityCalls == 2, "An eligible new decoration marks its main category");
        tab.OnNewItemUpdate(new Item { Info = new Info { ClassId = 2 } });
        Require(services.WearabilityCalls == 2, "An already marked main category does not repeat eligibility queries");
        tab.BeforeNewItemUpdate(); tab.AfterNewItemUpdate();
        Require(!tab.NewMarkStateSwitcher.State, "A new refresh pass clears the main category mark");
        typeof(HomeSkinMainTabItem).GetMethod("OnDisable", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(tab, null);
        Require(services.Unregistered == tab && services.Unregistrations == 1, "Main tab unregisters the same marker");
        Require((int)HomeSkinType.None == 0 && (int)HomeSkinType.Theme == 1 && (int)HomeSkinType.Furniture == 2
            && (int)HomeSkinType.Environment == 3, "Original main category enum values are retained");
    }
    public static int Run()
    {
        checks = 0;
        var service = new Services();
        var group = new ToggleGroup();
        var toggle = new Toggle();
        var mark = new WorldStateSwitcher<bool>();
        var tab = new Tab { Services = service, ItemToggle = toggle, NewMarkStateSwitcher = mark,
            ServicesCanShow = service.CanShowNewMark };
        int selected = 0;
        Category actual = Category.Desk;
        tab.Init(Category.Bed, group, true, category => { selected++; actual = category; });
        Require(toggle.isOn && selected == 0, "Initial toggle is set before attaching the select callback");
        tab.Enable();
        Require(toggle.group == group && service.Registered == tab && service.Registrations == 1,
            "Activation binds the original group and registers the same marker");
        toggle.isOn = false;
        Require(selected == 0, "Deselecting a tab never selects a category");
        toggle.isOn = true;
        Require(selected == 1 && actual == Category.Bed, "Selecting a tab forwards its initialized category");
        tab.BeforeNewItemUpdate();
        tab.OnNewItemUpdate(new Item { Info = new Info { ClassId = 4216 } }); tab.AfterNewItemUpdate();
        Require(!mark.State, "An unrelated category does not set the mark");
        tab.OnNewItemUpdate(new Item { Info = new Info { ClassId = 4215 } }); tab.AfterNewItemUpdate();
        Require(!mark.State, "A matching item still uses the concrete wearability decision");
        service.CanShow = true;
        tab.OnNewItemUpdate(new Item { Info = new Info { ClassId = 4215 } }); tab.AfterNewItemUpdate();
        Require(mark.State, "One eligible new item marks the category");
        int filtered = tab.FilterCalls;
        tab.OnNewItemUpdate(new Item { Info = new Info { ClassId = 999 } }); tab.AfterNewItemUpdate();
        Require(mark.State && tab.FilterCalls == filtered, "A later item cannot erase the accumulated mark or repeat the filter");
        tab.BeforeNewItemUpdate(); tab.AfterNewItemUpdate();
        Require(!mark.State, "A fresh inventory pass clears the previous mark");
        tab.Disable();
        Require(service.Unregistered == tab && service.Unregistrations == 1, "Disable unregisters the exact marker");
        toggle.isOn = false; toggle.isOn = true;
        Require(selected == 1, "A pooled disabled tab has no remaining toggle listener");
        var secondGroup = new ToggleGroup();
        tab.Init(Category.Desk, secondGroup, false, category => { selected++; actual = category; }); tab.Enable();
        toggle.isOn = true;
        Require(toggle.group == secondGroup && selected == 2 && actual == Category.Desk,
            "Reusing a tab binds the new group/category with exactly one listener");
        tab.AfterNewItemUpdate();
        Require(!mark.State, "Pooled tabs do not retain the previous category's mark");
        tab.Disable();
        Require(service.Registrations == 2 && service.Unregistrations == 2, "Repeated use balances marker registration");
        Require((int)HomeDecorationItemType.FurnitureSkin == 428 && (int)HomeDecorationItemType.HomeThemeSkin == 429
            && (int)HomeDecorationItemType.HomeEnvironmentSkin == 430, "Original category item IDs are preserved");
        CheckCategory(new HomeSkinFurnitureSubTabItem(), EFurniture.Bed, HomeDecorationItemType.FurnitureSkin, "Efurniture.Bed");
        CheckCategory(new HomeSkinThemeSubTabItem(), HomeThemeType.House, HomeDecorationItemType.HomeThemeSkin, "HomeThemeType.House");
        CheckCategory(new HomeSkinEnvironmentSubTabItem(), HomeEnvironmentType.Weather, HomeDecorationItemType.HomeEnvironmentSkin, "HomeEnvironmentType.Weather");
        CheckMainTab();
        return checks;
    }
}
