#pragma once

#include "CoreMinimal.h"
#include "RHI.h"
#include "RHIResources.h"

/** One of Apple's scalers with its history, for one view and one pair of sizes. Made on the render thread, used on the submission thread. */
class FMacScaler : public TSharedFromThis<FMacScaler, ESPMode::ThreadSafe>
{
public:
	struct FFrame
	{
		TRefCountPtr<FRHITexture> Color, Depth, Motion, Exposure, Output;
		FVector2f Jitter = FVector2f::ZeroVector;
		bool bReset = false;
		/** Also makes a middle frame, only to learn its price. It is not shown. */
		bool bMiddle = false;
		float SecondsBetween = 1 / 30.f;
		float VerticalFov = 60;
		float NearPlane = 10;
	};

	/** True if this Mac can do it. Asked once. */
	static bool Supported();
	/** Null if refused. */
	static TSharedPtr<FMacScaler, ESPMode::ThreadSafe> Make(FIntPoint In, FIntPoint Out);
	~FMacScaler();

	/** Sends the work to the graphics card after everything recorded before. Call inside a graph pass. */
	void Submit(FRHICommandListImmediate& RHICmdList, FFrame&& Frame);

	/** Set after an error of the graphics card; the game then goes back to Unreal's own upscaler for good. */
	static bool Failed();
	/** Waits until nothing of ours is running any more, 2 seconds at most. */
	static void Drain();
	/** Milliseconds of the last frame: scaler, middle frame. */
	static FVector2f LastCost();

	const FIntPoint InSize, OutSize;
	uint32 LastUsed = 0;

private:
	FMacScaler(FIntPoint In, FIntPoint Out) : InSize(In), OutSize(Out) {}
	void Encode(void* Queue, const FFrame& Frame);
	/** Objective-C objects, retained by hand */
	void* Scaler = nullptr;
	void* Middle = nullptr;
	void* MiddleOutput = nullptr;
	bool bMiddleTried = false;
};
