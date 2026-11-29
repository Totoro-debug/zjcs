using System;
using System.Collections.Generic;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using UnityEngine.UI;

namespace UnityEngine { }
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
    public sealed class WorldMultiLanguageText { }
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
    sealed class Services : IHomeDecorationItemServices
    {
        public bool CanShow;
        public int Registrations, Unregistrations;
        public IHomeDecorationItemNewMark Registered, Unregistered;
        public void Register(IHomeDecorationItemNewMark marker) { Registered = marker; Registrations++; }
        public void UnRegister(IHomeDecorationItemNewMark marker) { Unregistered = marker; Unregistrations++; }
        public bool CanShowNewMark(IProfessionItemInfo info) { return CanShow; }
        public IEnumerable<IProfessionItemData> FindItemsById(int id) { throw new Exception("Subtabs do not query owned copies"); }
        public void RemoveNewItem(IProfessionItemData item) { throw new Exception("Subtabs do not consume new marks"); }
    }
    static int checks;
    static void Require(bool value, string message) { if (!value) throw new Exception(message); checks++; }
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
        return checks;
    }
}
