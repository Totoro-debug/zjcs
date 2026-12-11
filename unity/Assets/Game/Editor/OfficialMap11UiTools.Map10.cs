using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEngine;
using Zjcs.Presentation.World;

namespace Zjcs.Editor
{
    public static partial class OfficialMap11UiTools
    {
        [Serializable] private sealed class IslandUiSourceReceipt
        {
            public string manifest;
            public int mapClassId;
            public IslandUiSourceOutput output;
        }
        [Serializable] private sealed class IslandUiSourceOutput
        {
            public string path, sha256;
            public int panels, sprites;
        }

        public static void ImportMap10() => ImportForMap(10);

        private static void ValidateCurrentIslandUi(string path, OfficialMap11UiData data)
        {
            var receipt = JsonUtility.FromJson<IslandUiSourceReceipt>(
                File.ReadAllText(SourceRoot + "/native-source-manifest.json"));
            string hash;
            using (var algorithm = SHA256.Create())
                hash = string.Concat(algorithm.ComputeHash(File.ReadAllBytes(path)).Select(value => value.ToString("x2")));
            var required = new[] { "WorldCanvas", "TalkDialog", "OptionTalkDialog", "PublicTopBar", "MoneyUI", "TaskListItem" };
            if (data == null || string.IsNullOrEmpty(data.manifest) || data.mapClassId != 10
                || receipt == null || receipt.manifest != data.manifest || receipt.mapClassId != 10
                || receipt.output == null || receipt.output.path != Path.GetFileName(path) || receipt.output.sha256 != hash
                || data.panels == null || data.sprites == null || receipt.output.panels != data.panels.Length
                || receipt.output.sprites != data.sprites.Length || data.panels.Select(panel => panel.key).Distinct().Count() != data.panels.Length
                || required.Any(key => !data.panels.Any(panel => panel.key == key)))
                throw new InvalidDataException("Current initial island native UI differs from its source receipt.");
        }
    }
}
