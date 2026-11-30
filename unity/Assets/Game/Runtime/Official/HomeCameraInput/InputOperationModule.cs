using System;
using System.Collections.Generic;
namespace Zjcs.Official.HomeCamera
{
public class InputOperationModule : IInputOperationModule
{
	private List<IInputOperation> mInputOperations;
	private Dictionary<Type, List<long>> mCallbackExecutionBuffer;
	private Dictionary<long, InputOperationCallbackInfo> mCallbacksMatcher;
	private Dictionary<Delegate, long> mSignaturesMatcher;
	private Dictionary<int, HashSet<long>> mBlockSignatures;
	private uint mBlockSignatureSeed;
	private uint mCallbackSignatureSeed;
	public bool Enable { get; set; }
	public InputOperationModule(IEnumerable<IInputOperation> inputOperations)
	{
		if (inputOperations == null) throw new ArgumentNullException(nameof(inputOperations));
		mInputOperations = new List<IInputOperation>();
		mCallbackExecutionBuffer = new Dictionary<Type, List<long>>();
		mCallbacksMatcher = new Dictionary<long, InputOperationCallbackInfo>();
		mSignaturesMatcher = new Dictionary<Delegate, long>();
		mBlockSignatures = new Dictionary<int, HashSet<long>>();
		foreach (InputOperationLayer value in Enum.GetValues(typeof(InputOperationLayer)))
			mBlockSignatures.Add(value.GetHashCode(), new HashSet<long>());
		foreach (IInputOperation operation in inputOperations)
		{
			mInputOperations.Add(operation);
			mCallbackExecutionBuffer.Add(operation.ResultType, new List<long>());
			mBlockSignatures.Add(operation.ResultType.GetHashCode(), new HashSet<long>());
		}
	}

	public void Update()
	{
		if (!Enable)
		{
			return;
		}
		for (int num = mInputOperations.Count - 1; num >= 0; num--)
		{
			IInputOperation inputOperation = mInputOperations[num];
			if (inputOperation.UpdateResult() && mBlockSignatures[inputOperation.LayerHashCode].Count <= 0 && mBlockSignatures[inputOperation.ResultTypeHashCode].Count <= 0 && mCallbackExecutionBuffer.TryGetValue(inputOperation.ResultType, out var value))
			{
				for (int num2 = value.Count - 1; num2 >= 0; num2--)
				{
					if (!mCallbacksMatcher.TryGetValue(value[num2], out var value2))
					{
						value.RemoveAt(num2);
					}
					else
					{
						inputOperation.Call(value2.Callback);
					}
				}
			}
		}
	}
	public void HookOnInput<T>(Action<T> callback) where T : IInputOperationResult
	{
		List<long> value;
		if (mSignaturesMatcher.ContainsKey(callback))
		{

			UnityEngine.Debug.LogError("InputOperationModule");
		}
		else if (mCallbackExecutionBuffer.TryGetValue(typeof(T), out value))
		{
			long num = AcquireCallbackSigniture(callback.GetHashCode());
			value.Add(num);
			mCallbacksMatcher.Add(num, new InputOperationCallbackInfo(callback));
			mSignaturesMatcher.Add(callback, num);
		}
	}
	public void UnhookOnInput<T>(Action<T> callback) where T : IInputOperationResult
	{
		long key = default;
		if (mSignaturesMatcher.TryGetValue((Delegate)callback, out key))
		{
			mSignaturesMatcher.Remove((Delegate)callback);
			mCallbacksMatcher.Remove(key);
		}
	}
	public long Block<T>() where T : IInputOperationResult
	{
		return Block(typeof(T).GetHashCode());
	}
	public long Block(InputOperationLayer layer)
	{
		return Block(layer.GetHashCode());
	}
	public void Unblock(long signature)
	{
		int key = (int)(signature >> 32);
		if (mBlockSignatures.TryGetValue(key, out var value))
		{

			UnityEngine.Debug.Log("InputOperationModule");
			value.Remove(signature);
		}
	}
	private long Block(int source)
	{
		if (!mBlockSignatures.TryGetValue(source, out var value))
		{
			return 0L;
		}
		long num;
		do
		{
			mBlockSignatureSeed = ((mBlockSignatureSeed < uint.MaxValue) ? (mBlockSignatureSeed + 1) : 0u);
			num = ((long)source << 32) | mBlockSignatureSeed;
		}
		while (!value.Add(num));

		UnityEngine.Debug.Log("InputOperationModule");
		return num;
	}
	private long AcquireCallbackSigniture(int source)
	{
		long num;
		do
		{
			mCallbackSignatureSeed = ((mCallbackSignatureSeed < uint.MaxValue) ? (mCallbackSignatureSeed + 1) : 0u);
			num = ((long)source << 32) | mCallbackSignatureSeed;
		}
		while (mCallbacksMatcher.ContainsKey(num));
		return num;
	}
}
}
