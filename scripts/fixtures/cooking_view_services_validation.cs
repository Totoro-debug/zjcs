using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Cooking;
using Zjcs.Offline.CookingUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.CookingUI;
using Zjcs.Official.ItemMergeUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.ItemDetailUI;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;

public static class CookingViewServicesValidation
{
    public static void Check(OfflineCookingAssets assets, OfficialCookingCatalog cooking, Action<bool, string> require, string work)
    {
        string saveRoot = Path.Combine(work, "isolated-saves");
        var creation = CharacterCreationOfflineService.OpenDefault(saveRoot);
        string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot); draft.name = "原生料理服务";
        require(creation.TryCreateCharacter(slot, draft, out string error)
            && creation.TrySetInitialWeapon(slot, CharacterCreationOfflineService.SwordInitialWeaponType, out error),
            "Create the isolated actual cooking role: " + error);
        var profiles = new ProfileSlotCatalog(saveRoot);
        var profile = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
        int changed = 0;
        using var player = new OfflineCookingPlayerView(profile, cooking, assets, () => 1000d,
            id => false, location => false, () => changed++);
        var formulas = cooking.Recipes.Where(recipe => recipe.formulaItemId > 0).ToArray();
        var originalComparer = new ItemMergeViewComparer(info => (ItemType)assets.Item(info.ClassId).ItemType,
            info => assets.Item(info.ClassId).Rank, assets.Data.PlayerExpItemId);
        var staging = new GameObject("Inactive native cooking service test", typeof(RectTransform)); staging.SetActive(false);
        try {
            using var icons = new OfflineNativeMaterialIcons(assets.IconConfig, assets.Item,
                info => assets.Item(info.ClassId).ItemType, assets.TypePrefab, assets.IdPrefab, staging.transform,
                (prefab, parent, reset, active) => UnityEngine.Object.Instantiate(prefab, parent, false), assets.LightRed);
            var order = new List<string>(); var responses = new Queue<Action>();
            var awards = new ProfessionAwardManager<object>(_ => throw new InvalidOperationException("Presentation cannot grant cooking inventory."), _ => 0);
            var context = new OfflineCookingViewContext {
                Icons = icons, Awards = awards,
                ShowAward = (reward, title) => { require(title == "ui_cooking_make_success", "Retain the original cooking award title key."); order.Add("award"); },
                DispatchResponse = response => responses.Enqueue(response), Failed = result => order.Add("failed"),
                SetDescription = (text, id) => throw new InvalidOperationException("The native window owns descriptions."),
                PopupFormula = (info, owner, amount, initialized) => throw new InvalidOperationException("The native detail owner is tested separately."),
                ShowFormulaUse = (root, show) => throw new InvalidOperationException("The native detail owner is tested separately."),
                CanGet = (id, owner) => false, Compact = count => count,
                Broadcast = (key, args) => throw new InvalidOperationException("Unexpected broadcast during service validation.")
            };
            using (var services = new OfflineCookingViewServices(player, cooking, assets, context)) {
                foreach (var left in formulas) foreach (var right in formulas) {
                    var x = player.GetItemData(left.formulaItemId); var y = player.GetItemData(right.formulaItemId);
                    require(services.CompareFormulaItems(x, y) == originalComparer.DefaultComparer(x.Info, y.Info),
                        "CookingPanel uses the original default record sort for every formula pair.");
                }
                var unlocked = new List<ICookingViewRecipe>(); player.GetUnlockedCooking(player, ref unlocked);
                require(unlocked.Select(recipe => recipe.Id).SequenceEqual(cooking.Recipes.Where(player.Operations.IsUnlocked).Select(recipe => recipe.id)),
                    "The actual role's native catalog preserves the original unlocked scan order.");
                foreach (var recipe in cooking.Recipes) {
                    var row = player.Get(recipe.id);
                    require(row.IsLimit(player) == !player.Operations.IsUnlocked(recipe)
                        && row.CalcCanMakeCount(player) == player.Operations.MaxBatch(recipe), "Native recipe queries share actual role qualifications and inventory.");
                    require(row.Materials.Keys.SequenceEqual(recipe.materials.Select(material => material.itemId)), "Native materials retain source iteration order.");
                }
                require(profile.ApplyInventoryTransaction("native-cooking:formula-sort", save => {
                    foreach (var row in formulas)
                        if (!OfflineInventoryOperations.Grant(save.Player, row.formulaItemId, 1, DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                            throw new InvalidOperationException("Cannot fund the original formula list.");
                }).IsApplied, "Fund the complete original formula list through one actual inventory transaction.");
                player.Synchronize();
                var formulaOrder = player.FindItemsByItemType(ItemType.CookingFormula).Where(item => cooking.TryGetFormulaRecipe(item.Id, out var row)
                    && !player.Operations.IsUnlocked(row)).ToList();
                formulaOrder.Sort(services.CompareFormulaItems);
                require(player.Operations.GetVisibleEntries(1000f).Where(entry => entry.Kind == CookingEntryKind.Formula)
                    .Select(entry => entry.ItemId).SequenceEqual(formulaOrder.Select(item => item.Id)),
                    "The existing cooking entry and original native controller agree on the complete default formula order.");
                var formula = formulas.First(recipe => !player.Operations.IsUnlocked(recipe));
                require(profile.ApplyInventoryTransaction("native-cooking:formula", save => {
                    save.Player.Inventory.RemoveAll(item => item.ItemId == formula.formulaItemId);
                    if (!OfflineInventoryOperations.Grant(save.Player, formula.formulaItemId, 2, DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                        throw new InvalidOperationException("Cannot fund the actual formula.");
                }).IsApplied, "Fund the actual formula item through the role transaction.");
                player.Synchronize();
                require(player.LearnFormula(formula.formulaItemId).IsApplied && player.GetItemAmount(formula.formulaItemId) == 1
                    && !player.Get(formula.id).IsLimit(player) && player.NewMarks.IsNew(formula.id) && changed == 1,
                    "Learning consumes one actual formula, unlocks its recipe and publishes the original transient new mark.");
                string saved = JsonUtility.ToJson(profile.Save);
                require(!player.LearnFormula(formula.formulaItemId).IsApplied && JsonUtility.ToJson(profile.Save) == saved && changed == 1,
                    "Relearning neither consumes another formula nor republishes the new mark.");
                var craftRecipe = cooking.Recipes.First(row => row.conditionType == "NoneCondition" && row.materials.Count > 0);
                require(profile.ApplyInventoryTransaction("native-cooking:materials", save => {
                    save.Player.Inventory.RemoveAll(item => item.ItemId == craftRecipe.id || craftRecipe.materials.Any(material => material.itemId == item.ItemId));
                    foreach (var material in craftRecipe.materials)
                        if (!OfflineInventoryOperations.Grant(save.Player, material.itemId, material.count * 4, DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                            throw new InvalidOperationException("Cannot fund the actual cooking craftRecipe.");
                }).IsApplied, "Fund four batches using only the original craftRecipe costs.");
                player.Synchronize();
                player.OnItemCountUpdate += (item, before, source) => { if (source is OfflineCookingReward) order.Add("item:" + item.Id); };
                services.RegisterRewardHandler(message => {
                    if (!services.IsCookingReward(message)) return false;
                    services.ShowAward(message, "ui_cooking_make_success"); return true;
                });
                services.Cook(craftRecipe.id, 3, () => order.Add("complete"));
                var expected = craftRecipe.materials.Select(material => "item:" + material.itemId).Concat(new[] { "item:" + craftRecipe.id, "award" }).ToArray();
                require(order.SequenceEqual(expected) && responses.Count == 1 && profile.InventoryCount(craftRecipe.id) == craftRecipe.count * 3L,
                    "A native cooking request commits once, notifies materials and output in source order, then routes the committed award before asynchronous completion.");
                responses.Dequeue()(); require(order.Last() == "complete", "Original request completion runs after reward dispatch.");
                foreach (var material in craftRecipe.materials) require(profile.InventoryCount(material.itemId) == material.count, "Crafting debits exactly the selected original material costs.");
                require(JsonUtility.ToJson(OfflineMainlineProgressSession.OpenCharacter(profiles, slot).Save) == JsonUtility.ToJson(profile.Save),
                    "A separate cold role reload retains the formula learning, costs and output.");
                order.Clear(); saved = JsonUtility.ToJson(profile.Save);
                services.Cook(craftRecipe.id, 2, () => order.Add("complete")); responses.Dequeue()();
                require(order.SequenceEqual(new[] { "failed", "complete" }) && JsonUtility.ToJson(profile.Save) == saved,
                    "Insufficient materials report failure and complete the request without an award or partial save.");
            }
            using (var reopened = new OfflineCookingViewServices(player, cooking, assets, context)) {
                int learned = formulas.First(recipe => player.NewMarks.IsNew(recipe.id)).id;
                require(player.NewMarks.IsNew(learned) && awards.GetPlayerAwardMsgListByMatch(_ => true).Count == 0,
                    "Reopening page services preserves role-owned new marks and does not replay an already handled reward.");
                player.NewMarks.RemoveNewMark(learned); require(changed == 2 && !player.NewMarks.IsNew(learned), "Original new-mark removal publishes exactly one role notification.");
            }
            CheckFormulaUse(assets, cooking, require, profiles, slot, profile, player, formulas, awards);
        }
        finally { UnityEngine.Object.DestroyImmediate(staging); }
    }

    static void CheckFormulaUse(OfflineCookingAssets assets, OfficialCookingCatalog cooking, Action<bool,string> require,
        ProfileSlotCatalog profiles, string slot, OfflineMainlineProgressSession profile, OfflineCookingPlayerView player,
        OfficialCookingRecipe[] formulas, ProfessionAwardManager<object> awards)
    {
        var recipe=formulas.First(row=>!player.Operations.IsUnlocked(row));
        int id=recipe.formulaItemId;
        require(profile.ApplyInventoryTransaction("formula-use:fund", save=> {
            save.Player.Inventory.RemoveAll(row=>row.ItemId==id);
            if(!OfflineInventoryOperations.Grant(save.Player,id,3,DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                throw new InvalidOperationException("Cannot fund the actual native formula use.");
        }).IsApplied,"Fund actual native formula use through the role transaction.");
        player.Synchronize();
        var calls=new List<string>();var responses=new Queue<Action>();
        var service=new OfflineCookingFormulaUseServices(player,cooking,assets,new OfflineCookingFormulaUseContext {
            Awards=awards,DispatchResponse=action=>responses.Enqueue(action),Failed=result=>calls.Add("failed:"+result.Status),
            ItemName=item=>"name:"+item,
            Broadcast=(key,args)=>calls.Add(key+":"+args.Single()),
            ItemNotEnough=item=>calls.Add("not-enough:"+item),CloseParent=root=>calls.Add("close"),
            MergeAndShowAward=(award,owner)=>calls.Add("award")
        });
        foreach(var formula in formulas) {
            var source=cooking.Items.Single(item=>item.id==formula.formulaItemId);
            require(service.CanUseInBatches(source.id)==source.canUseInBatches && service.CanOverlap(source.id)==assets.Item(source.id).CanOverlap,
                "Native formula use reads the original item flags.");
            require(service.IsCanUse(source.id,1) && service.UseButtonText(source.id)==null,
                "Formula effect retains its original default qualification and button text.");
        }
        require(service.ItemBatchUseMinCount==cooking.Data.minBatchUseCount && service.ItemBatchUseMaxCount==cooking.Data.maxBatchUseCount,
            "Native formula use shares original batch boundaries.");
        string saved=JsonUtility.ToJson(profile.Save);
        service.UseItem(id,0,null,_=>calls.Add("unexpected"));
        require(calls.SequenceEqual(new[]{"failed:InvalidAmount"}) && responses.Count==0 && JsonUtility.ToJson(profile.Save)==saved,
            "Invalid native use count cannot commit or report success.");
        calls.Clear();
        Action<IProfessionItemData,long,object> observer=(item,before,source)=> {
            if(item.Id!=id)return;
            require(before==3 && item.Count==2 && profile.InventoryCount(id)==2,
                "Formula count notification carries exact committed before/after amounts.");
            var cold=OfflineMainlineProgressSession.OpenCharacter(profiles,slot);
            require(new OfflineCookingService(cold,cooking).IsUnlocked(recipe) && cold.InventoryCount(id)==2,
                "Formula notification observes the complete disk commit.");
            calls.Add("count");
        };
        player.OnItemCountUpdate+=observer;
        try { service.UseItem(id,1,null,count=> {require(count==1,"Original formula success forwards the requested UI count.");calls.Add("callback");}); }
        finally {player.OnItemCountUpdate-=observer;}
        require(calls.SequenceEqual(new[]{"count"}) && responses.Count==1 && player.NewMarks.IsNew(recipe.id),
            "Actual formula consumption and role new mark precede async success feedback.");
        responses.Dequeue()();
        require(calls.SequenceEqual(new[]{"count","callback","ui_cooking_use_formula:name:"+recipe.id}),
            "Original formula callback precedes the localized learned-cooking broadcast.");
        calls.Clear();saved=JsonUtility.ToJson(profile.Save);
        service.UseItem(id,1,null,_=>calls.Add("unexpected"));
        require(calls.SequenceEqual(new[]{"failed:Locked"}) && responses.Count==0 && JsonUtility.ToJson(profile.Save)==saved,
            "Relearning through original content services neither consumes nor broadcasts success.");
        int handled=0;var award=new Award();
        var registration=service.RegisterAwardHandler(value=>{handled++;return true;});
        awards.ShowAward(award);require(handled==1,"Native use registers with the real shared award manager.");
        registration.Dispose();registration.Dispose();awards.ShowAward(award);
        require(handled==1 && awards.GetPlayerAwardMsgListByMatch(value=>ReferenceEquals(value,award)).Count==1,
            "Closing native use removes its award listener exactly once.");
        bool rejected=false;
        try {service.IsCanUse(recipe.id,1);}catch(ArgumentException){rejected=true;}
        require(rejected,"A formula-specific service cannot silently accept cooking or ordinary items.");
    }
    sealed class Award : IItemUseAward {public bool IsOpenChest=>true;}
}
