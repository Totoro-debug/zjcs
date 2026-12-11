using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.CreationNames;

namespace Zjcs.Offline.CharacterCreation
{
    // Local transport for the original sex-based random-name request.
    internal sealed class CharacterCreationRandomNames
    {
        [Serializable] private sealed class Document
        {
            public string Manifest;
            public RandomNameInfo[] Rows;
        }
        private readonly RandomNameRules rules;
        private readonly Dictionary<int, string> text;

        public CharacterCreationRandomNames()
        {
            var asset = Resources.Load<TextAsset>("CharacterCreation/random-names");
            var document = asset ? JsonUtility.FromJson<Document>(asset.text) : null;
            if (document == null || string.IsNullOrEmpty(document.Manifest) || document.Rows == null)
                throw new InvalidOperationException("The selected original random-name table is unavailable.");
            rules = new RandomNameRules(document.Rows);
            text = document.Rows.ToDictionary(row => row.Id, row => row.Text);
        }

        public string Generate(int sex)
        {
            // RandomNameUseType.MaleName = 0; FemaleName = 1.
            if (!rules.TryGetRandomName(sex, UnityEngine.Random.Range, out var result))
                throw new InvalidOperationException("The original sex-specific random-name group is unavailable.");
            string Fragment(int id) => id == 0 ? string.Empty : text[id];
            return Fragment(result.PrefixId) + Fragment(result.InfixId) + Fragment(result.SuffixId);
        }
    }
}
