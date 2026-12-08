using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Spine.Unity;
using UnityEngine;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Presentation.Home;
using Zjcs.Validation.HomeCommon;
using Zjcs.Official.HomeRandomRewardItems;
using Object = UnityEngine.Object;

public static partial class HomePickupRuntimeValidation
{
    private static void ClickScenePoint(NativePointer pointer, Vector3 point)
    {
        var legacy = Field<object>(home, "input");
        var flags = BindingFlags.Instance | BindingFlags.NonPublic;
        var screen = (Vector2)home.Scene.Camera.WorldToScreenPoint(point);
        legacy.GetType().GetMethod("PointerDown", flags).Invoke(legacy, new object[] { screen, false });
        pointer.ClickWorldPoint(home, point);
        legacy.GetType().GetMethod("PointerUp", flags).Invoke(legacy, new object[] { screen, false });
    }

    private static IEnumerator RunPickupChecks()
    {
        string saveRoot = Path.Combine(Work, "isolated-saves");
        var creation = CharacterCreationOfflineService.OpenDefault(saveRoot);
        string slot = creation.CreateSlot();
        var draft = creation.OpenDraft(slot); draft.name = "拾取测试";
        Require(creation.TryCreateCharacter(slot, draft, out string error), "Create isolated pickup profile: " + error);
        Require(creation.TrySetInitialWeapon(slot, CharacterCreationOfflineService.SwordInitialWeaponType, out error),
            "Set original initial weapon: " + error);
        var pointer = new NativePointer();
        home = OpenHome(slot, saveRoot, pointer);
        yield return WaitFrames(6);
        long future = DateTimeOffset.UtcNow.ToUnixTimeSeconds() + 7 * 86400;
        home.Session.AdvanceTo(future);
        Field<HomeRewardView>(home, "rewards").Refresh();
        HomeRandomReward Owner() => home.Scene.Root.GetComponentInChildren<HomeRandomReward>(true);
        Dictionary<int, HomeRandomRewardItem> Models() => Field<Dictionary<int, HomeRandomRewardItem>>(Owner(), "mItemsDic");
        var entering = Models().Values.OfType<HomeRandomAnimalRewardItem>().ToArray();
        Require(entering.Length > 0 && entering.All(item => Field<SkeletonAnimation>(item, "mAnimation").AnimationState.GetCurrent(0).Animation.Name == Field<string>(item, "mAppear")),
            "Actual committed cycles start the original animal entry animations");
        yield return new WaitForSeconds(entering.Max(item => Field<SkeletonAnimation>(item, "mAnimation").AnimationState.GetCurrent(0).Animation.Duration) + .2f);
        Require(entering.All(item => Field<SkeletonAnimation>(item, "mAnimation").AnimationState.GetCurrent(0).Animation.Name == Field<string>(item, "mLoop")),
            "All generated animals reach the original loops after their authored entry durations");
        yield return WaitFrames(6);
        Require(Owner() && Owner().Slots.Count == 29, "Formal Home mounts the exact original 29-slot pickup subtree");
        Require(Models().Count == home.Session.RandomRewards.Count(row => row.ItemId > 0),
            "Every actually saved reward mounts its native controller in formal Home");
        Require(Models().Values.Any(item => item is HomeRandomAnimalRewardItem)
            && Models().Values.Any(item => item is HomeRandomClutterRewardItem), "Formal Home displays both original animals and leaves");
        var originalSlots = Models().Keys.OrderBy(id => id).ToArray();
        foreach (int previewId in new[] { 4501, 4502, 4901, 4902, 4219, 4228, 4240, 4250, 4263 })
        {
            string saved = JsonUtility.ToJson(home.Session.Save);
            home.Hud.ShowHomeSkins(previewItemId: previewId);
            yield return WaitFrames(18);
            var panel = Object.FindObjectOfType<Zjcs.Official.HomeDecorationUI.HomeSkinPanel>();
            Require(panel, "Original decoration preview opens for pickup dependency " + previewId);
            yield return WaitFrames(5);
            Require(Owner() && Owner().Slots.Count == 29 && Models().Keys.OrderBy(id => id).SequenceEqual(originalSlots),
                "Ground, weather or fruit-tree preview retains exactly the saved native pickup slots: " + previewId);
            var blocked = Models().Values.First();
            var blockedCollider = blocked.TouchObjects.Select(go => go.GetComponent<Collider>()).First(c => c && c.enabled);
            ClickScenePoint(pointer, blockedCollider.bounds.center);
            Require(JsonUtility.ToJson(home.Session.Save) == saved,
                "The actual original decoration window blocks scene pickup and does not change the save: " + previewId);
            yield return Capture("pickup-preview-" + previewId + ".png");
            HomeValidationInput.ClickVisible(panel.CloseBtn, Require);
            yield return WaitFrames(12);
            Require(!home.Hud.AnyModalOpen && Models().Keys.OrderBy(id => id).SequenceEqual(originalSlots),
                "Closing original preview restores native pickup ownership and releases the modal: " + previewId);
        }
        foreach (bool animal in new[] { true, false })
        {
            // Preserve the original first-hit physics policy when authored touch
            // areas overlap. Select a target whose actual collider is in front.
            Physics.SyncTransforms();
            var pair = Models().OrderByDescending(value => value.Value.TouchObjects
                .Select(go => go.GetComponent<Collider>()).Any(c => c && home.Scene.HitTest(c.bounds.center) >= 0))
                .First(value => (value.Value is HomeRandomAnimalRewardItem) == animal
                && value.Value.TouchObjects.Select(go => go.GetComponent<Collider>()).Any(c => c && c.enabled
                    && Physics.Raycast(home.Scene.Camera.ScreenPointToRay(home.Scene.Camera.WorldToScreenPoint(c.bounds.center)), out var hit, 1000f)
                    && hit.collider == c));
            var collider = pair.Value.TouchObjects.Select(go => go.GetComponent<Collider>()).First(c => c && c.enabled);
            Vector3 clickPoint = collider.bounds.center;
            home.Scene.Camera.transform.position = home.Scene.Clamp(new Vector3(collider.bounds.center.x, collider.bounds.center.y, home.Scene.Camera.transform.position.z));
            yield return WaitFrames(2);
            // Resolve the actual first hit again after camera movement. Original
            // colliders can overlap at equal depth; the hit object owns the claim.
            Physics.SyncTransforms();
            Require(Physics.Raycast(home.Scene.Camera.ScreenPointToRay(home.Scene.Camera.WorldToScreenPoint(clickPoint)), out var actualHit, 1000f),
                "Focused pickup point has an actual physics hit");
            var item = actualHit.collider.GetComponentInParent<HomeRandomRewardItem>();
            Require(item && (item is HomeRandomAnimalRewardItem) == animal, "The actual first hit belongs to the requested native pickup kind");
            int index = Models().Single(value => value.Value == item).Key;
            var reward = home.Session.RandomRewards.Single(row => row.Slot == index);
            int itemId = reward.ItemId; long amount = reward.Count;
            long before = home.Profile.InventoryCount(itemId);
            Require(item.GetComponentsInChildren<Renderer>().Any(renderer => renderer.enabled && renderer.bounds.size.sqrMagnitude > 0),
                "Actual native reward has live renderer geometry: " + itemId);
            yield return Capture(animal ? "pickup-animal-before.png" : "pickup-leaf-before.png");
            int clicks = 0;
            int furnitureClicks = 0;
            home.FurnitureClickedForTutorial += _ => furnitureClicks++;
            item.OnClickAction.AddListener(() => clicks++);
            string parent = Path.GetDirectoryName(Field<string>(home.Session, "savePath"));
            string held = Path.Combine(Work, "held-home-profile");
            Directory.Move(parent, held);
            File.WriteAllText(parent, "Owned pickup write-failure fixture");
            try
            {
                ClickScenePoint(pointer, clickPoint);
                Require(clicks == 1 && home.Session.RandomRewards.Single(row => row.Slot == index).ItemId == itemId
                    && home.Profile.InventoryCount(itemId) == before && Models().ContainsKey(index)
                    && !Field<bool>(item, "mIsGetAward"),
                    "A real failed scene claim preserves the saved reward, model and unlocked retry: " + itemId);
            }
            finally { File.Delete(parent); Directory.Move(held, parent); }
            ClickScenePoint(pointer, clickPoint);
            yield return WaitFrames(2);
            Require(furnitureClicks == 0 && !home.Hud.AnyModalOpen,
                "A real native pickup hit cannot also dispatch the legacy furniture path: " + itemId);
            Require(clicks == 2 && home.Session.RandomRewards.Single(row => row.Slot == index).ItemId == 0
                && home.Profile.InventoryCount(itemId) == before + amount,
                "Real scene raycast commits the original reward and transfers its exact quantity: " + itemId
                + "; clicks=" + clicks + "; slot=" + home.Session.RandomRewards.Single(row => row.Slot == index).ItemId
                + "; inventory=" + home.Profile.InventoryCount(itemId) + "; expected=" + (before + amount));
            Require(!Models().ContainsKey(index), "The original host removes its claimed slot before inventory notification");
            if (animal && item)
            {
                var animation = Field<SkeletonAnimation>(item, "mAnimation");
                Require(animation.AnimationState.GetCurrent(0).Animation.Name == Field<string>(item, "mDisappear"),
                    "Native animal plays its authored disappearance after the real claim");
                ClickScenePoint(pointer, clickPoint);
                Require(home.Profile.InventoryCount(itemId) == before + amount, "Repeated native hit during disappearance cannot grant twice");
                yield return new WaitForSeconds(animation.AnimationState.GetCurrent(0).Animation.Duration + .2f);
            }
            yield return WaitFrames(3);
            Require(!item, "Native claim releases the actual rendered pickup object");
            var cold = OfflineMainlineProgressSession.OpenCharacter(new ProfileSlotCatalog(saveRoot), slot);
            Require(cold.InventoryCount(itemId) == before + amount, "Reward inventory survives an independent profile cold read");
        }
        var pending = home.Session.RandomRewards.Where(row => row.ItemId > 0).Select(row => row.Slot).OrderBy(id => id).ToArray();
        home.Close(); home = null; yield return WaitFrames(6);
        home = OpenHome(slot, saveRoot, pointer); yield return WaitFrames(6);
        Require(Models().Keys.OrderBy(id => id).SequenceEqual(pending), "Cold Home restoration preserves unclaimed slots and cannot restore claimed rewards");
        yield return Capture("pickup-cold-home.png");
        home.Close(); home = null; yield return WaitFrames(6);
    }
}
