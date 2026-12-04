using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using Spine.Unity;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.State;
using Zjcs.Offline.Progression;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Validation.HomeCommon;
using Object = UnityEngine.Object;

public static partial class HomeAirshipRuntimeValidation
{
    private static IEnumerator SelectDecoration(int id, bool weather)
    {
        home.Hud.ShowHomeSkins();
        yield return Until(() => Shown<HomeSkinPanel>(), "Original decoration panel finishes its opening animation");
        var panel = Object.FindObjectOfType<HomeSkinPanel>();
        var main = panel.MainTabItems.Single(item => item.ItemType ==
            (weather ? HomeDecorationItemType.HomeEnvironmentSkin : HomeDecorationItemType.FurnitureSkin));
        var toggle = main.GetComponent<WorldTabItem>();
        if (!toggle.isOn)
        {
            Debug.Log("AIRSHIP_DECORATION_TAB: " + main.name + "; active=" + main.gameObject.activeInHierarchy
                + "; interactable=" + toggle.IsInteractable() + "; function=" + main.FunctionType);
            yield return Capture("decoration-before-" + id);
            yield return HomeValidationInput.ScrollIntoView(toggle, Require, () => Capture("decoration-unreachable-" + id));
            HomeValidationInput.ClickVisible(toggle, Require);
        }
        yield return Frames(3);
        Toggle category;
        LoopScrollRect list;
        if (weather)
        {
            category = panel.GetComponentsInChildren<HomeSkinEnvironmentSubTabItem>(false)
                .Single(item => item.NameText.myKey == "HomeEnvironmentType.Weather").ItemToggle;
            list = panel.GetComponentInChildren<HomeSkinEnvironmentContent>().HomeSkinItemScrollRect;
        }
        else
        {
            category = panel.GetComponentsInChildren<HomeSkinFurnitureSubTabItem>(false)
                .Single(item => item.NameText.myKey == "Efurniture.Airship").ItemToggle;
            list = panel.GetComponentInChildren<HomeSkinFurnitureContent>().HomeSkinItemScrollRect;
        }
        if (!category.isOn) HomeValidationInput.ClickVisible(category, Require);
        yield return Frames(3);
        Button FindCard() => panel.GetComponentsInChildren<HomeSkinItem>(false)
            .FirstOrDefault(item => item.ItemInfo != null && item.ItemInfo.ItemInfo.ClassId == id)?.ItemIcon.Button;
        yield return HomeValidationInput.ScrollLoopIntoView(list, FindCard, Require);
        HomeValidationInput.ClickVisible(FindCard(), Require);
        yield return Frames(3);
        Require(home.Session.SkinOf(weather ? 2 : 0, weather ? 1 : 13)?.SkinItemId == id,
            "Original card durably selects " + (weather ? "weather " : "Airship skin ") + id);
        HomeValidationInput.ClickVisible(panel.CloseBtn, Require);
        yield return Until(() => !panel, "Original decoration camera return and close animation complete");
        yield return Frames(4);
        Focus();
    }

    private static void CheckDecorationActor(string prefab)
    {
        var root = home.NativeFurnitureInstance(EFurniture.Airship);
        Require(root && root.activeInHierarchy && root.name == prefab + "(Clone)", "Mount current native " + prefab);
        Require(root.GetComponentsInChildren<Component>(true).All(value => value), "No missing scripts in " + prefab);
        Require(Mathf.Abs(root.transform.position.x - -16.367000579833984f) < .001f
            && Mathf.Abs(root.transform.position.y - -4.5149993896484375f) < .001f, "Preserve the official outdoor slot for " + prefab);
        Require(Actor.Services != null && Actor.AirshipServices != null
            && Actor.GetState() == FurnitureBase.EFurnitureState.Functional, "Rebind real services and functional state for " + prefab);
        Require(Field<SkeletonAnimation>(Actor, "mAirship").AnimationState.GetCurrent(0)?.Loop == true,
            "Original looping animation runs for " + prefab);
        var banners = root.GetComponentsInChildren<AirShipBanner>(true);
        Require(banners.Length == (prefab.Contains("YellowDuck") ? 0 : 1),
            "Preserve whether the original selected skin includes a billboard");
        Require(banners.All(value => value.enabled && value.BannerServices.HasAirship),
            "Skin replacement binds only the installed native activity owner");
        var touch = Field<List<GameObject>>(Actor, "mTouchList").Select(value => value.GetComponent<Collider>())
            .First(value => value && value.enabled && value.gameObject.activeInHierarchy);
        ClickAirshipHull();
        Require(Field<TMPro.TMP_Text>(home.Hud, "toast").text == "交易所与拍卖已按离线范围关闭" && !home.Hud.AnyModalOpen,
            "Injected native click retains confirmed offline behavior for " + prefab);
    }

    private static IEnumerator CheckDecorations()
    {
        foreach (int id in new[] { 4232, 4901 })
        {
            if (home.Profile.InventoryCount(id) > 0) continue;
            Require(home.Profile.ApplyInventoryTransaction("airship-test:skin:" + id, save => {
                var grant = OfflineInventoryOperations.Grant(save.Player, id, 1, DateTimeOffset.UtcNow.ToUnixTimeSeconds());
                if (!grant.IsApplied) throw new InvalidOperationException("Cannot seed isolated decoration " + id);
            }).IsApplied, "Grant actual decoration ownership in isolated inventory: " + id);
        }
        var cases = new[] {
            (id: 4901, weather: true, prefab: "AirshipSnow", frame: "09-airship-snow"),
            (id: 4232, weather: false, prefab: "Airship_YellowDuckSnow", frame: "08-airship-duck-snow"),
            (id: 4900, weather: true, prefab: "Airship_YellowDuck", frame: "07-airship-duck"),
            (id: 4212, weather: false, prefab: "Airship", frame: "10-airship-default") };
        foreach (var value in cases)
        {
            yield return SelectDecoration(value.id, value.weather);
            CheckDecorationActor(value.prefab);
            if (value.prefab == "AirshipSnow") yield return CheckIntroduction(false, false, "snow-");
            yield return Capture(value.frame);
            home.Close(); home = null; yield return Frames(4);
            Open(); yield return Frames(6); Focus();
            Require(home.Session.SkinOf(value.weather ? 2 : 0, value.weather ? 1 : 13)?.SkinItemId == value.id,
                "Cold reload retains the selected decoration " + value.id);
            CheckDecorationActor(value.prefab);
        }
        Require(errors == 0, "No Unity errors during native Airship decoration and weather flow");
    }
}
