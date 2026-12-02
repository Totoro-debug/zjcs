using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.HomeMainUiControls;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.PropertyTooltipUI;
using Zjcs.Official.SkillsUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;

namespace Zjcs.Offline.PropertyTooltipUI
{
    // A scene owns input and popup lifetimes; original controllers retain data,
    // geometry, list reuse and text behavior. No popup mutates the saved player.
    public sealed class OfflinePropertyTooltipWindows : IPropertyTooltipServices,
        IProfessionTimeService, ICultureTextFormatter, IDisposable
    {
        sealed class DesktopPointer : IHomePointerSnapshot
        {
            public bool LeftDown => Input.GetMouseButtonDown(0);
            public Vector2 Position => Input.mousePosition;
            public int Width => Screen.width;
            public int Height => Screen.height;
        }
        sealed class PointerProxy : IHomePointerSnapshot
        {
            readonly OfflinePropertyTooltipWindows owner;
            public PointerProxy(OfflinePropertyTooltipWindows owner) => this.owner = owner;
            public bool LeftDown => owner.PointerSource.LeftDown;
            public Vector2 Position => owner.PointerSource.Position;
            public int Width => owner.PointerSource.Width;
            public int Height => owner.PointerSource.Height;
        }
        readonly OfflineHomeCurrencyWindows windows;
        readonly OfficialPropertyTooltipAssets assets;
        readonly OfflineProfessionImageResourceLoader images;
        readonly OfflinePartnerLocalizationService language;
        readonly TMP_FontAsset font;
        readonly Func<int, string> seasonName;
        readonly Func<DateTime> now;
        readonly InputOperationModule input;
        readonly Dictionary<Action<Vector2>, Action<OnGlobalPointerDownResult>> listeners =
            new Dictionary<Action<Vector2>, Action<OnGlobalPointerDownResult>>();
        readonly Dictionary<GameObject, List<IDisposable>> bindings = new Dictionary<GameObject, List<IDisposable>>();
        readonly Dictionary<string, string> words;
        bool disposing, released;
        public IHomePointerSnapshot PointerSource { get; set; }
        public LanguageType LanguageType => language.CurrentLanguage;
        public Vector2 PointerPosition => PointerSource.Position;
        public IProfessionImageResourceLoader Resources => images;
        public int Count => bindings.Count;

        public OfflinePropertyTooltipWindows(OfflineHomeCurrencyWindows windows, OfflinePartnerLocalizationService language,
            TMP_FontAsset font, Func<int, string> seasonName, IHomePointerSnapshot pointer = null, Func<DateTime> now = null)
        {
            this.windows = windows ?? throw new ArgumentNullException(nameof(windows));
            this.language = language ?? throw new ArgumentNullException(nameof(language));
            this.font = font ? font : throw new ArgumentNullException(nameof(font));
            this.seasonName = seasonName ?? throw new ArgumentNullException(nameof(seasonName));
            this.now = now ?? (() => DateTime.UtcNow);
            assets = OfficialPropertyTooltipAssets.LoadDefault();
            images = new OfflineProfessionImageResourceLoader(assets.Images);
            words = JObject.Parse(assets.Texts.text)["texts"].ToDictionary(row => (string)row["key"], row => (string)row["text"]);
            language.AddTexts(words);
            PointerSource = pointer ?? new DesktopPointer();
            input = new InputOperationModule(new[] { new GlobalPointerDownOperation(new PointerProxy(this), Debug.LogException) }, Debug.LogError) { Enable = true };
            windows.WindowClosed += WindowClosed;
        }

        public OfflineProfessionPropertyBindings CreatePropertyBindings()
            => new OfflineProfessionPropertyBindings(assets.Configuration, images, language, PopupEntry, PopupBlessing);
        public void PopupEntry(IWindowOperator owner, string icon, ProfessionItemText name, ProfessionItemText description, bool controlXPos)
            => Open(assets.Entry, owner, root => root.GetComponent<EntryDetailDialog>().Init(
                new EntryDetailDialog.EntryDetailData(icon, name, description), controlXPos: controlXPos));
        public void PopupBlessing(IWindowOperator owner, int rank, string description, bool effect, string noEffect, string noSeason)
            => Open(assets.Blessing, owner, root => root.GetComponent<PopTipBlessProp>().Init(rank, description, effect, noEffect, noSeason));

        void Open(GameObject prefab, IWindowOperator owner, Action<GameObject> initialize)
        {
            if (disposing) throw new ObjectDisposedException(nameof(OfflinePropertyTooltipWindows));
            var parent = owner?.Operator ? owner.Operator.GetComponentInParent<Canvas>() : null;
            windows.PopupWithoutMask(prefab, Text, root => {
                bindings.Add(root, new List<IDisposable>());
                Bind(root, root);
            }, initialize, parent);
        }
        void Bind(GameObject root, GameObject window)
        {
            bindings[window].Add(OfflineUiBindingModule.Register(root.transform, new OfflineUiBindings {
                Localize = Text, Font = () => font, Images = _ => images,
                Pool = (_, prefab, parent, keepWorld) => Instantiate(prefab, parent)
            }));
            foreach (var text in root.GetComponentsInChildren<TMP_Text>(true)) text.font = font;
            foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)) {
                text.Localizer = Text; text.FontProvider = () => font;
            }
            foreach (var control in root.GetComponentsInChildren<EntryDetailDialog>(true)) control.Services = this;
            foreach (var control in root.GetComponentsInChildren<EntryDetailDialogItem>(true)) control.Services = this;
            foreach (var control in root.GetComponentsInChildren<PopTipNormal>(true)) control.Services = this;
            foreach (var control in root.GetComponentsInChildren<PopTipBlessProp>(true)) control.Services = this;
            foreach (var control in root.GetComponentsInChildren<RankIsMatchDesc>(true)) control.Services = this;
            foreach (var timer in root.GetComponentsInChildren<ShowRemainTimeInfo>(true)) timer.Bind(this);
            foreach (var scroll in root.GetComponentsInChildren<LoopVerticalScrollWithMaxHeight>(true))
                scroll.DefaultPrefabSource.InstantiatePrefab = (prefab, parent, keepWorld) => Instantiate(prefab, parent);
        }
        public GameObject Instantiate(GameObject prefab, Transform parent)
        {
            var window = bindings.Keys.FirstOrDefault(root => root && parent && parent.IsChildOf(root.transform));
            if (!window) throw new InvalidOperationException("An original tooltip row requires its live popup owner.");
            var clone = windows.InstantiateWindowContent(window, prefab, parent, false, root => Bind(root, window));
            clone.SetActive(true);
            return clone;
        }
        public void Close(GameObject root) => windows.Close(root);
        public void CloseAll() { foreach (var root in bindings.Keys.ToArray()) windows.Close(root); }
        public void Tick() { if (!disposing) input.Update(); }
        void WindowClosed(GameObject root)
        {
            if (!bindings.TryGetValue(root, out var values)) return;
            bindings.Remove(root);
            foreach (var value in values) value.Dispose();
            TryRelease();
        }
        public void HookGlobalPointerDown(Action<Vector2> callback)
        {
            Action<OnGlobalPointerDownResult> listener = result => callback(result.ScreenPos);
            listeners.Add(callback, listener); ((IInputOperationModule)input).HookOnInput(listener);
        }
        public void UnhookGlobalPointerDown(Action<Vector2> callback)
        {
            if (!listeners.TryGetValue(callback, out var listener)) return;
            ((IInputOperationModule)input).UnhookOnInput(listener); listeners.Remove(callback);
        }
        public string SeasonName(int rank) => seasonName(rank);
        public string Text(string key) => words.TryGetValue(key, out var value) ? value : language.GetText(key, language.CurrentLanguage);
        public string GetText(string key) => Text(key);
        public string GetTextFormatted(string key, params object[] args) => string.Format(Text(key), args);
        public DateTime Now => now();
        public double CalcRemainSecond(DateTime endTime) => (endTime - Now).TotalSeconds;
        public object TimeSpanArgument(TimeSpan value, int format) => new CultureTimeSpanArg(value, (ETimeSpanFormatType)format, this);
        public event Action<long> DebugTimeOffset { add { } remove { } }
        public void Dispose() { if (disposing) return; disposing = true; input.Enable = false; CloseAll(); TryRelease(); }
        void TryRelease()
        {
            if (!disposing || released || bindings.Count != 0) return;
            released = true; windows.WindowClosed -= WindowClosed;
            foreach (var listener in listeners.Values) ((IInputOperationModule)input).UnhookOnInput(listener);
            listeners.Clear();
        }
    }
}
