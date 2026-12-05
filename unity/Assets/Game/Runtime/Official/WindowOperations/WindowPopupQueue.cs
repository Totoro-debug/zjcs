// Migrated selected source; see current-window-queue-source-manifest.json.
using System.Collections.Generic;
using UnityEngine;
using Object = UnityEngine.Object;

namespace Zjcs.Official.WindowOperations
{
using Object = UnityEngine.Object;
public class WindowPopupQueue
	{
		public class PopupWindowOperationComparer : IComparer<PopupWindowOperation>
		{
			public int Compare(PopupWindowOperation x, PopupWindowOperation y)
			{
				int num = y.FrameCount - x.FrameCount;
				if (num != 0)
				{
					return num;
				}
				return y.Priority - x.Priority;
			}
		}

		public LinkedList<PopupWindowOperation> OpList = new LinkedList<PopupWindowOperation>();

		public PriorityQueue<PopupWindowOperation> QueueOps = new PriorityQueue<PopupWindowOperation>(new PopupWindowOperationComparer());

		private PopupWindowOperation mCurrentQueueOp;

		private Queue<PopupWindowOperation> mTempQueueOps = new Queue<PopupWindowOperation>();

		public void Push(PopupWindowOperation op)
		{
			if (op.IsQueue)
			{
				QueueOps.Push(op);
			}
			else
			{
				OpList.AddLast(op);
			}
		}

		public void OnWindowClosed(GameObject obj)
		{
			if (mCurrentQueueOp != null && (Object)(object)mCurrentQueueOp.GameObject == (Object)(object)obj)
			{
				mCurrentQueueOp = null;
			}
		}

		public void TrySetCurrentQueueOp(PopupWindowOperation op)
		{
			if (op.IsQueue)
			{
				mCurrentQueueOp = op;
			}
		}

		public PopupWindowOperation Pop()
		{
			PopupWindowOperation result = null;
			if (mCurrentQueueOp != null && (Object)(object)mCurrentQueueOp.GameObject == (Object)null)
			{
				mCurrentQueueOp = null;
			}
			if (mCurrentQueueOp == null && QueueOps.Count > 0)
			{
				result = QueueOps.Pop();
			}
			else
			{
				LinkedListNode<PopupWindowOperation> first = OpList.First;
				if (first != null)
				{
					result = first.Value;
					OpList.RemoveFirst();
				}
			}
			return result;
		}

		public void Remove(string windowName)
		{
			LinkedListNode<PopupWindowOperation> linkedListNode = OpList.First;
			while (linkedListNode != null)
			{
				LinkedListNode<PopupWindowOperation> next = linkedListNode.Next;
				if (linkedListNode.Value.WindowName == windowName)
				{
					OpList.Remove(linkedListNode);
				}
				linkedListNode = next;
			}
			mTempQueueOps.Clear();
			while (QueueOps.Count > 0)
			{
				PopupWindowOperation popupWindowOperation = QueueOps.Pop();
				if (!(popupWindowOperation.WindowName == windowName))
				{
					mTempQueueOps.Enqueue(popupWindowOperation);
				}
			}
			while (mTempQueueOps.Count > 0)
			{
				QueueOps.Push(mTempQueueOps.Dequeue());
			}
		}

		public void Clear()
		{
			foreach (PopupWindowOperation op in OpList)
			{
				op.Done(PopupWindowOperationResult.Cacnel);
			}
			OpList.Clear();
			while (QueueOps.Count > 0)
			{
				QueueOps.Pop().Done(PopupWindowOperationResult.Cacnel);
			}
			if (mCurrentQueueOp != null)
			{
				mCurrentQueueOp.Done(PopupWindowOperationResult.Cacnel);
				mCurrentQueueOp = null;
			}
		}
	}
}
