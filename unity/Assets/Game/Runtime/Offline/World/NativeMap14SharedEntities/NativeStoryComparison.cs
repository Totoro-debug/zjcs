// Invoke the original current enum, transfer and comparison operators.
using System;
using System.Collections.Generic;
using System.Reflection;

namespace Zjcs.Offline.World.NativeMap14SharedEntities
{
    public sealed class NativeStoryComparison
    {
        public Type ValueType { get; }
        private readonly MethodInfo transfer;
        private readonly Dictionary<int, MethodInfo> operators = new Dictionary<int, MethodInfo>();
        public NativeStoryComparison(NativeMap14SharedAssemblies shared)
        {
            if (shared == null) throw new ArgumentNullException(nameof(shared));
            ValueType = shared.Shared.GetType("SerializableObj", true);
            transfer = ValueType.GetMethod("TryTransfer", BindingFlags.Public | BindingFlags.Static);
            var names = new Dictionary<string, string>(StringComparer.Ordinal)
            {
                { "Equal", "op_Equality" },
                { "NotEqual", "op_Inequality" },
                { "Greater", "op_GreaterThan" },
                { "Less", "op_LessThan" },
                { "GreaterOrEqual", "op_GreaterThanOrEqual" },
                { "LessOrEqual", "op_LessThanOrEqual" },
            };
            var options = shared.CommonType("ECompareOption");
            foreach (object option in Enum.GetValues(options))
                if (names.TryGetValue(Enum.GetName(options, option), out string method))
                    operators.Add(Convert.ToInt32(option), ValueType.GetMethod(method, BindingFlags.Public | BindingFlags.Static,
                        null, new[] { ValueType, ValueType }, null) ?? throw new MissingMethodException(ValueType.FullName, method));
        }

        public bool Evaluate(object origin, object target, int option)
        {
            var left = new[] { origin, null };
            var right = new[] { target, null };
            if (!(bool)transfer.Invoke(null, left) || !(bool)transfer.Invoke(null, right))
            {
                UnityEngine.Debug.LogError("[Story] CompareNode: different type can`t compare!");
                return false;
            }
            return operators.TryGetValue(option, out var compare)
                && (bool)compare.Invoke(null, new[] { left[1], right[1] });
        }
    }
}
