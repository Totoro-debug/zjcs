using System;
using UnityEngine;
using LanguageType = Zjcs.Official.World.NativeLabelUI.Framework.LanguageType;
namespace Zjcs.Official.WorldUI
{
    public interface IWorldLanguageUIRegistry
    {
        void RegisterMultiLanguageUI(WorldMultiLanguageUI component);
        void UnregisterMultiLanguageUI(WorldMultiLanguageUI component);
    }
    public interface IWorldLanguageTypeService { LanguageType CurrentLanguage { get; } }
    public interface IWorldLanguageGraphicResources { IWorldLanguageSpriteHandle LoadSprite(string path); }
}
