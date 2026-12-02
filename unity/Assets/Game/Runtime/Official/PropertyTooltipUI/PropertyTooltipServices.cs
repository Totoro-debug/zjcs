using System;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.PropertyTooltipUI
{
    public interface IPropertyTooltipServices
    {
        Vector2 PointerPosition { get; }
        IProfessionImageResourceLoader Resources { get; }
        void HookGlobalPointerDown(Action<Vector2> listener);
        void UnhookGlobalPointerDown(Action<Vector2> listener);
        GameObject Instantiate(GameObject prefab, Transform parent);
        string SeasonName(int rank);
        void Close(GameObject window);
    }

    // The hyperlink owner supplies the same already formatted values consumed
    // by PopTipBlessProp; tooltip controllers do not evaluate another player's data.
    public interface IPropertyTooltipHyperlinkParameter { }
    public interface IPropertyTooltipBlessParameter : IPropertyTooltipHyperlinkParameter
    {
        bool BlessValueIsNone { get; }
        string PropDesc { get; }
    }

    public static class PropertyTooltipResources
    {
        public static string ImagePath(string path)
            => path.StartsWith("Assets/", StringComparison.Ordinal) ? path : "Assets/Image/" + path;
    }
}
