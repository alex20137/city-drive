#include "MacScaler.h"

#include "DataDrivenShaderPlatformInfo.h"
#include "GlobalShader.h"
#include "HAL/IConsoleManager.h"
#include "Interfaces/IPluginManager.h"
#include "Misc/CoreDelegates.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "RenderGraphBuilder.h"
#include "RenderGraphUtils.h"
#include "RenderingThread.h"
#include "SceneRenderTargetParameters.h"
#include "SceneView.h"
#include "SceneViewExtension.h"
#include "ScreenPass.h"
#include "ShaderCore.h"
#include "ShaderParameterStruct.h"
#include "SystemTextures.h"
#include "TemporalUpscaler.h"

DEFINE_LOG_CATEGORY_STATIC(LogCityUpscale, Log, All);

using UE::Renderer::Private::ITemporalUpscaler;

namespace
{
	TAutoConsoleVariable<int32> On(TEXT("r.CityUpscale"), 0, TEXT("1: the Mac's own upscaler for the driver's view. 0: Unreal's"), ECVF_RenderThreadSafe);
	TAutoConsoleVariable<float> Sharpness(TEXT("r.CityUpscale.Sharpness"), 0.4f, TEXT("0 to 1, sharpening after upscaling; 0 leaves the pass out"), ECVF_RenderThreadSafe);
	TAutoConsoleVariable<int32> Closest(TEXT("r.CityUpscale.ClosestDepth"), 0, TEXT("1: take the motion of the nearest thing among 9 pixels"), ECVF_RenderThreadSafe);
	TAutoConsoleVariable<int32> Debug(TEXT("r.CityUpscale.Debug"), 0, TEXT("1 depth, 2 motion, 3 where motion is written, 4 plain stretch"), ECVF_RenderThreadSafe);
	TAutoConsoleVariable<int32> MiddleFrame(TEXT("r.CityUpscale.MiddleFrame"), 0, TEXT("1: also make a middle frame, only to measure its price; it is not shown"), ECVF_RenderThreadSafe);
	TAutoConsoleVariable<int32> Report(TEXT("r.CityUpscale.Log"), 0, TEXT("1: write the cost once a second"), ECVF_RenderThreadSafe);

	const TCHAR* const UpscalerName = TEXT("CityUpscale");

	class FPrepareCS : public FGlobalShader
	{
		DECLARE_GLOBAL_SHADER(FPrepareCS);
		SHADER_USE_PARAMETER_STRUCT(FPrepareCS, FGlobalShader);
		BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
			SHADER_PARAMETER_STRUCT_REF(FViewUniformShaderParameters, View)
			SHADER_PARAMETER(FIntPoint, InputMin)
			SHADER_PARAMETER(FIntPoint, InputSize)
			SHADER_PARAMETER(float, PreExposure)
			SHADER_PARAMETER(uint32, ClosestDepth)
			SHADER_PARAMETER_RDG_TEXTURE(Texture2D, SceneColorTexture)
			SHADER_PARAMETER_RDG_TEXTURE(Texture2D, SceneDepthTexture)
			SHADER_PARAMETER_RDG_TEXTURE(Texture2D, SceneVelocityTexture)
			SHADER_PARAMETER_RDG_TEXTURE(Texture2D, EyeAdaptationTex)
			SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D, OutColor)
			SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D, OutDepth)
			SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D, OutMotion)
			SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D, OutExposure)
		END_SHADER_PARAMETER_STRUCT()
		static bool ShouldCompilePermutation(const FGlobalShaderPermutationParameters& P) { return IsMetalPlatform(P.Platform) && IsFeatureLevelSupported(P.Platform, ERHIFeatureLevel::SM5); }
	};
	IMPLEMENT_GLOBAL_SHADER(FPrepareCS, "/Plugin/CityUpscale/Private/CityUpscale.usf", "PrepareCS", SF_Compute);

	class FSharpenCS : public FGlobalShader
	{
		DECLARE_GLOBAL_SHADER(FSharpenCS);
		SHADER_USE_PARAMETER_STRUCT(FSharpenCS, FGlobalShader);
		BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
			SHADER_PARAMETER(FIntPoint, OutputSize)
			SHADER_PARAMETER(float, Sharpness)
			SHADER_PARAMETER_RDG_TEXTURE(Texture2D, UpscaledTexture)
			SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D, OutColor)
		END_SHADER_PARAMETER_STRUCT()
		static bool ShouldCompilePermutation(const FGlobalShaderPermutationParameters& P) { return FPrepareCS::ShouldCompilePermutation(P); }
	};
	IMPLEMENT_GLOBAL_SHADER(FSharpenCS, "/Plugin/CityUpscale/Private/CityUpscale.usf", "SharpenCS", SF_Compute);

	class FStretchCS : public FGlobalShader
	{
		DECLARE_GLOBAL_SHADER(FStretchCS);
		SHADER_USE_PARAMETER_STRUCT(FStretchCS, FGlobalShader);
		BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
			SHADER_PARAMETER(FIntPoint, InputMin)
			SHADER_PARAMETER(FIntPoint, InputSize)
			SHADER_PARAMETER(FIntPoint, OutputSize)
			SHADER_PARAMETER(uint32, DebugView)
			SHADER_PARAMETER_RDG_TEXTURE(Texture2D, SceneColorTexture)
			SHADER_PARAMETER_RDG_TEXTURE(Texture2D, SceneDepthTexture)
			SHADER_PARAMETER_RDG_TEXTURE(Texture2D, SceneVelocityTexture)
			SHADER_PARAMETER_SAMPLER(SamplerState, BilinearClamp)
			SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D, OutColor)
		END_SHADER_PARAMETER_STRUCT()
		static bool ShouldCompilePermutation(const FGlobalShaderPermutationParameters& P) { return FPrepareCS::ShouldCompilePermutation(P); }
	};
	IMPLEMENT_GLOBAL_SHADER(FStretchCS, "/Plugin/CityUpscale/Private/CityUpscale.usf", "StretchCS", SF_Compute);

	BEGIN_SHADER_PARAMETER_STRUCT(FScalerPassParameters, )
		RDG_TEXTURE_ACCESS(Color, ERHIAccess::SRVCompute)
		RDG_TEXTURE_ACCESS(Depth, ERHIAccess::SRVCompute)
		RDG_TEXTURE_ACCESS(Motion, ERHIAccess::SRVCompute)
		RDG_TEXTURE_ACCESS(Exposure, ERHIAccess::SRVCompute)
		RDG_TEXTURE_ACCESS(Output, ERHIAccess::UAVCompute)
	END_SHADER_PARAMETER_STRUCT()

	/** Render thread only. The scaler of each view outlives a cut, so that a cut does not cost a new one. */
	TMap<uint32, TSharedPtr<FMacScaler, ESPMode::ThreadSafe>> Scalers;

	class FHistory final : public ITemporalUpscaler::IHistory, public TRefCountingMixin<FHistory>
	{
	public:
		explicit FHistory(TSharedPtr<FMacScaler, ESPMode::ThreadSafe> InScaler) : Scaler(MoveTemp(InScaler)) {}
		virtual const TCHAR* GetDebugName() const override { return UpscalerName; }
		virtual uint64 GetGPUSizeBytes() const override { return Scaler ? uint64(Scaler->OutSize.X) * Scaler->OutSize.Y * 8 : 0; }
		virtual void AddRef() const override { TRefCountingMixin<FHistory>::AddRef(); }
		virtual FReturnedRefCountValue Release() const override { return TRefCountingMixin<FHistory>::Release(); }
		virtual FReturnedRefCountValue GetRefCount() const override { return TRefCountingMixin<FHistory>::GetRefCount(); }
		TSharedPtr<FMacScaler, ESPMode::ThreadSafe> Scaler;
	};

	class FCityUpscaler final : public ITemporalUpscaler
	{
	public:
		virtual const TCHAR* GetDebugName() const override { return UpscalerName; }
		virtual float GetMinUpsampleResolutionFraction() const override { return 1 / 3.f; } // the M4 Pro reports 1 to 3 times
		virtual float GetMaxUpsampleResolutionFraction() const override { return 1; }
		virtual ITemporalUpscaler* Fork_GameThread(const FSceneViewFamily&) const override { return new FCityUpscaler; }
		virtual FOutputs AddPasses(FRDGBuilder& Graph, const FSceneView& View, const FInputs& In) const override;
	};

	ITemporalUpscaler::FOutputs FCityUpscaler::AddPasses(FRDGBuilder& Graph, const FSceneView& View, const FInputs& In) const
	{
		const FIntPoint InSize = In.SceneColor.ViewRect.Size(), OutSize = In.OutputViewRect.Size();
		FGlobalShaderMap* Shaders = GetGlobalShaderMap(View.GetFeatureLevel());
		const ETextureCreateFlags Both = TexCreate_ShaderResource | TexCreate_UAV;
		const auto Texture = [&](FIntPoint Size, EPixelFormat Format, const TCHAR* Name, ETextureCreateFlags Flags) { return Graph.CreateTexture(FRDGTextureDesc::Create2D(Size, Format, FClearValueBinding::None, Flags), Name); };
		FRDGTextureRef Upscaled = Texture(OutSize, PF_FloatRGBA, TEXT("CityUpscale.Output"), Both | TexCreate_RenderTargetable);
		const FRDGTextureRef Velocity = In.SceneVelocity.Texture ? In.SceneVelocity.Texture : FRDGSystemTextures::Get(Graph).Black;

		FOutputs Out;
		const int32 DebugView = Debug.GetValueOnRenderThread();
		const bool bFits = InSize.X <= OutSize.X && InSize.Y <= OutSize.Y && InSize.X * 3 >= OutSize.X && InSize.Y * 3 >= OutSize.Y && InSize.GetMin() >= 32; // below about 4 pixels Metal stops the program instead of refusing
		TSharedPtr<FMacScaler, ESPMode::ThreadSafe> Scaler;
		bool bNew = false;
		if (bFits && DebugView == 0 && !FMacScaler::Failed())
		{
			for (auto It = Scalers.CreateIterator(); It; ++It)
				if (GFrameNumberRenderThread - It.Value()->LastUsed > 60) It.RemoveCurrent();
			TSharedPtr<FMacScaler, ESPMode::ThreadSafe>& Slot = Scalers.FindOrAdd(View.GetViewKey());
			if (!Slot || Slot->InSize != InSize || Slot->OutSize != OutSize)
			{
				Slot = FMacScaler::Make(InSize, OutSize);
				bNew = true;
			}
			if (Slot) Scaler = Slot;
			else Scalers.Remove(View.GetViewKey());
		}
		if (!Scaler)
		{
			FStretchCS::FParameters* P = Graph.AllocParameters<FStretchCS::FParameters>();
			P->InputMin = In.SceneColor.ViewRect.Min;
			P->InputSize = InSize;
			P->OutputSize = OutSize;
			P->DebugView = DebugView;
			P->SceneColorTexture = In.SceneColor.Texture;
			P->SceneDepthTexture = In.SceneDepth.Texture;
			P->SceneVelocityTexture = Velocity;
			P->BilinearClamp = TStaticSamplerState<SF_Bilinear>::GetRHI();
			P->OutColor = Graph.CreateUAV(Upscaled);
			FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("CityUpscale stretch"), TShaderMapRef<FStretchCS>(Shaders), P, FComputeShaderUtils::GetGroupCount(OutSize, 8));
			Out.FullRes = FScreenPassTexture(Upscaled, In.OutputViewRect);
			Out.NewHistory = new FHistory(nullptr);
			return Out;
		}

		FRDGTextureRef Color = Texture(InSize, PF_FloatRGBA, TEXT("CityUpscale.Color"), Both);
		FRDGTextureRef Depth = Texture(InSize, PF_R32_FLOAT, TEXT("CityUpscale.Depth"), Both);
		FRDGTextureRef Motion = Texture(InSize, PF_G16R16F, TEXT("CityUpscale.Motion"), Both);
		FRDGTextureRef Exposure = Texture(FIntPoint(1, 1), PF_R16F, TEXT("CityUpscale.Exposure"), Both);
		{
			FPrepareCS::FParameters* P = Graph.AllocParameters<FPrepareCS::FParameters>();
			P->View = View.ViewUniformBuffer;
			P->InputMin = In.SceneColor.ViewRect.Min;
			P->InputSize = InSize;
			P->PreExposure = In.PreExposure;
			P->ClosestDepth = Closest.GetValueOnRenderThread() != 0;
			P->SceneColorTexture = In.SceneColor.Texture;
			P->SceneDepthTexture = In.SceneDepth.Texture;
			P->SceneVelocityTexture = Velocity;
			P->EyeAdaptationTex = In.EyeAdaptationTexture;
			P->OutColor = Graph.CreateUAV(Color);
			P->OutDepth = Graph.CreateUAV(Depth);
			P->OutMotion = Graph.CreateUAV(Motion);
			P->OutExposure = Graph.CreateUAV(Exposure);
			FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("CityUpscale prepare"), TShaderMapRef<FPrepareCS>(Shaders), P, FComputeShaderUtils::GetGroupCount(InSize, 8));
		}

		// The engine compares only names: the last frame may have been a plain stretch or another scaler, and then ours holds an old picture
		const bool bOurs = In.PrevHistory && static_cast<const FHistory*>(In.PrevHistory.GetReference())->Scaler == Scaler;
		// A paused world keeps no history; as long as our own frames follow each other, that is no reason to start afresh
		const bool bFollows = !bNew && GFrameNumberRenderThread - Scaler->LastUsed <= 1;
		Scaler->LastUsed = GFrameNumberRenderThread;
		FMacScaler::FFrame Frame;
		Frame.Jitter = In.TemporalJitterPixels;
		Frame.bReset = bNew || View.bCameraCut || (!bOurs && !(View.Family->bWorldIsPaused && bFollows));
		Frame.bMiddle = MiddleFrame.GetValueOnRenderThread() != 0;
		Frame.SecondsBetween = View.Family->Time.GetDeltaRealTimeSeconds();
		Frame.VerticalFov = FMath::RadiansToDegrees(2 * FMath::Atan(1 / View.ViewMatrices.GetViewToClip().M[1][1]));
		Frame.NearPlane = View.NearClippingDistance;

		FScalerPassParameters* P = Graph.AllocParameters<FScalerPassParameters>();
		P->Color = Color;
		P->Depth = Depth;
		P->Motion = Motion;
		P->Exposure = Exposure;
		P->Output = Upscaled;
		Graph.AddPass(RDG_EVENT_NAME("CityUpscale scaler %dx%d -> %dx%d", InSize.X, InSize.Y, OutSize.X, OutSize.Y), P, ERDGPassFlags::Compute | ERDGPassFlags::NeverCull,
			[P, Scaler, Frame](FRHICommandListImmediate& RHICmdList) mutable
			{
				Frame.Color = P->Color->GetRHI();
				Frame.Depth = P->Depth->GetRHI();
				Frame.Motion = P->Motion->GetRHI();
				Frame.Exposure = P->Exposure->GetRHI();
				Frame.Output = P->Output->GetRHI();
				Scaler->Submit(RHICmdList, MoveTemp(Frame));
			});

		const float Sharp = FMath::Clamp(Sharpness.GetValueOnRenderThread(), 0.f, 1.f);
		if (Sharp > 0)
		{
			FRDGTextureRef Sharpened = Texture(OutSize, PF_FloatRGBA, TEXT("CityUpscale.Sharpened"), Both | TexCreate_RenderTargetable);
			FSharpenCS::FParameters* S = Graph.AllocParameters<FSharpenCS::FParameters>();
			S->OutputSize = OutSize;
			S->Sharpness = Sharp;
			S->UpscaledTexture = Upscaled;
			S->OutColor = Graph.CreateUAV(Sharpened);
			FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("CityUpscale sharpen"), TShaderMapRef<FSharpenCS>(Shaders), S, FComputeShaderUtils::GetGroupCount(OutSize, 8));
			Upscaled = Sharpened;
		}
		if (Report.GetValueOnRenderThread())
		{
			static double Last = 0;
			if (FPlatformTime::Seconds() - Last > 1)
			{
				Last = FPlatformTime::Seconds();
				const FVector2f Ms = FMacScaler::LastCost();
				UE_LOG(LogCityUpscale, Display, TEXT("%dx%d to %dx%d: scaler %.2f ms, middle frame %.2f ms, reset %d"), InSize.X, InSize.Y, OutSize.X, OutSize.Y, Ms.X, Ms.Y, Frame.bReset);
			}
		}
		Out.FullRes = FScreenPassTexture(Upscaled, In.OutputViewRect);
		Out.NewHistory = new FHistory(Scaler);
		return Out;
	}

	class FCityUpscaleExtension final : public FSceneViewExtensionBase
	{
	public:
		using FSceneViewExtensionBase::FSceneViewExtensionBase;
		virtual void BeginRenderViewFamily(FSceneViewFamily& Family) override
		{
			if (On.GetValueOnGameThread() == 0)
			{
				// Switched off: give the 100 to 340 MB back
				if (bTaken)
				{
					ENQUEUE_RENDER_COMMAND(CityUpscaleOff)([](FRHICommandListImmediate&) { Scalers.Empty(); });
				}
				bTaken = false;
				return;
			}
			const TCHAR* Why = Refuse(Family);
			if (Why != LastWhy)
			{
				// Mirrors and the driver's view take turns, so each answer is written only a few times
				LastWhy = Why;
				if (Written++ < 12) UE_LOG(LogCityUpscale, Display, TEXT("View %s"), Why ? Why : TEXT("taken"));
			}
			if (Why) return;
			Family.SetTemporalUpscalerInterface(new FCityUpscaler);
			bTaken = true;
		}

	private:
		static const TCHAR* Refuse(const FSceneViewFamily& Family)
		{
			if (!FMacScaler::Supported()) return TEXT("left alone: this Mac has no temporal scaler");
			if (FMacScaler::Failed()) return TEXT("left alone: an earlier error");
			if (Family.GetTemporalUpscalerInterface()) return TEXT("left alone: another upscaler is set");
			if (Family.Views.Num() != 1 || !Family.Views[0]) return TEXT("left alone: not one view");
			const FSceneView& V = *Family.Views[0];
			if (V.bIsSceneCapture || V.bIsReflectionCapture || V.bIsPlanarReflection) return TEXT("left alone: mirror or capture");
			if (!V.bIsGameView || !V.State) return TEXT("left alone: not the game's view");
			if (V.AntiAliasingMethod != AAM_TSR && V.AntiAliasingMethod != AAM_TemporalAA) return TEXT("left alone: no temporal smoothing");
			if (V.PrimaryScreenPercentageMethod != EPrimaryScreenPercentageMethod::TemporalUpscale) return TEXT("left alone: no temporal upscaling");
			const FEngineShowFlags& F = Family.EngineShowFlags;
			if (!F.PostProcessing || !F.AntiAliasing || !F.TemporalAA || !F.ScreenPercentage || F.VisualizeBuffer || F.VisualizeSSS || F.PathTracing) return TEXT("left alone: a special picture");
			return nullptr;
		}
		const TCHAR* LastWhy = TEXT("");
		int32 Written = 0;
		bool bTaken = false;
	};
}

class FCityUpscaleModule final : public IModuleInterface
{
public:
	virtual void StartupModule() override
	{
		AddShaderSourceDirectoryMapping(TEXT("/Plugin/CityUpscale"), FPaths::Combine(IPluginManager::Get().FindPlugin(TEXT("CityUpscale"))->GetBaseDir(), TEXT("Shaders")));
		Handle = FCoreDelegates::GetOnPostEngineInit().AddLambda([this] { Extension = FSceneViewExtensions::NewExtension<FCityUpscaleExtension>(); });
		// The engine's Metal textures and queue go away before this module does
		ExitHandle = FCoreDelegates::OnEnginePreExit.AddRaw(this, &FCityUpscaleModule::Stop);
	}
	virtual void ShutdownModule() override
	{
		FCoreDelegates::GetOnPostEngineInit().Remove(Handle);
		FCoreDelegates::OnEnginePreExit.Remove(ExitHandle);
		Stop();
	}

private:
	void Stop()
	{
		if (!Extension) return;
		Extension.Reset();
		ENQUEUE_RENDER_COMMAND(CityUpscaleStop)([](FRHICommandListImmediate&) { Scalers.Empty(); });
		FlushRenderingCommands();
		FMacScaler::Drain();
	}
	TSharedPtr<FCityUpscaleExtension, ESPMode::ThreadSafe> Extension;
	FDelegateHandle Handle, ExitHandle;
};

IMPLEMENT_MODULE(FCityUpscaleModule, CityUpscale)
