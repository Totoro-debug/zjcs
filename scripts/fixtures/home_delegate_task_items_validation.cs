using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.HomeTaskUI;
using TaskUI = Zjcs.Official.HomeTaskUI;

// Native item resources and pointer dispatch; the grid is an isolated test host.
public sealed partial class HomeCurrencyWindowsNativeRunner
{
    OfflineHomeTaskItemAssets delegateItemAssets;
    Zjcs.Offline.HomeHudUI.OfflineHomeMainlineTaskData legacyTaskItemData;
    long delegateExpectedRequiredCount;
    IEnumerator CheckDelegateTaskItems()
    {
        var audio = JObject.Parse(UnityEditor.AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/HomeDelegateTaskDetailRuntimeValidation/task-window-fixture.json").text);
        legacyTaskItemData = Zjcs.Offline.HomeHudUI.OfflineHomeMainlineTaskData.LoadDefault();
        int legacySubscribers = subscribers, legacyDetails = details;
        var legacyImages = Resources.Load<Zjcs.Offline.ProfessionUI.OfflineProfessionImageCatalog>("Home/OfflineHomeTaskRewardImages");
        using (var legacy = new OfflineHomeTaskRewardIcons(canvas.transform, this, fonts, Post,
            tasks: legacyTaskItemData, assets: assets, sound: new TaskWindowSound(this, audio)))
        {
            foreach (int id in new[] { 1, 2, 50, 110, 120, 41300, 42200 }) {
                var icon = (OfflineHomeTaskRewardIcon)legacy.GetIcon(id, canvas.transform);
                icon.GetComponent<RectTransform>().anchoredPosition = Vector2.zero;
                icon.Native.SetCount(25).SetClickPopupInfoDialog();
                Require(icon.Native.IconSprite == legacyImages.Entries.Single(entry => entry.Path == "Assets/Image/" + (string)legacyTaskItemData.CopyItemRow(id)["RawIcon"]).Asset,
                    "shared pool preserves the explicitly selected historical mainline image: " + id);
                yield return null; Click(icon.Native.Button); legacy.RecycleIcon(icon);
            }
        }
        legacyTaskItemData = null;
        Require(subscribers == legacySubscribers && details == legacyDetails + 7, "all seven mainline icons retain original pointer dispatch and release");
        delegateItemAssets = OfflineHomeTaskItemAssets.LoadDefault();
        var rows = JObject.Parse(delegateItemAssets.Data.text)["items"].ToDictionary(row => (int)row["ClassId"]);
        Require(rows.Count == 265, "full current delegate target/reward item closure");
        int beforeSubscriptions = subscribers, beforeDetails = details;
        using var pool = new OfflineHomeTaskRewardIcons(canvas.transform, this, fonts, Post, assets: assets,
            itemAssets: delegateItemAssets, sound: new TaskWindowSound(this, audio));
        var samples = new List<TaskUI.ItemIcon>();
        var identities = new HashSet<int>();
        int pieces = 0;
        foreach (int id in delegateItemAssets.ItemIds.OrderBy(id => id))
        {
            var icon = (OfflineHomeTaskRewardIcon)pool.GetIcon(id, canvas.transform);
            identities.Add(icon.GetInstanceID());
            icon.GetComponent<RectTransform>().anchoredPosition = Vector2.zero;
            icon.Native.SetCount(123).SetClickPopupInfoDialog();
            delegateExpectedRequiredCount = 0;
            var expected = delegateItemAssets.Images.Entries.Single(entry => entry.Path == "Assets/Image/" + (string)rows[id]["RawIcon"]
                || entry.Path == "Assets/Image/" + (string)rows[id]["RawIcon"] + ".png").Asset;
            Require(icon.myInfo.ClassId == id && icon.Native.IconSprite == expected && icon.Native.IconSprite.texture
                && icon.Native.IconSprite.vertices.Length > 0 && icon.Native.IconSprite.triangles.Length > 0,
                "actual delegate item info, texture and original sprite mesh: " + id);
            var piece = icon.Native as ItemIconItemPiece;
            Require((piece != null) == ((int)rows[id]["ItemType"] == 334), "original manager chooses the actual piece/default prefab: " + id);
            if (piece)
            {
                pieces++;
                int required = delegateItemAssets.PieceMergeCount(id).Value;
                delegateExpectedRequiredCount = required;
                counts[id] = required - 1;
                piece.ShowProgress();
                var progress = Field<WorldItemProgress>(piece, "mProgress");
                Require(progress.mLeftCountText.Text == (required - 1).ToString() && progress.mRightCountText.Text == required.ToString()
                    && !piece.Services.CanMergeItemPiece(id), "native piece progress and merge hint read the actual supplied quantity");
                counts[id] = required;
                changed?.Invoke(new ItemData(id, delegateItemAssets.Item(id), required), required - 1, null);
                Require(progress.mLeftCountText.Text == required.ToString() && piece.Services.CanMergeItemPiece(id),
                    "original piece inventory callback refreshes its own progress and merge readiness");
            }
            yield return null;
            Click(icon.Native.Button);
            pool.RecycleIcon(icon);
            Require(subscribers == beforeSubscriptions, "returning current native item releases inventory observers: " + id);
        }
        Require(details == beforeDetails + rows.Count && pieces > 0 && identities.Count <= 2,
            "all current native item pointers route once and both original prefab pools reuse their objects");
        foreach (int id in delegateItemAssets.ItemIds.OrderBy(id => id))
        {
            var icon = (OfflineHomeTaskRewardIcon)pool.GetIcon(id, canvas.transform);
            int index = samples.Count;
            var rect = icon.GetComponent<RectTransform>();
            rect.anchoredPosition = new Vector2(-450 + index % 10 * 100, 850 - index / 10 * 65);
            rect.localScale = Vector3.one * .45f;
            icon.Native.SetCount(id);
            samples.Add(icon);
        }
        yield return null;
        CaptureDelegateDetail("home-delegate-native-items.png");
        foreach (var icon in samples) pool.RecycleIcon(icon);
        pool.Dispose(); delegateItemAssets = null;
        yield return null;
        Require(subscribers == beforeSubscriptions, "current native item owner releases both pools and subscriptions");
    }
    void CheckEmptyPieceSoundSwitch(ProfessionItemSoundSwitch value, GameObject emitter)
    {
        Require(delegateItemAssets && emitter && value != null && value.idInternal == 0
            && (value.valueGuidInternal == null || value.valueGuidInternal.Length == 0) && !value.WwiseObjectReference,
            "the selected original piece frame has an empty Wwise switch; no replacement switch is installed");
    }
}
