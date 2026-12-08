using System;
using System.IO;
using UnityEngine;

namespace Zjcs.Validation.HomeCommon
{
    public static class HomeValidationWorkspace
    {
        [Serializable] private sealed class Marker { public int format; public string repository; }

        public static string FromCommandLine(string argument)
        {
            var arguments = Environment.GetCommandLineArgs();
            int index = Array.IndexOf(arguments, argument);
            if (index < 0) return null;
            if (index + 1 >= arguments.Length)
                throw new ArgumentException("Home verification requires its output directory.");
            return Require(arguments[index + 1]);
        }

        public static string Require(string directory)
        {
            if (string.IsNullOrWhiteSpace(directory))
                throw new ArgumentException("Home verification requires an owned validation workspace.");
            string work = Path.GetFullPath(directory);
            string path = Path.Combine(work, ".zjcs-validation.json");
            var marker = File.Exists(path) ? JsonUtility.FromJson<Marker>(File.ReadAllText(path)) : null;
            if (marker == null || marker.format != 1 || string.IsNullOrWhiteSpace(marker.repository))
                throw new InvalidOperationException("Home verification requires an owned validation workspace.");
            string root = Path.Combine(Path.GetFullPath(marker.repository), "output", "validation");
            if (!work.StartsWith(root + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Home verification output is outside repository validation.");
            for (var current = new DirectoryInfo(work); current != null; current = current.Parent)
            {
                if ((current.Attributes & FileAttributes.ReparsePoint) != 0)
                    throw new InvalidOperationException("Linked Home verification outputs are forbidden.");
                if (current.FullName.Equals(root, StringComparison.OrdinalIgnoreCase)) return work;
            }
            throw new InvalidOperationException("Home verification output is outside repository validation.");
        }
    }
}
