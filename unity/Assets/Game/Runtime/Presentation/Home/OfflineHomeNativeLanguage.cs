using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.World.Map13MiniMap;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.World.NativeMap13Labels;

namespace Zjcs.Presentation.Home
{
    // Shared fixed-language service already used by the native home scene.
    public sealed class OfflineHomeNativeLanguage:ILanguageTypeService
    {
        public LanguageType CurrentLanguage { get; set; }=LanguageType.zh_CN;
        public bool IsShowLanguageKey { get; set; }
        public bool IsShowMissingKeyText { get; set; }
        public event Action<LanguageType> OnLanguageChanged {add{} remove{}}
        public static LanguageGroupConfig CreateGroups()
        {
            var config=ScriptableObject.CreateInstance<LanguageGroupConfig>();
            config.LanguageGroupMappingDict=new Zjcs.Official.World.NativeMap13Labels.MonoDictionary<LanguageGroup,List<LanguageType>>{
                {LanguageGroup.Zh,new List<LanguageType>{LanguageType.zh_CN,LanguageType.zh_TW}},
                {LanguageGroup.West,new List<LanguageType>{LanguageType.en_US}}
            };
            return config;
        }
    }
}
