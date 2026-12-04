using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using TMPro;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.PayRebateUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class RebateConfirmationValidation
{
    const string Active = "RebateConfirmationValidation.Active";
    static int checks, errors;
    static readonly List<string> errorMessages = new List<string>();
    [Serializable] sealed class Result { public bool passed; public int checks; public string error; }
    static RebateConfirmationValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state != PlayModeStateChange.EnteredPlayMode || !SessionState.GetBool(Active, false)) return;
            Application.runInBackground = true; AudioListener.volume = 0;
            Application.logMessageReceived += OnLog;
            new GameObject("RebateConfirmationChecks").AddComponent<Runner>();
        };
    }
    public static void Run()
    {
        string project = Environment.GetEnvironmentVariable("ZJCS_REBATE_COMPONENT_PROJECT");
        if (string.IsNullOrEmpty(project) || Path.GetFullPath(Application.dataPath) != Path.Combine(Path.GetFullPath(project), "Assets"))
            throw new InvalidOperationException("Select the isolated component project.");
        // Install the package's real settings/font before TMP can request its
        // interactive essentials importer. All import runs in batch mode.
        var package = UnityEditor.PackageManager.PackageInfo.FindForAssembly(typeof(TMP_Settings).Assembly);
        AssetDatabase.importPackageCompleted += OnEssentialsImported;
        AssetDatabase.ImportPackage(Path.Combine(package.resolvedPath, "Package Resources/TMP Essential Resources.unitypackage"), false);
    }
    static void OnEssentialsImported(string packageName)
    {
        AssetDatabase.importPackageCompleted -= OnEssentialsImported;
        AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
        if (Resources.Load<TMP_Settings>("TMP Settings") == null)
        {
            Finish(new InvalidOperationException("Import the actual TMP package settings before running the component fixture."));
            return;
        }
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode();
    }
    static void OnLog(string message, string stack, LogType type)
    { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) { errors++; errorMessages.Add(message); } }
    static void Require(bool condition, string message)
    { if (!condition) throw new InvalidOperationException(message); Debug.Log("REBATE_CONFIRM_CHECK("+(++checks)+"): "+message); }
    static void Finish(Exception failure)
    {
        Time.timeScale = 1;
        Application.logMessageReceived -= OnLog;
        SessionState.SetBool(Active, false);
        if (failure == null && errors != 0) failure = new InvalidOperationException("Unexpected Unity errors: "+string.Join("; ", errorMessages));
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "rebate-confirmation-result.json"),
            JsonUtility.ToJson(new Result { passed = failure == null, checks = checks, error = failure?.ToString() }, true));
        if (failure != null) Debug.LogException(failure);
        EditorApplication.Exit(failure == null ? 0 : 1);
    }
    sealed class Runner : MonoBehaviour
    {
        IEnumerator Start()
        {
            var test = Check();
            while (true)
            {
                bool more; Exception failure = null;
                try { more = test.MoveNext(); } catch (Exception error) { more = false; failure = error; }
                if (failure != null || !more) { Finish(failure); yield break; }
                yield return test.Current;
            }
        }
    }
    sealed class Services : IPayRebateConfirmServices
    {
        public CultureTextArg DestinationName => new CultureTextArg("{0}", "actual-slot");
        public string PlayerName => "actual-character";
        public int Attempts, Updates;
        public bool Succeeds;
        public Action DuringTake;
        public readonly List<string> Order = new List<string>();
        public bool TryTakePayRebate() { Attempts++; Order.Add("take"); DuringTake?.Invoke(); return Succeeds; }
        public void Close(GameObject window) { Order.Add("close"); window.SetActive(false); }
        public void UpdatePayRebateData() { Updates++; Order.Add("update"); }
    }
    sealed class Language : ILanguageTypeService
    {
        public LanguageType CurrentLanguage { get; set; } = LanguageType.zh_CN;
        public bool IsShowLanguageKey { get; set; }
        public bool IsShowMissingKeyText { get; set; }
        public event Action<LanguageType> OnLanguageChanged { add { } remove { } }
    }
    static void Set(object owner, string name, object value) => owner.GetType().GetField(name, BindingFlags.Instance|BindingFlags.NonPublic).SetValue(owner, value);
    static WorldMultiLanguageText Text(Transform parent, string key)
    {
        var go = new GameObject(key, typeof(RectTransform), typeof(CanvasRenderer), typeof(TextMeshProUGUI));
        go.transform.SetParent(parent, false);
        var text = go.AddComponent<WorldMultiLanguageText>();
        text.Localizer = value => value == "countdown" ? "Wait {0}" : value;
        text.myKey = key;
        return text;
    }
    static IEnumerator Check()
    {
        var localization = new LocalizationBinaryTextService(new Language(), null, Array.Empty<ILanguageTextDataProvider>(), null);
        LanguageManager.Initialize(localization);
        // This fixture checks the controller lifecycle; it is not a substitute native UI.
        var root = new GameObject("RebateControllerFixture"); root.SetActive(false);
        var waiting = new GameObject("Waiting"); waiting.transform.SetParent(root.transform, false);
        var ready = new GameObject("Ready", typeof(RectTransform), typeof(Button)); ready.transform.SetParent(root.transform, false);
        var button = ready.GetComponent<Button>();
        var planes = Text(root.transform, "{0}"); var player = Text(root.transform, "{0}");
        var notify = Text(waiting.transform, "countdown");
        var state = WorldStateSwitcher<bool>.FromBindings(root, new[] {
            WorldStateGameObjectConfig.FromBindings(new WorldStateGameObjectData { GoConfig = new List<WorldStateGameObjectData.StateGameObjectKV> {
                new WorldStateGameObjectData.StateGameObjectKV { State = 0, GameObjects = new List<GameObject>{waiting} },
                new WorldStateGameObjectData.StateGameObjectKV { State = 1, GameObjects = new List<GameObject>{ready} }
            } })
        });
        var dialog = root.AddComponent<PayRebateConfirmTakeDialog>();
        Set(dialog, "mPlanesNameTxt", planes); Set(dialog, "mPlayerNameTxt", player);
        Set(dialog, "mConfirmNotifyTxt", notify); Set(dialog, "mConfirmBtn", button);
        Set(dialog, "mCanTakeStateSwitcher", state); Set(dialog, "mNotifySeconds", 3);
        var service = new Services(); dialog.Bind(service); root.SetActive(true);
        Require(!state.State && waiting.activeSelf && !ready.activeSelf, "First frame selects original waiting branch.");
        Require(planes.Text == "actual-slot" && player.Text == "actual-character", "Names are supplied by the actual local host.");
        Require(notify.Text == "Wait 3", "Native compact countdown starts at three.");
        button.onClick.Invoke(); Require(service.Attempts == 0, "Early simulated click cannot claim.");
        bool rejected = false; try { dialog.Bind(service); } catch (InvalidOperationException) { rejected = true; }
        Require(rejected, "Active service replacement is rejected.");
        yield return new WaitForSeconds(1.15f);
        Require(!state.State && notify.Text == "Wait 2", "One scaled second advances exactly one countdown step.");
        Time.timeScale = 0; yield return new WaitForSecondsRealtime(1.2f);
        Require(!state.State && notify.Text == "Wait 2", "Paused scaled time does not advance the native wait.");
        Time.timeScale = 1;
        root.SetActive(false); root.SetActive(true);
        Require(!state.State && notify.Text == "Wait 3", "Reopen starts a fresh native countdown.");
        yield return new WaitForSeconds(2.15f);
        Require(!state.State && notify.Text == "Wait 1", "Cancelled previous wait cannot enable the reopened window early.");
        yield return new WaitForSeconds(1.05f);
        Require(state.State && ready.activeSelf && !waiting.activeSelf, "Three complete waits select the confirm branch.");
        button.onClick.Invoke();
        Require(service.Attempts == 1 && service.Updates == 0 && root.activeSelf, "Failed persistence leaves the confirmation open without a success update.");
        service.Succeeds = true; service.DuringTake = () => button.onClick.Invoke();
        service.Order.Clear(); button.onClick.Invoke();
        Require(service.Attempts == 2 && service.Updates == 0, "Local completion preserves the original asynchronous RPC event boundary.");
        yield return null;
        Require(service.Attempts == 2 && service.Updates == 1, "A reentrant simulated click executes only one successful transaction.");
        Require(string.Join(",", service.Order) == "take,close,update", "Successful claim preserves close-before-data-refresh order.");
        button.onClick.Invoke(); Require(service.Attempts == 2, "A closed window cannot claim again.");
        root.SetActive(true); button.onClick.Invoke();
        Require(service.Attempts == 2 && !state.State, "A later difference claim must pass a fresh countdown.");
        Object.Destroy(root); yield return new WaitForSeconds(3.2f);
        Require(service.Attempts == 2, "Destroy cancels the pending task without a late claim callback.");
        localization.Dispose();
    }
}
