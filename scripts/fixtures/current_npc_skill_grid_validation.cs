using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Official.DungeonSettlementUI;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Home;
using Object = UnityEngine.Object;

public sealed class CurrentNpcSkillGridFlowRunner : MonoBehaviour
{
    public Action<string> Completed;
    sealed class InertPointer : Zjcs.Official.HomeSceneInput.IHomeSceneClickPointer
    {
        public bool LeftDown => false;
        public bool LeftUp => false;
        public Vector2 Position => Vector2.zero;
        public int Width => Screen.width;
        public int Height => Screen.height;
    }
    int errors;
    void OnEnable() => Application.logMessageReceived += Observe;
    void OnDisable() => Application.logMessageReceived -= Observe;
    void Observe(string message, string stack, LogType type)
    { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    static void Require(bool value, string reason)
    { if (!value) throw new InvalidOperationException("Current NPC skill grid flow: " + reason); }
    static void Invoke(object owner, string name)
        => owner.GetType().GetMethod(name, BindingFlags.Instance | BindingFlags.NonPublic).Invoke(owner, null);
    static T Field<T>(object owner, string name)
        => (T)owner.GetType().GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).GetValue(owner);
    // The grid owns borrowed-icon lifetime, not the icon manager's image/detail implementation.
    // These test doubles exercise that boundary; no production icon-provider claim is made.
    public sealed class GridIcon : Zjcs.Official.ProfessionUI.ItemIcon
    {
        protected override void OnDestroy() { } // No image proxy or item context is initialized in this boundary fixture.
    }
    sealed class DataItem : Zjcs.Official.ProfessionUI.IProfessionItemData
    {
        public int Id { get; set; }
        public long Count => 1;
        public Zjcs.Official.ProfessionUI.IProfessionItemInfo Info => throw new InvalidOperationException("Grid must pass item data unchanged to its manager.");
        public Zjcs.Official.ProfessionUI.Quality GetQuality() => throw new InvalidOperationException("Quality belongs to the icon manager.");
        public bool CanExpire() => false;
    }
    sealed class Icons : Zjcs.Official.NpcAdventureUI.IItemIconManager
    {
        readonly Transform staging;
        readonly TMPro.TMP_FontAsset font;
        public readonly List<Zjcs.Official.ProfessionUI.ItemIcon> Active = new List<Zjcs.Official.ProfessionUI.ItemIcon>();
        public int Created, Recycled;
        public Icons(Transform staging, TMPro.TMP_FontAsset font) { this.staging=staging; this.font=font; }
        public DataItem Data(int id) => new DataItem { Id=id };
        public Zjcs.Official.ProfessionUI.ItemIcon GetIcon(Zjcs.Official.ProfessionUI.IProfessionItemData data, Transform parent)
        {
            var root = new GameObject("Borrowed grid icon", typeof(RectTransform), typeof(UnityEngine.UI.Button), typeof(Zjcs.Official.ProfessionUI.UIClickSound));
            root.SetActive(false); root.transform.SetParent(staging, false);
            var icon = root.AddComponent<GridIcon>(); icon.myContent=root.transform; icon.myItemData=data;
            var text = new GameObject("Native count scale target", typeof(RectTransform)); text.SetActive(false);
            text.transform.SetParent(root.transform, false);
            text.AddComponent<TMPro.TextMeshProUGUI>().font=font;
            icon.myText=text.AddComponent<WorldMultiLanguageText>();
            root.SetActive(true); root.transform.SetParent(parent, false);
            Active.Add(icon); Created++; return icon;
        }
        public void RecycleIcon(Zjcs.Official.ProfessionUI.ItemIcon icon)
        {
            Require(Active.Remove(icon), "borrowed icon recycled exactly once"); Recycled++;
            icon.gameObject.SetActive(false); Object.Destroy(icon.gameObject);
        }
    }
    IEnumerator Start()
    {
        var steps = Check();
        while (true)
        {
            bool next;
            try { next = steps.MoveNext(); }
            catch (Exception failure) { Debug.LogException(failure); Completed?.Invoke(failure.ToString()); yield break; }
            if (!next) break;
            yield return steps.Current;
        }
        Completed?.Invoke(errors == 0 ? null : "Unity errors: " + errors);
    }
    IEnumerator Check()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var camera = new GameObject("Native grid camera").AddComponent<Camera>();
        camera.orthographic=true; camera.transform.position=new Vector3(0,0,-10);
        var canvas = new GameObject("Native grid canvas", typeof(RectTransform), typeof(Canvas),
            typeof(UnityEngine.UI.CanvasScaler), typeof(UnityEngine.UI.GraphicRaycaster)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.ScreenSpaceOverlay;
        var scaler=canvas.GetComponent<UnityEngine.UI.CanvasScaler>();
        scaler.uiScaleMode=UnityEngine.UI.CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution=new Vector2(1080,2340);
        var inactive = new GameObject("InactiveSkillGridContext", typeof(RectTransform));
        inactive.SetActive(false); inactive.transform.SetParent(canvas.transform, false);
        var prefab = Resources.Load<GameObject>("Dungeons/UI/NativeSkillGridValidation");
        Require(prefab, "actual current native grid context imported");
        var rootGrid = Object.Instantiate(prefab, inactive.transform, false);
        var grid = rootGrid.GetComponent<Zjcs.Official.NpcAdventureUI.SkillGrid>();
        var font = Resources.Load<TMPro.TMP_FontAsset>("Combat/FZY4K-Dynamic");
        foreach (var text in rootGrid.GetComponentsInChildren<WorldMultiLanguageText>(true))
        { text.Localizer=key=>key; text.FontProvider=()=>font; }
        var icons = new Icons(inactive.transform, Resources.Load<TMPro.TMP_FontAsset>("Combat/FZY4K-Dynamic"));
        grid.ItemIconManager = icons;
        var first = icons.Data(20009); var second = icons.Data(20010);
        int initialized = 0; int emptyClicks = 0;
        grid.Init((icon, type, slotIndex) => initialized++);
        grid.SetupEmptyIconClickHandler(type => emptyClicks++);
        rootGrid.transform.SetParent(canvas.transform, false);
        grid.Refresh(new Dictionary<Zjcs.Official.NpcAdventureUI.ItemType, Dictionary<int, Zjcs.Official.ProfessionUI.IProfessionItemData>> {
            [Zjcs.Official.NpcAdventureUI.ItemType.ActiveSkill] = new Dictionary<int, Zjcs.Official.ProfessionUI.IProfessionItemData> { [0] = first, [1] = second }
        });
        var storage = typeof(Zjcs.Official.NpcAdventureUI.SkillGridBase<Transform>).GetField("mInnerItemIcons", BindingFlags.NonPublic|BindingFlags.Instance);
        var cells = (Zjcs.Official.ProfessionUI.ItemIcon[])storage.GetValue(grid);
        Require(cells.Length == 8 && cells.All(icon => icon) && initialized == 8 && icons.Active.Count == 8,
            "native four active/four passive slots initialize through the icon manager");
        cells[2].Button.onClick.Invoke(); Require(emptyClicks == 1, "native empty slot click callback");
        grid.SlotExchange(Zjcs.Official.NpcAdventureUI.ItemType.ActiveSkill, 0, 1);
        Require(ReferenceEquals(cells[0].myItemData, second) && ReferenceEquals(cells[1].myItemData, first)
            && icons.Active.Count == 8 && icons.Recycled == 2, "native slot exchange retains data and recycles replaced icons");
        int created = icons.Created;
        grid.RefreshSlot(Zjcs.Official.NpcAdventureUI.ItemType.ActiveSkill, 4, first);
        grid.RefreshSlot(Zjcs.Official.NpcAdventureUI.ItemType.PassiveSkill, -1, first);
        Require(icons.Created == created, "native invalid slots remain unchanged");
        grid.ResetSkillScale(Zjcs.Official.NpcAdventureUI.ItemType.ActiveSkill,
            new Dictionary<int, Zjcs.Official.ProfessionUI.IProfessionItemData> { [0] = second });
        Require(cells[0].myText.transform.localScale == Zjcs.Official.ProfessionUI.ItemIcon.sTextScale,
            "native count-text scale reset");
        yield return new WaitForSeconds(1);
        yield return new WaitForEndOfFrame();
        foreach (string fieldName in new[] { "mActiveItemSlots", "mPassiveItemSlots" })
        {
            var slots=(Transform[])typeof(Zjcs.Official.NpcAdventureUI.SkillGridBase<Transform>).GetField(fieldName,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(grid);
            foreach (var slot in slots)
            {
                var corners=new Vector3[4]; ((RectTransform)slot).GetWorldCorners(corners);
                foreach (var corner in corners)
                {
                    var screen=RectTransformUtility.WorldToScreenPoint(null,corner);
                    Require(screen.x>=0 && screen.x<=Screen.width && screen.y>=0 && screen.y<=Screen.height,
                        "every original active/passive slot is visible in the portrait validation context");
                }
            }
        }
        var pixels = ScreenCapture.CaptureScreenshotAsTexture();
        File.WriteAllBytes(Path.Combine(work, "current-npc-skill-grid.png"), pixels.EncodeToPNG()); Object.Destroy(pixels);
        rootGrid.SetActive(false); yield return null;
        Require(icons.Active.Count == 0 && cells.All(icon => !icon), "native disable recycles and clears every slot");
        rootGrid.SetActive(true);
        grid.Refresh(new Dictionary<Zjcs.Official.NpcAdventureUI.ItemType, Dictionary<int, Zjcs.Official.ProfessionUI.IProfessionItemData>>());
        Require(icons.Active.Count == 8, "native grid can initialize again after disable");
        Object.Destroy(rootGrid); yield return null;
        Require(icons.Active.Count == 0, "native destroy releases all borrowed icons");
        Object.Destroy(inactive); Object.Destroy(canvas.gameObject); Object.Destroy(camera.gameObject); yield return null;
        Require(errors == 0, "actual current native skill grid lifecycle has no Unity errors");
        Debug.Log("CURRENT_NPC_SKILL_GRID_FLOW_PASSED current native eight-slot fields, explicit icon-manager contract, native slot exchange, invalid indices, empty callback, scale, disable/re-enable and destruction.");
    }
}
