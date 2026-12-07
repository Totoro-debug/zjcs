using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Progression;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.State;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Home;
using Zjcs.Validation.HomeCommon;

public static partial class TreasureDetailNativeValidation
{
    private static HomeValidationScenePointer workbenchPointer;
    private static DeskFurniture Workbench => home.NativeFurnitureInstance(EFurniture.Desk)
        ?.GetComponentInChildren<DeskFurniture>(true);

    private static void OpenWorkbenchHome(string slot, string root)
    {
        workbenchPointer = new HomeValidationScenePointer();
        home = HomeFeatureRuntime.BeginWithNativePointer(slot, root, null, workbenchPointer);
        home.TutorialAutoStartEnabled = false;
    }

    private static void FocusWorkbench()
    {
        Require(Workbench, "The production city owns the original DeskFurniture controller.");
        var point = home.NativeFurnitureInstance(EFurniture.Desk).transform.position;
        var cameraPosition = home.Scene.Position;
        cameraPosition.x = point.x; cameraPosition.y = point.y;
        home.Scene.Camera.transform.position = home.Scene.Clamp(cameraPosition);
        Physics.SyncTransforms();
    }

    private static void ClickWorkbenchPoint(Vector3 point)
    {
        var input = Field<object>(home, "nativeSceneInput");
        workbenchPointer.ClickWorldPoint(home.Scene.Camera, point,
            () => input.GetType().GetMethod("Tick").Invoke(input, null),
            () => input.GetType().GetMethod("LateTick").Invoke(input, null));
    }

    private static void ClickWorkbenchScene()
    {
        FocusWorkbench();
        var touch = Field<List<GameObject>>(Workbench, "mTouchList")
            .Where(go => go).Select(go => go.GetComponent<Collider>())
            .FirstOrDefault(collider => collider && collider.enabled && collider.gameObject.activeInHierarchy);
        Require(touch, "The current native workbench exposes its actual active scene collider.");
        var point = home.Scene.Camera.WorldToScreenPoint(touch.bounds.center);
        Require(point.z > 0 && point.x > 0 && point.x < Screen.width && point.y > 0 && point.y < Screen.height,
            "The workbench's original collider is inside the rendered portrait view.");
        ClickWorkbenchPoint(touch.bounds.center);
    }

    private static IEnumerator WaitWorkbenchState(FurnitureBase.EFurnitureState expected)
    {
        float end = Time.realtimeSinceStartup + 30;
        while ((!Workbench || Field<FurnitureBase.EFurnitureState>(Workbench, "mFurnitureState") != expected)
            && Time.realtimeSinceStartup < end) yield return null;
        Require(Workbench && Field<FurnitureBase.EFurnitureState>(Workbench, "mFurnitureState") == expected,
            "The original workbench state switcher reaches " + expected + ".");
        yield return null;
    }

    private static void SeedWorkbenchProgress(OfflineMainlineProgressSession profile, int level, bool map11)
    {
        var character = OfficialCharacterAssetCatalog.LoadDefault().Load();
        var result = profile.ApplyCharacterMutation(player => {
            player.Level = level; player.Experience = character.CumulativeLevelExperience[level];
            player.SubRank = level >= 30 ? 4 : level >= 20 ? 3 : level >= 10 ? 2 : 1; player.Rank = 1;
            player.CharacterProperties.TreasurePlaneRank = (int)Zjcs.Official.TreasureSlots.EnumExt.ToRank(
                (Zjcs.Official.TreasureSlots.SubRank)player.SubRank);
            player.UnlockedMapClassIds.RemoveAll(id => id == 11);
            if (map11) player.UnlockedMapClassIds.Add(11);
        });
        Require(result.IsApplied || result.Status == ProgressionResultStatus.Unchanged,
            "Seed only the isolated role's original progression dimensions: level " + level + ", map11=" + map11 + ".");
        // Publish fixture progress through the same city routine used after real
        // progression/reward commits; never set the furniture's visual state.
        if (home && ReferenceEquals(profile, home.Profile)) {
            typeof(HomeFeatureRuntime).GetMethod("ReloadContext", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(home, null);
            home.Hud.RefreshAll();
        }
    }

    private static IEnumerator CloseWorkbenchNativeWindow(GameObject root)
    {
        var close = root.GetComponentsInChildren<CloseWindowBtn>(false)
            .Select(item => item.GetComponent<Button>()).FirstOrDefault(button => button);
        Require(close, "The original furniture window supplies its authored close button.");
        yield return HomeValidationInput.WaitUntilClickable(close, Require);
        HomeValidationInput.ClickVisible(close, Require);
        float end = Time.realtimeSinceStartup + 30;
        while (root && Time.realtimeSinceStartup < end) yield return null;
        Require(!root, "The furniture window finishes its original hide animation and releases its mask.");
    }

    private static IEnumerator CheckWorkbenchUnlock(ProfileSlotCatalog profiles, string slot, string saveRoot,
        OfflineMainlineProgressSession profile, int ordinary)
    {
        // Verify the independent owned-treasure OR branch on another isolated
        // role, leaving the main role's complete progression chain intact.
        var creation = CharacterCreationOfflineService.OpenDefault(saveRoot);
        string ownedSlot = creation.CreateSlot(); var draft = creation.OpenDraft(ownedSlot); draft.name = "持宝解锁";
        Require(creation.TryCreateCharacter(ownedSlot, draft, out string error)
            && creation.TrySetInitialWeapon(ownedSlot, CharacterCreationOfflineService.SwordInitialWeaponType, out error),
            "Create the separate owned-treasure branch role: " + error);
        var owned = OfflineMainlineProgressSession.OpenCharacter(profiles, ownedSlot);
        SeedWorkbenchProgress(owned, 1, false);
        Require(owned.ApplyInventoryTransaction("workbench:owned-branch", next => {
            next.Player.Inventory.Add(new OfflineItemStack { ItemId = ordinary, Count = 1 });
            next.Player.CharacterProperties.Treasures.Add(new OfflineCharacterTreasure { ClassId = ordinary });
        }).IsApplied, "Give the branch role one real intact configured treasure.");
        OpenWorkbenchHome(ownedSlot, saveRoot); yield return new WaitForSeconds(.5f); FocusWorkbench();
        yield return WaitWorkbenchState(FurnitureBase.EFurnitureState.CanRepair);
        Require(home.Profile.Save.Player.Level == 1 && !home.Profile.Save.Player.UnlockedMapClassIds.Contains(11)
            && !Workbench.GetComponentInChildren<HomeNotice>(true).ShowNotice,
            "Owning a treasure unlocks repair independently of level thirty and the notice's map condition.");
        yield return Capture("10-workbench-owned-unlock");
        home.Close(); home = null; yield return null;

        SeedWorkbenchProgress(profile, 1, false);
        OpenWorkbenchHome(slot, saveRoot); yield return new WaitForSeconds(.5f); FocusWorkbench();
        yield return WaitWorkbenchState(FurnitureBase.EFurnitureState.Locked);
        ClickWorkbenchPoint(home.NativeFurnitureInstance(EFurniture.Desk).transform.position);
        yield return new WaitForSeconds(.3f);
        var lockedCollection = home.GetComponent<OfflineTreasureWindowView>();
        Require(!UnityEngine.Object.FindObjectOfType<FurnitureRepairDialog>() && (!lockedCollection || !lockedCollection.Window),
            "A pointer on the locked workbench opens neither repair nor the collection.");
        yield return Capture("11-workbench-locked");
        SeedWorkbenchProgress(home.Profile, 17, true);
        yield return WaitWorkbenchState(FurnitureBase.EFurnitureState.Locked);
        Require(!Workbench.GetComponentInChildren<HomeNotice>(true).ShowNotice,
            "An open map eleven at level seventeen does not show the level-eighteen notice.");
        SeedWorkbenchProgress(home.Profile, 18, false);
        yield return WaitWorkbenchState(FurnitureBase.EFurnitureState.Locked);
        Require(!Workbench.GetComponentInChildren<HomeNotice>(true).ShowNotice,
            "Level eighteen alone does not satisfy the original map-eleven notice condition.");
        SeedWorkbenchProgress(home.Profile, 18, true);
        yield return WaitWorkbenchState(FurnitureBase.EFurnitureState.RepairNotice);
        Require(Workbench.GetComponentInChildren<HomeNotice>(true).ShowNotice, "Both original notice conditions expose the native unlock banner.");
        ClickWorkbenchScene(); yield return new WaitForSeconds(.3f);
        Require(!UnityEngine.Object.FindObjectOfType<FurnitureRepairDialog>(), "The notice state still blocks repair interaction.");
        Require(UnityEngine.Object.FindObjectsOfType<TMPro.TMP_Text>().Any(text => text.text.Contains("达到30级"))
            || UnityEngine.Object.FindObjectsOfType<Text>().Any(text => text.text.Contains("达到30级")),
            "Clicking the notice shows the actual original level-thirty condition feedback.");
        yield return Capture("12-workbench-notice");
        SeedWorkbenchProgress(home.Profile, 29, true);
        yield return WaitWorkbenchState(FurnitureBase.EFurnitureState.RepairNotice);
        SeedWorkbenchProgress(home.Profile, 30, true);
        yield return WaitWorkbenchState(FurnitureBase.EFurnitureState.CanRepair);
        yield return HomeValidationInput.WaitForLevelUpAnimation(Require);
        var hiddenNotice = Workbench.GetComponentInChildren<HomeNotice>(true);
        Require(!hiddenNotice.gameObject.activeInHierarchy || !hiddenNotice.ShowNotice,
            "The actual repair qualification hides the native notice from the rendered hierarchy.");
        var definition = home.Rules.FurnitureOf((int)EFurniture.Desk);
        Require(string.IsNullOrEmpty(definition.repairStory) && definition.repairCost.Length == 0,
            "The fixed official workbench has free repair and no exclusive repair story.");
        ClickWorkbenchScene();
        float end = Time.realtimeSinceStartup + 30;
        FurnitureRepairDialog repair = null;
        while (Time.realtimeSinceStartup < end) {
            repair = UnityEngine.Object.FindObjectOfType<FurnitureRepairDialog>();
            if (repair && repair.GetComponent<WorldPopupWindow>().State == WorldPopupWindow.EState.Show) break;
            yield return null;
        }
        Require(repair && repair.Furniture == EFurniture.Desk && !home.IsFurnitureStoryRunning,
            "The real workbench collider opens its original repair dialog directly.");
        yield return Capture("13-workbench-repair");
        yield return HomeValidationInput.WaitUntilClickable(repair.RepairBtn, Require);
        HomeValidationInput.ClickVisible(repair.RepairBtn, Require);
        var effect = Field<GameObject>(Workbench, "mRepairEffect");
        Require(home.Session.OwnsFurniture((int)EFurniture.Desk) && effect && effect.activeInHierarchy,
            "The original repair button saves ownership and starts its authored scene animation.");
        Require(effect.GetComponentsInChildren<Renderer>(false).Any(renderer => renderer.enabled
            && renderer.sharedMaterials.Any(material => material && material.shader && material.shader.isSupported)),
            "The active native repair effect retains its actual renderers and supported original materials.");
        yield return Capture("14-workbench-repair-animation");
        FurnitureRepairedNotifyDialog notify = null; end = Time.realtimeSinceStartup + 30;
        while (Time.realtimeSinceStartup < end) {
            notify = UnityEngine.Object.FindObjectOfType<FurnitureRepairedNotifyDialog>();
            if (notify && notify.GetComponent<WorldPopupWindow>().State == WorldPopupWindow.EState.Show) break;
            yield return null;
        }
        Require(notify && notify.IconSlot.GetComponentsInChildren<Image>(false).Any(image => image.sprite),
            "Successful repair presents the original notification and real workbench icon.");
        yield return Capture("15-workbench-repaired-notify");
        yield return CloseWorkbenchNativeWindow(notify.gameObject);
        yield return WaitWorkbenchState(FurnitureBase.EFurnitureState.Functional);
        end = Time.realtimeSinceStartup + 30;
        while (effect && effect.activeInHierarchy && Time.realtimeSinceStartup < end) yield return null;
        Require(!effect || !effect.activeInHierarchy, "The full original repair effect completes before entering the workbench function.");
        yield return Capture("16-workbench-functional");
        CheckWorkbenchWeaponAttachments();
    }

    private static void CheckWorkbenchWeaponAttachments()
    {
        var renderer = UnityEngine.Object.FindObjectsOfType<ProfessionNativeSceneRenderer>()
            .SingleOrDefault(item => item.name == "HomePlayer");
        Require(renderer, "The real workbench city retains its formal player renderer.");
        var part = renderer.GetComponentsInChildren<AppearanceSkeletonPart>(true)
            .Single(item => item.gameObject.activeInHierarchy && item.SkinType == SkinType.pWeapon);
        var follower = part.mSkeletonFollower;
        int slot = renderer.State.Source.FindSlot(follower.SlotName);
        var point = Field<object>(follower, "mAttachment");
        var defaults = (ProfessionNativeSkin)renderer.State.Source.SkinCatalog.FindSkin("default");
        var selected = (ProfessionNativeSkin)renderer.State.Skin;
        var builtIn = selected.Entries.Concat(defaults.Entries).FirstOrDefault(entry => entry.Slot == slot
            && entry.Attachment is ProfessionNativeRenderAttachment);
        Require(point is ProfessionNativePointAttachment && builtIn != null && follower.Gos != null && follower.Gos.Length > 0,
            "Use the actual role's original point anchor, built-in weapon image and follower visibility targets: slot="
            + follower.SlotName + ", point=" + point?.GetType().Name + ", builtin=" + builtIn?.Key
            + ", targets=" + (follower.Gos == null ? -1 : follower.Gos.Length) + ".");
        var original = renderer.State.GetAttachment(slot);
        try {
            renderer.State.SetSlotAttachment(slot, point); renderer.LateUpdateMesh();
            Require(follower.Gos.All(go => go.activeSelf), "The completed point pose exposes its independent weapon in the same render update.");
            renderer.State.SetSlotAttachment(slot, null); renderer.LateUpdateMesh();
            Require(follower.Gos.All(go => !go.activeSelf), "An empty original weapon slot hides the independent model before native ordering.");
            renderer.State.SetSlotAttachment(slot, builtIn.Attachment); renderer.LateUpdateMesh();
            Require(follower.Gos.All(go => !go.activeSelf) && ReferenceEquals(renderer.State.GetAttachment(slot), builtIn.Attachment),
                "The original built-in weapon image renders while its independent model is hidden.");
            renderer.State.SetSlotAttachment(slot, point); renderer.LateUpdateMesh();
            Require(follower.Gos.All(go => go.activeSelf), "Returning to the source point restores the same independent weapon without re-renting it.");
        }
        finally { renderer.State.SetSlotAttachment(slot, original); renderer.LateUpdateMesh(); }
    }

    private static IEnumerator CheckWorkbenchColdEntry(ProfileSlotCatalog profiles, string slot, string saveRoot, int ordinary)
    {
        Require(!home, "Cold entry starts after the actual city and window family are released.");
        OpenWorkbenchHome(slot, saveRoot); yield return new WaitForSeconds(.5f);
        yield return WaitWorkbenchState(FurnitureBase.EFurnitureState.Functional);
        Require(home.Session.OwnsFurniture((int)EFurniture.Desk), "Cold city loading restores actual workbench ownership.");
        ClickWorkbenchScene(); yield return new WaitForSeconds(1.5f);
        var collection = home.GetComponent<OfflineTreasureWindowView>();
        Require(collection && collection.Window && collection.Window.State == WorldPopupWindow.EState.Show,
            "The restored workbench's actual collider opens the original collection again.");
        Require(home.Profile.Save.Player.CharacterProperties.Treasures.Any(item => item.ClassId == ordinary && item.Active && item.Star == 1),
            "The same restored city retains the activation and exact star upgrade from its workbench.");
        yield return Capture("23-workbench-cold-entry");
        collection.Close(); yield return new WaitForSeconds(1.2f);
        home.Close(); home = null; yield return null;
    }

    private static IEnumerator CheckWorkbenchDecoration(string slot, string saveRoot, int ordinary)
    {
        OpenWorkbenchHome(slot, saveRoot); yield return new WaitForSeconds(.5f);
        var skins = home.Rules.Data.furnitureSkins.Where(row => row.furnitureType == (int)EFurniture.Desk)
            .OrderBy(row => row.isDefault).ThenBy(row => row.skinItemId).ToArray();
        Require(skins.Length == 6, "Verify every original workbench decoration through its actual UI.");
        foreach (var skin in skins) {
            int id = skin.skinItemId;
            if (!skin.isDefault)
                Require(home.Profile.ApplyInventoryTransaction("workbench:owned-skin:" + id, save => {
                    if (!OfflineInventoryOperations.Grant(save.Player, id, 1, DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                        throw new InvalidOperationException("Cannot own isolated decoration: " + id);
                }).IsApplied, "Own the actual workbench decoration in isolated inventory: " + id);
            home.Hud.ShowHomeSkins(); yield return new WaitForSeconds(.5f);
            var panel = UnityEngine.Object.FindObjectOfType<Zjcs.Official.HomeDecorationUI.HomeSkinPanel>();
            Require(panel, "Production decoration entry opens the original panel: " + id);
            var tab = panel.GetComponentsInChildren<Zjcs.Official.HomeDecorationUI.HomeSkinFurnitureSubTabItem>(false)
                .Single(item => item.NameText.myKey == "Efurniture.Desk").ItemToggle;
            yield return HomeValidationInput.ScrollIntoView(tab, Require);
            yield return HomeValidationInput.WaitUntilClickable(tab, Require);
            HomeValidationInput.ClickVisible(tab, Require); yield return new WaitForSeconds(.5f);
            Require(tab.isOn, "The original furniture subtab selects the workbench: " + id);
            Button FindSkin() => panel.GetComponentsInChildren<Zjcs.Official.HomeDecorationUI.HomeSkinItem>(false)
                .FirstOrDefault(item => item.ItemInfo != null && item.ItemInfo.ItemInfo.ClassId == id)?.ItemIcon.Button;
            var list = panel.GetComponentInChildren<Zjcs.Official.HomeDecorationUI.HomeSkinFurnitureContent>().HomeSkinItemScrollRect;
            yield return HomeValidationInput.ScrollLoopIntoView(list, FindSkin, Require);
            HomeValidationInput.ClickVisible(FindSkin(), Require); yield return new WaitForSeconds(.5f);
            Require(home.Session.SkinOf(0, (int)EFurniture.Desk)?.SkinItemId == id,
                "The original decoration card commits the real workbench selection: " + id);
            yield return Capture("24-workbench-decoration-" + id);
            HomeValidationInput.ClickVisible(panel.CloseBtn, Require);
            float end = Time.realtimeSinceStartup + 120;
            while (panel && Time.realtimeSinceStartup < end) yield return null;
            Require(!panel && !home.Hud.AnyModalOpen, "Original decoration hide restores camera and scene ownership: " + id);
            yield return WaitWorkbenchState(FurnitureBase.EFurnitureState.Functional);
            var live = home.NativeFurnitureInstance(EFurniture.Desk);
            string model = live.name;
            Require(model == skin.prefabName + "(Clone)", "Decoration mounts its exact official prefab: " + id);
            Require(live.transform.parent.name == "DeskSlot" && live.GetComponentsInChildren<Component>(true).All(item => item),
                "The selected original workbench has its complete components in the real DeskSlot: " + id);
            Require(live.GetComponentsInChildren<Renderer>(true).Any(item => item.sharedMaterials.Any(material => material)),
                "The selected workbench binds real original materials: " + id);
            ClickWorkbenchScene(); yield return new WaitForSeconds(1.2f);
            var collection = home.GetComponent<OfflineTreasureWindowView>();
            Require(collection && collection.Window && collection.Window.State == WorldPopupWindow.EState.Show,
                "The decorated workbench collider opens its original collection: " + id);
            yield return CloseWorkbenchNativeWindow(collection.Window.gameObject);
            yield return Capture("25-workbench-selected-" + id);
            home.Close(); home = null; yield return null;
            OpenWorkbenchHome(slot, saveRoot); yield return new WaitForSeconds(.5f);
            yield return WaitWorkbenchState(FurnitureBase.EFurnitureState.Functional);
            Require(home.Session.SkinOf(0, (int)EFurniture.Desk)?.SkinItemId == id
                && home.NativeFurnitureInstance(EFurniture.Desk).name == model,
                "Cold city loading restores the decoration and its actual original prefab: " + id);
            ClickWorkbenchScene(); yield return new WaitForSeconds(1.2f);
            collection = home.GetComponent<OfflineTreasureWindowView>();
            Require(collection && collection.Window && collection.Window.State == WorldPopupWindow.EState.Show
                && home.Profile.Save.Player.CharacterProperties.Treasures.Any(item => item.ClassId == ordinary && item.Active && item.Star == 1),
                "Cold decorated workbench opens the original collection with the trained treasure: " + id);
            yield return Capture("26-workbench-restored-" + id);
            yield return CloseWorkbenchNativeWindow(collection.Window.gameObject);
            Require(errors == 0, "Decoration, real scene interaction and cold restoration have no Unity errors: " + id);
        }
        home.Close(); home = null; yield return null;
    }

}
