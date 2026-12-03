using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.World.Map13MiniMap
{
    public abstract class MiniMapMarkPool<TMark> where TMark : class
    {
        private readonly Dictionary<string, Stack<TMark>> available = new Dictionary<string, Stack<TMark>>();

        public TMark Borrow(string path, Transform parent)
        {
            return PrepareBorrow(path, TakeAvailable(path) ?? CreateMark(path, parent));
        }

        protected TMark TakeAvailable(string path)
        {
            return available.TryGetValue(path, out var pool) && pool.Count > 0 ? pool.Pop() : null;
        }

        protected TMark PrepareBorrow(string path, TMark mark)
        {
            if (mark != null) OnBorrow(mark, path);
            return mark;
        }

        public void Return(string path, TMark mark)
        {
            OnReturn(mark);
            var root = GetRoot(mark);
            if (root == null) return;
            root.SetActive(false);
            if (!available.TryGetValue(path, out var pool))
                available.Add(path, pool = new Stack<TMark>());
            pool.Push(mark);
        }

        public void Clear()
        {
            foreach (var pool in available.Values)
                foreach (var mark in pool)
                    Object.Destroy(GetRoot(mark));
            available.Clear();
        }

        protected abstract TMark CreateMark(string path, Transform parent);
        protected abstract GameObject GetRoot(TMark mark);
        protected virtual void OnBorrow(TMark mark, string path) { }
        protected virtual void OnReturn(TMark mark) { }
    }
}
