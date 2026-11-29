using TMPro;
using UnityEngine;

namespace Zjcs.Presentation.CharacterCreation
{
    // TMP caret width is measured in canvas units, which can be less than one desktop pixel.
    [DisallowMultipleComponent]
    [RequireComponent(typeof(TMP_InputField))]
    [DefaultExecutionOrder(100)]
    public sealed class CharacterCreationNameCaret : MonoBehaviour
    {
        private TMP_InputField input;
        private int originalWidth;

        private void Awake()
        {
            input = GetComponent<TMP_InputField>();
            originalWidth = input.caretWidth;
        }

        private void LateUpdate()
        {
            // TMP also updates the placeholder in LateUpdate; apply focus visibility afterwards.
            if (input.placeholder != null)
                input.placeholder.enabled = !input.isFocused && string.IsNullOrEmpty(input.text);
            Canvas canvas = input.textComponent == null ? null : input.textComponent.canvas;
            if (canvas == null || canvas.scaleFactor <= 0f) return;
            int width = Mathf.Max(originalWidth, Mathf.CeilToInt(2f / canvas.scaleFactor));
            if (input.caretWidth != width) input.caretWidth = width;
        }
    }
}
