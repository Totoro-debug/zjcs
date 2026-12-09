using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

namespace Zjcs.Offline.BattleNativePlayables
{
    public sealed partial class OfflineBattleWwiseSoundHost
    {
        private readonly HashSet<string> loadedPackageFiles = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        private readonly HashSet<string> loadedBankNames = new HashSet<string>(StringComparer.Ordinal);

        // The one application engine owns additional scene banks through its
        // existing teardown. Reopening a scene does not add native references.
        public void LoadAdditionalPackages(string catalogResource)
        {
            RequireLive();
            var asset = Resources.Load<TextAsset>(catalogResource);
            var catalog = asset ? JsonUtility.FromJson<Catalog>(asset.text) : null;
            if (catalog == null || catalog.sdk_version != "2022.1.18.8567" || catalog.packages == null)
                throw new InvalidDataException("Original scene sound catalog is missing: " + catalogResource);
            foreach (var package in catalog.packages)
            {
                if (package == null || string.IsNullOrEmpty(package.file) || Path.GetFileName(package.file) != package.file
                    || string.IsNullOrEmpty(package.bank) || !string.IsNullOrEmpty(package.language) && package.language != "zh_CN")
                    throw new InvalidDataException("Original scene sound package is invalid.");
                LoadPackage(package.file);
                LoadBank(package.bank);
            }
        }
    }
}
