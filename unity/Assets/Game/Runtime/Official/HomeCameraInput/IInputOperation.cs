using System;
namespace Zjcs.Official.HomeCamera
{
public interface IInputOperation
{
	InputOperationLayer Layer { get; }
	Type ResultType { get; }
	int LayerHashCode { get; }
	int ResultTypeHashCode { get; }
	bool UpdateResult();
	void Call(Delegate callback);
}
}
