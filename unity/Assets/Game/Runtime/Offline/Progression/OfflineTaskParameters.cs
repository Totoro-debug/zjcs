using System;
using System.Collections.Generic;
using Newtonsoft.Json;

namespace Zjcs.Offline.Progression
{
    // Original PlayerTaskDataWrap stores JSON values under the CLR type name.
    // The original name is explicit because migrated DTO names can differ.
    public static class OfflineTaskParameters
    {
        public static bool TryRead<T>(IDictionary<string, string> parameters, string originalTypeName, out T value)
        {
            if (parameters == null) throw new ArgumentNullException(nameof(parameters));
            if (string.IsNullOrEmpty(originalTypeName)) throw new ArgumentException("Bind the original parameter type name.");
            bool found = parameters.TryGetValue(originalTypeName, out string json);
            value = string.IsNullOrEmpty(json) ? default : JsonConvert.DeserializeObject<T>(json,
                new JsonSerializerSettings { CheckAdditionalContent = true });
            return found;
        }

        public static void Write<T>(IDictionary<string, string> parameters, string originalTypeName, T value)
        {
            if (parameters == null) throw new ArgumentNullException(nameof(parameters));
            if (string.IsNullOrEmpty(originalTypeName)) throw new ArgumentException("Bind the original parameter type name.");
            parameters[originalTypeName] = JsonConvert.SerializeObject(value);
        }
    }
}
