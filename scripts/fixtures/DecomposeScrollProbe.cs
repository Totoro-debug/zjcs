using UnityEngine;
using UnityEngine.UI;

// Rendering is an explicit boundary in this controller oracle. Both versions
// run the real loop state machine; native row resources are checked separately.
public sealed class DecomposeScrollProbe : LoopVerticalScrollRect
{
    sealed class Cells : LoopScrollPrefabSource
    {
        readonly Transform root;
        public Cells(Transform root) { this.root = root; }
        public Transform GetPoolRoot() => root;
        public GameObject GetObject(int index)
        {
            var cell = new GameObject("Row rendering boundary " + index, typeof(RectTransform), typeof(LayoutElement));
            cell.GetComponent<RectTransform>().sizeDelta = new Vector2(100, 32);
            cell.GetComponent<LayoutElement>().preferredHeight = 32;
            return cell;
        }
        public void ReturnObject(Transform value, int index) => Object.DestroyImmediate(value.gameObject);
    }
    Cells cells;
    public override LoopScrollPrefabSource prefabSource => cells ?? (cells = new Cells(transform));
    protected override void ProvideData(Transform value, int index) { }
}
