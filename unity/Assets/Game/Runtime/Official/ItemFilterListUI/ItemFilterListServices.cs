using System;
using UnityEngine;

namespace Zjcs.Official.ItemFilterListUI
{
    public static class ItemFilterListText
    {
        // LanguageManager.GetTextFormated is supplied by the application language owner.
        public static Func<string, object[], string> Formatter { get; set; }
        public static string Format(string key, object[] args)
            => (Formatter ?? throw new InvalidOperationException("Bind the original formatted-language service."))(key, args);
    }
}
