// Migrated selected source; see current-window-queue-source-manifest.json.

namespace Zjcs.Official.WindowOperations
{
using Object = UnityEngine.Object;
using System;
using System.Collections;
using System.Collections.Generic;

public class PriorityQueue<T> : IEnumerable<T>, IEnumerable
{
	private const int cDefaultMinQueueSize = 16;

	private IComparer<T> comparer;

	private T[] heap;

	public int Count { get; private set; }

	public PriorityQueue()
		: this(16, (IComparer<T>)null)
	{
	}

	public PriorityQueue(int capacity)
		: this(capacity, (IComparer<T>)null)
	{
	}

	public PriorityQueue(IComparer<T> comparer)
		: this(16, comparer)
	{
	}

	public PriorityQueue(int capacity, IComparer<T> comparer)
	{
		capacity = Math.Max(capacity, 16);
		IComparer<T> comparer2;
		if (comparer != null)
		{
			comparer2 = comparer;
		}
		else
		{
			IComparer<T> comparer3 = Comparer<T>.Default;
			comparer2 = comparer3;
		}
		this.comparer = comparer2;
		heap = new T[capacity];
	}

	public void Push(T value)
	{
		if (Count >= heap.Length)
		{
			Array.Resize(ref heap, Count * 2);
		}
		heap[Count] = value;
		SiftUp(Count++);
	}

	public T Pop()
	{
		T result = Top();
		heap[0] = heap[--Count];
		heap[Count] = default;
		if (Count > 0)
		{
			SiftDown(0);
		}
		return result;
	}

	public T Top()
	{
		if (Count > 0)
		{
			return heap[0];
		}
		throw new InvalidOperationException("优先队列为空");
	}

	public void Clear()
	{
		Array.Clear(heap, 0, heap.Length);
		Count = 0;
		heap = new T[16];
	}

	private void SiftUp(int idx)
	{
		T val = heap[idx];
		int num = idx / 2;
		while (idx > 0 && comparer.Compare(val, heap[num]) > 0)
		{
			heap[idx] = heap[num];
			idx = num;
			num /= 2;
		}
		heap[idx] = val;
	}

	private void SiftDown(int idx)
	{
		T val = heap[idx];
		for (int num = idx * 2; num < Count; num *= 2)
		{
			if (num + 1 < Count && comparer.Compare(heap[num + 1], heap[num]) > 0)
			{
				num++;
			}
			if (comparer.Compare(val, heap[num]) >= 0)
			{
				break;
			}
			heap[idx] = heap[num];
			idx = num;
		}
		heap[idx] = val;
	}

	public IEnumerator<T> GetEnumerator()
	{
		return ((IEnumerable<T>)heap).GetEnumerator();
	}

	IEnumerator IEnumerable.GetEnumerator()
	{
		return heap.GetEnumerator();
	}
}

}
