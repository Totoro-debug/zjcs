using System;
using Zjcs.Official.World.NativeLabelUI.Framework;

// Bind the same installed Chinese catalogs used by the isolated native host.
public sealed class CurrentPartnerPanelLocalization : ILocalizationTextService
{
    readonly Func<string, string> localize;
    public CurrentPartnerPanelLocalization(Func<string, string> localize) => this.localize = localize;
    public LanguageType CurrentLanguage => LanguageType.zh_CN;
    public void ReloadData() { }
    public bool ContainsKey(string key) => localize(key) != key;
    public bool TryGetOriginalText(string key, LanguageType language, out string value)
    { value = localize(key); return value != key; }
    public string GetText(string key, LanguageType language, params object[] args)
    { string value = localize(key); return args.Length == 0 ? value : string.Format(value, args); }
    public string GetTextFormated(string key, LanguageType language, params object[] args) => GetText(key, language, args);
    public void SetReplacer(ITextReplacer replacer) { }
    public bool TryGetText(string key, LanguageType language, out string value) => TryGetOriginalText(key, language, out value);
    public bool TryGetText(string key, out string value) => TryGetOriginalText(key, CurrentLanguage, out value);
    public void AddDataProvider(ILanguageTextDataProvider provider) { }
}
