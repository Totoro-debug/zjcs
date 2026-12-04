using System;
using System.IO;
using UnityEngine;

public static partial class HomeAirshipRuntimeValidation
{
#if !UNITY_EDITOR
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    private static void BootPlayer()
    {
        var args = Environment.GetCommandLineArgs();
        int index = Array.IndexOf(args, "--zjcs-validate-home-airship");
        if (index < 0) return;
        try
        {
            if (index + 1 >= args.Length) throw new ArgumentException("Airship verification requires its output directory.");
            string work = Path.GetFullPath(args[index + 1]);
            string markerPath = Path.Combine(work, ".zjcs-validation.json");
            if (!File.Exists(markerPath)) throw new InvalidOperationException("An owned validation workspace is required.");
            var marker = Newtonsoft.Json.Linq.JObject.Parse(File.ReadAllText(markerPath));
            string repository = Path.GetFullPath((string)marker["repository"]);
            string validationRoot = Path.Combine(repository, "output", "validation") + Path.DirectorySeparatorChar;
            if ((int)marker["format"] != 1 || !work.StartsWith(validationRoot, StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Airship verification output is outside repository validation.");
            string saves = Path.Combine(work, "input-saves");
            if (!Directory.Exists(saves))
                throw new InvalidOperationException("An isolated input save snapshot is required.");
            Environment.SetEnvironmentVariable("ZJCS_VALIDATION_DIR", work);
            Environment.SetEnvironmentVariable("ZJCS_REPOSITORY_ROOT", repository);
            Environment.SetEnvironmentVariable("ZJCS_AIRSHIP_SAVE_ROOT", saves);
            checks = errors = 0;
            Application.runInBackground = true;
            AudioListener.volume = 0;
            Application.logMessageReceived += OnLog;
            var runner = new GameObject("AirshipRuntimeChecks");
            UnityEngine.Object.DontDestroyOnLoad(runner);
            runner.AddComponent<Runner>();
        }
        catch (Exception error)
        {
            Debug.LogException(error);
            Application.Quit(1);
        }
    }
#endif
}
