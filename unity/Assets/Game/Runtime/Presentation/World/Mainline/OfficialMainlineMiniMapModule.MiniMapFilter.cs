using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.State;
using Zjcs.Official.World.Map13MiniMap;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private sealed partial class OfficialMainlineMiniMapModule
        {
            private readonly Dictionary<string, bool> miniMapFilters = new Dictionary<string, bool>();
            private readonly Dictionary<string, GameObject> miniMapFilterItems = new Dictionary<string, GameObject>();
            private GameObject miniMapFilterEntry, miniMapFilterDropdown;
            private OfficialMap11UiComponentFields miniMapFilterFields;
            private MainlineMiniMapFilterPersistentState miniMapFilterState;

            private Transform FullMiniMapObject(string path) => path == "/MiniMapFullScreenPanel" ? fullMiniMapPanel.transform
                : fullMiniMapPanel.transform.Find(path.Substring("/MiniMapFullScreenPanel/".Length));

            // MiniMapMarkUIFilter.OnEnable / RefreshEntryItems / RefreshFilterItems.
            private void InitializeMiniMapFilter()
            {
                miniMapFilterFields = miniMapUiData.components.Single(value => value.panel == "MiniMapFullScreenPanel"
                    && value.type == "MiniMapMarkUIFilter").fields;
                miniMapFilterEntry = FullMiniMapObject(miniMapFilterFields.mEntry).gameObject;
                miniMapFilterDropdown = FullMiniMapObject(miniMapFilterFields.mFilter).gameObject;
                miniMapFilterItems.Clear();
                EnsureMiniMapFilterState();
                var assets = Resources.Load<OfficialMap11UiAssets>(host.NativeUiResource("DynamicItems"));
                foreach (var mark in miniMapUiData.minimapMarks)
                {
                    if (mark.showOnEntry)
                    {
                        var entry = new OfficialMap11WitchWindow("MarkUIFilterEntryItem",
                            FullMiniMapObject(miniMapFilterFields.mEntryContent), miniMapUiData, host.MapProfile.NativeUiRoot);
                        var fields = entry.Source("MarkUIFilterEntryItem").fields;
                        entry.Find(fields.mIcon).GetComponent<Image>().sprite = assets.MiniMapMark(mark.name);
                        entry.SetText(fields.mDescription, entry.Text(mark.description));
                    }
                    var item = new OfficialMap11WitchWindow("MiniMapMarkFilterItem",
                        FullMiniMapObject(miniMapFilterFields.mFilterContent), miniMapUiData, host.MapProfile.NativeUiRoot);
                    var binding = item.Source("MiniMapMarkFilterItem").fields;
                    item.Find(binding.mIcon).GetComponent<Image>().sprite = assets.MiniMapMark(mark.name);
                    foreach (string path in item.Source("MultiTextsControler").fields.MultiTextList)
                        item.SetText(path, item.Text(mark.description));
                    Button button = item.Find(binding.mTabItem).gameObject.AddComponent<Button>();
                    button.transition = Selectable.Transition.None;
                    button.onClick.AddListener(() =>
                    {
                        miniMapFilters[mark.name] = !miniMapFilters[mark.name];
                        RefreshMiniMapFilter();
                        SaveMiniMapFilter();
                    });
                    miniMapFilterItems.Add(mark.name, item.Root);
                }
                FullMiniMapObject(miniMapFilterFields.mEntryBtn).GetComponent<Button>().onClick.AddListener(() => SetMiniMapFilterExpanded(true));
                FullMiniMapObject(miniMapFilterFields.mButton).GetComponent<Button>().onClick.AddListener(() =>
                {
                    bool selected = CurrentMiniMapSelectionType() != MiniMapMarkUIFilterSetting.SelectionType.All;
                    foreach (var mark in miniMapUiData.minimapMarks) miniMapFilters[mark.name] = selected;
                    RefreshMiniMapFilter();
                    SaveMiniMapFilter();
                });
                SetMiniMapFilterExpanded(false);
                RefreshMiniMapFilter();
            }

            private void SetMiniMapFilterExpanded(bool expanded)
            {
                miniMapFilterEntry.SetActive(!expanded);
                miniMapFilterDropdown.SetActive(expanded);
            }

            public void UpdateMiniMapFilter()
            {
                if (fullMiniMapPanel == null || miniMapFilterDropdown == null || !miniMapFilterDropdown.activeSelf
                    || !Input.GetMouseButtonDown(0)) return;
                if (!RectTransformUtility.RectangleContainsScreenPoint((RectTransform)miniMapFilterDropdown.transform,
                    Input.mousePosition, null)) SetMiniMapFilterExpanded(false);
            }

            // MiniMapMarkUIFilter.GetSelectionType / TabObjectTransition.PlayEffect.
            private void RefreshMiniMapFilter()
            {
                var transition = miniMapUiData.components.Single(value => value.panel == "MiniMapMarkFilterItem"
                    && value.type == "TabObjectTransition").fields;
                foreach (var pair in miniMapFilterItems)
                {
                    Transform Find(string path) => path == "/MiniMapMarkFilterItem" ? pair.Value.transform
                        : pair.Value.transform.Find(path.Substring("/MiniMapMarkFilterItem/".Length));
                    bool selected = miniMapFilters[pair.Key];
                    foreach (string path in transition.myActiveObj) Find(path).gameObject.SetActive(selected);
                    foreach (string path in transition.myDeactiveObj) Find(path).gameObject.SetActive(!selected);
                }
                int selection = (int)CurrentMiniMapSelectionType();
                foreach (var reference in miniMapFilterFields.references.RefIds)
                {
                    var rows = reference.data.mStateGameObjectData?.GoConfig;
                    if (rows == null) continue;
                    var active = rows.Where(value => value.State.mValue == selection).SelectMany(value => value.GameObjects).ToArray();
                    foreach (string path in rows.SelectMany(value => value.GameObjects).Distinct())
                        FullMiniMapObject(path).gameObject.SetActive(active.Contains(path));
                }
                RefreshNativeMiniMapMarks();
            }

            private void EnsureMiniMapFilterState()
            {
                if (miniMapFilterState != null) return;
                miniMapFilterState = new MainlineMiniMapFilterPersistentState(
                    new ProfileSlotCatalog(host.persistentDataPath), host.slotId);
                foreach (var row in miniMapFilterState.State.FilterState) miniMapFilters.Add(row.Key, row.Value);
                foreach (var mark in miniMapUiData.minimapMarks)
                {
                    bool resourceLayer = int.TryParse(mark.name, out _);
                    miniMapFilters[mark.name] = MiniMapMarkUIFilterSetting.GetSelection(miniMapFilters, mark.name, resourceLayer);
                }
            }

            private MiniMapMarkUIFilterSetting.SelectionType CurrentMiniMapSelectionType() =>
                MiniMapMarkUIFilterSetting.GetSelectionType(miniMapUiData.minimapMarks.Select(mark => miniMapFilters[mark.name]));

            private void SaveMiniMapFilter()
            {
                miniMapFilterState.State.FilterState = new Dictionary<string, bool>(miniMapFilters, StringComparer.Ordinal);
                miniMapFilterState.State.SelectionState = CurrentMiniMapSelectionType();
                miniMapFilterState.WriteStateAsync().GetAwaiter().GetResult();
            }
        }
    }
}
