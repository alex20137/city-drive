#include "MacScaler.h"

#include "IMetalDynamicRHI.h"
#include "RHICommandList.h"
#include <atomic>

THIRD_PARTY_INCLUDES_START
#import <Metal/Metal.h>
#import <MetalFX/MetalFX.h>
THIRD_PARTY_INCLUDES_END

DEFINE_LOG_CATEGORY_STATIC(LogCityScaler, Log, All);

namespace
{
	std::atomic<bool> bBroken{false};
	std::atomic<int32> Running{0};
	std::atomic<float> ScalerMs{0}, MiddleMs{0};
	id<MTLTexture> Native(const TRefCountPtr<FRHITexture>& T) { return T ? (id<MTLTexture>)T->GetNativeResource() : nil; }
	id<MTLDevice> Device() { return (id<MTLDevice>)(void*)GetIMetalDynamicRHI()->RHIGetDevice(); }
	bool Covers(id<MTLTexture> T, MTLTextureUsage Needed) { return T && (T.usage == MTLTextureUsageUnknown || (T.usage & Needed) == Needed); }
	void Break(const TCHAR* Why) { if (!bBroken.exchange(true)) UE_LOG(LogCityScaler, Error, TEXT("Back to Unreal's own upscaler: %s"), Why); }
}

bool FMacScaler::Failed() { return bBroken; }
FVector2f FMacScaler::LastCost() { return FVector2f(ScalerMs, MiddleMs); }

void FMacScaler::Drain()
{
	for (int32 I = 0; I < 200 && Running > 0; I++) FPlatformProcess::Sleep(0.01f);
}

bool FMacScaler::Supported()
{
	static const bool bYes = [] {
		if (!IsRHIMetal() || !NSClassFromString(@"MTLFXTemporalScalerDescriptor")) return false;
		return (bool)[MTLFXTemporalScalerDescriptor supportsDevice:Device()];
	}();
	return bYes;
}

TSharedPtr<FMacScaler, ESPMode::ThreadSafe> FMacScaler::Make(FIntPoint In, FIntPoint Out)
{
	@autoreleasepool {
	MTLFXTemporalScalerDescriptor* D = [[[MTLFXTemporalScalerDescriptor alloc] init] autorelease];
	D.colorTextureFormat = MTLPixelFormatRGBA16Float;
	D.outputTextureFormat = MTLPixelFormatRGBA16Float;
	D.depthTextureFormat = MTLPixelFormatR32Float;
	D.motionTextureFormat = MTLPixelFormatRG16Float;
	D.inputWidth = In.X;
	D.inputHeight = In.Y;
	D.outputWidth = Out.X;
	D.outputHeight = Out.Y;
	// Quick to make; the first frames run slower code of the same quality while the fast one is compiled
	D.requiresSynchronousInitialization = NO;
	id<MTLFXTemporalScaler> S = [D newTemporalScalerWithDevice:Device()];
	if (!S)
	{
		Break(TEXT("Apple's scaler refused these sizes"));
		return nullptr;
	}
	TSharedPtr<FMacScaler, ESPMode::ThreadSafe> Result = MakeShareable(new FMacScaler(In, Out));
	Result->Scaler = S; // "new" already retained it
	UE_LOG(LogCityScaler, Display, TEXT("Scaler %d x %d to %d x %d"), In.X, In.Y, Out.X, Out.Y);
	return Result;
	}
}

FMacScaler::~FMacScaler()
{
	[(id)Scaler release];
	[(id)Middle release];
	[(id)MiddleOutput release];
}

void FMacScaler::Submit(FRHICommandListImmediate& RHICmdList, FFrame&& Frame)
{
	// Our work goes into its own command buffer, so everything recorded so far has to be on its way first
	RHICmdList.ImmediateFlush(EImmediateFlushType::DispatchToRHIThread);
	Running++;
	RHICmdList.EnqueueLambda(TEXT("CityUpscale"), [Self = AsShared(), Frame = MoveTemp(Frame)](FRHICommandListImmediate&)
	{
		GetIMetalDynamicRHI()->RHIRunOnQueue([Self, Frame](MTL::CommandQueue* Queue) { Self->Encode(Queue, Frame); }, false);
	});
}

void FMacScaler::Encode(void* Queue, const FFrame& Frame)
{
	@autoreleasepool {
	id<MTLFXTemporalScaler> S = (id<MTLFXTemporalScaler>)Scaler;
	id<MTLTexture> Color = Native(Frame.Color), Depth = Native(Frame.Depth), Motion = Native(Frame.Motion), Output = Native(Frame.Output);
	if (!Covers(Color, S.colorTextureUsage) || !Covers(Depth, S.depthTextureUsage) || !Covers(Motion, S.motionTextureUsage) || !Covers(Output, S.outputTextureUsage) || Output.storageMode != MTLStorageModePrivate)
	{
		Break(TEXT("a texture lacks a needed usage"));
		Running--;
		return;
	}
	S.colorTexture = Color;
	S.depthTexture = Depth;
	S.motionTexture = Motion;
	S.exposureTexture = Native(Frame.Exposure);
	S.outputTexture = Output;
	S.inputContentWidth = InSize.X;
	S.inputContentHeight = InSize.Y;
	S.preExposure = 1; // the exposure texture already holds the quotient, see PrepareCS
	S.jitterOffsetX = Frame.Jitter.X;
	S.jitterOffsetY = Frame.Jitter.Y;
	S.motionVectorScaleX = 1;
	S.motionVectorScaleY = 1;
	S.depthReversed = YES;
	S.reset = Frame.bReset;

	id<MTLCommandBuffer> Buffer = [(id<MTLCommandQueue>)Queue commandBuffer];
	Buffer.label = @"CityUpscale";
	[S encodeToCommandBuffer:Buffer];
	// The scaler would otherwise keep the last textures alive
	S.colorTexture = S.depthTexture = S.motionTexture = S.exposureTexture = S.outputTexture = nil;

	// Keeps the scaler and all textures alive until the graphics card is done. Let go by hand before Running goes down, so that Drain() really means "nothing of ours is left"
	struct FHeld { TSharedRef<FMacScaler, ESPMode::ThreadSafe> Self; FFrame Frame; };
	FHeld* Held = new FHeld{AsShared(), Frame};
	[Buffer addCompletedHandler:^(id<MTLCommandBuffer> B) {
		if (B.error) Break(TEXT("the graphics card reported an error"));
		ScalerMs = (float)((B.GPUEndTime - B.GPUStartTime) * 1e3);
		delete Held;
		Running--;
	}];
	[Buffer commit];

	if (!Frame.bMiddle) return;
	if (@available(macOS 27.0, *))
	{
		if (!bMiddleTried)
		{
			bMiddleTried = true;
			MTLFXFrameInterpolatorDescriptor* D = [[[MTLFXFrameInterpolatorDescriptor alloc] init] autorelease];
			D.colorTextureFormat = D.outputTextureFormat = MTLPixelFormatRGBA16Float;
			D.depthTextureFormat = MTLPixelFormatR32Float;
			D.motionTextureFormat = MTLPixelFormatRG16Float;
			D.inputWidth = InSize.X;
			D.inputHeight = InSize.Y;
			D.outputWidth = OutSize.X;
			D.outputHeight = OutSize.Y;
			D.requiresPrevColorTexture = NO;
			if ([MTLFXFrameInterpolatorDescriptor supportsDevice:Device()]) Middle = [D newFrameInterpolatorWithDevice:Device()];
			MTLTextureDescriptor* T = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA16Float width:OutSize.X height:OutSize.Y mipmapped:NO];
			T.storageMode = MTLStorageModePrivate;
			T.usage = MTLTextureUsageShaderRead | MTLTextureUsageShaderWrite | MTLTextureUsageRenderTarget;
			MiddleOutput = [Device() newTextureWithDescriptor:T];
			if (!Middle) UE_LOG(LogCityScaler, Warning, TEXT("No middle frames on this Mac"));
		}
		if (!Middle || !MiddleOutput) return;
		id<MTLFXFrameInterpolator> M = (id<MTLFXFrameInterpolator>)Middle;
		M.colorTexture = Output;
		M.depthTexture = Depth;
		M.motionTexture = Motion;
		M.outputTexture = (id<MTLTexture>)MiddleOutput;
		M.jitterOffsetX = Frame.Jitter.X;
		M.jitterOffsetY = Frame.Jitter.Y;
		M.motionVectorScaleX = 1;
		M.motionVectorScaleY = 1;
		M.depthReversed = YES;
		M.shouldResetHistory = Frame.bReset;
		M.deltaTime = Frame.SecondsBetween;
		M.nearPlane = Frame.NearPlane;
		M.farPlane = 1e6;
		M.fieldOfView = Frame.VerticalFov;
		M.aspectRatio = (float)OutSize.X / OutSize.Y;
		id<MTLCommandBuffer> Second = [(id<MTLCommandQueue>)Queue commandBuffer];
		Second.label = @"CityUpscale middle frame";
		[M encodeToCommandBuffer:Second];
		M.colorTexture = M.depthTexture = M.motionTexture = M.outputTexture = nil;
		FHeld* HeldToo = new FHeld{AsShared(), Frame};
		Running++;
		[Second addCompletedHandler:^(id<MTLCommandBuffer> B) {
			if (B.error) Break(TEXT("the graphics card reported an error in the middle frame"));
			MiddleMs = (float)((B.GPUEndTime - B.GPUStartTime) * 1e3);
			delete HeldToo;
			Running--;
		}];
		[Second commit];
	}
	}
}
