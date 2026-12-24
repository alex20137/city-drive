#include "Game/CityMirrors.h"

#include "Bridge/CityCoords.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Scene.h"
#include "Engine/TextureRenderTarget2D.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
	// Measured in unreal/tools/assets/ego_car.py: centre of the glass and the direction the driver sees in it
	// (metres, x forward, y left, z up; the inside mirror looks a little higher, so that the horizon is in it), size of the glass, and its radius of curvature (0 for flat).
	// The door mirrors are set as a driving school sets them: a narrow strip of the car's own side at the inner edge.
	struct FMirror { double X, Y, Z, LookX, LookY, LookZ, Width, Height, Radius; int32 Pixels; };
	constexpr FMirror Mirrors[3] = {
		{.605, .985, 1.005, -1, .115, -.035, .168, .112, 1.4, 320},
		{.605, -.985, 1.005, -1, -.115, -.035, .168, .112, 1.4, 320},
		{.405, 0, 1.305, -2.25, 0, -.04, .232, .060, 0, 512},
	};
	constexpr int32 Inside = 2;
	constexpr float TailCm = 245.f;  // the inside mirror sees nothing nearer than the rear window; the car itself is a picture

	TAutoConsoleVariable<float> MirrorScale(TEXT("City.MirrorRate"), 1.f, TEXT("Factor on the number of mirror pictures per second; 0 stops the mirrors."));
}

void UCityMirrors::Setup(UStaticMeshComponent* const (&Glass)[3], const FVector& EyeCm, UMaterialInterface* Material, const TArray<UStaticMeshComponent*>& Side)
{
	if (!Material || Cameras.Num() > 0) return;
	TInlineComponentArray<UPrimitiveComponent*> Own(GetOwner());
	for (int32 I = 0; I < 3; ++I)
	{
		const FMirror& M = Mirrors[I];
		const citybridge::Vec3 C = citybridge::simToUnreal(M.X, M.Y, M.Z);
		const FVector Centre(C.x, C.y, C.z);
		const citybridge::Vec3 L = citybridge::simToUnreal(M.LookX, M.LookY, M.LookZ);
		const FVector Look = FVector(L.x, L.y, L.z).GetSafeNormal();
		Yaws[I] = static_cast<float>((Centre - EyeCm).Rotation().Yaw);

		UTextureRenderTarget2D* Target = UKismetRenderingLibrary::CreateRenderTarget2D(this, M.Pixels, FMath::RoundToInt32(M.Pixels * M.Height / M.Width), RTF_RGBA16f);
		USceneCaptureComponent2D* Camera = NewObject<USceneCaptureComponent2D>(GetOwner());
		Camera->SetupAttachment(this);
		Camera->TextureTarget = Target;
		// A flat mirror is a window seen from where the mirror folds the eye over to. A convex one adds twice its own arc and is seen from the glass.
		const double Distance = FVector::Dist(EyeCm, Centre);
		const double Facing = FMath::Sqrt(FMath::Max(0.0, (1.0 + FVector::DotProduct(Look, (EyeCm - Centre).GetSafeNormal())) / 2.0));
		if (M.Radius > 0)
		{
			Camera->SetRelativeLocationAndRotation(Centre, Look.Rotation());
			Camera->FOVAngle = static_cast<float>(FMath::RadiansToDegrees(M.Width * 100.0 * Facing / Distance + 2.0 * M.Width / M.Radius));
			for (UPrimitiveComponent* Part : Own)
				if (!Side.Contains(Part)) Camera->HideComponent(Part);
		}
		else
		{
			Camera->SetRelativeLocationAndRotation(Centre - Look * Distance, Look.Rotation());
			Camera->FOVAngle = static_cast<float>(FMath::RadiansToDegrees(2.0 * FMath::Atan(M.Width * 100.0 * Facing / 2.0 / Distance)));
			Camera->bOverride_CustomNearClippingPlane = true;
			Camera->CustomNearClippingPlane = TailCm;
			Camera->HiddenActors.Add(GetOwner());
		}
		// Light before exposure, so that the glass is exposed together with everything else on screen.
		Camera->CaptureSource = SCS_SceneColorHDRNoAlpha;
		Camera->bCaptureEveryFrame = false;
		Camera->bCaptureOnMovement = false;
		Camera->bAlwaysPersistRenderingState = true;
		Camera->MaxViewDistanceOverride = 40000.f;
		Camera->LODDistanceFactor = 2.f;
		// What nobody can see in a picture this small.
		Camera->ShowFlags.SetMotionBlur(false);
		Camera->ShowFlags.SetVolumetricFog(false);
		Camera->ShowFlags.SetCloud(false);  // a third of the cost of the whole picture
		Camera->ShowFlags.SetAmbientOcclusion(false);
		Camera->ShowFlags.SetContactShadows(false);
		Camera->ShowFlags.SetScreenSpaceReflections(false);
		Camera->ShowFlags.SetTemporalAA(false);
		Camera->ShowFlags.SetBloom(false);
		Camera->ShowFlags.SetEyeAdaptation(false);
		// Lumen for three more views would cost more than the mirrors are worth; sun, sky light and lamps remain.
		Camera->PostProcessSettings.bOverride_DynamicGlobalIlluminationMethod = true;
		Camera->PostProcessSettings.DynamicGlobalIlluminationMethod = EDynamicGlobalIlluminationMethod::None;
		Camera->PostProcessSettings.bOverride_ReflectionMethod = true;
		Camera->PostProcessSettings.ReflectionMethod = EReflectionMethod::None;
		Camera->RegisterComponent();
		Cameras.Add(Camera);
		Targets.Add(Target);

		UMaterialInstanceDynamic* Image = UMaterialInstanceDynamic::Create(Material, this);
		Image->SetTextureParameterValue(TEXT("Reflection"), Target);
		Image->SetScalarParameterValue(TEXT("Inside"), I == Inside ? 1.f : 0.f);
		if (Glass[I]) Glass[I]->SetMaterial(0, Image);
		Images.Add(Image);
	}
}

void UCityMirrors::Update(float DeltaSeconds, float PicturesPerSecond, float HeadYaw, float ViewAngle, float CabinLight, float Water)
{
	PicturesPerSecond *= MirrorScale.GetValueOnGameThread();
	if (Cameras.IsEmpty() || PicturesPerSecond <= 0.f) return;
	Images[Inside]->SetScalarParameterValue(TEXT("CabinLight"), CabinLight);
	for (UMaterialInstanceDynamic* Image : Images) Image->SetScalarParameterValue(TEXT("Water"), Water);
	// The straight view shows the left and the inside mirror; the right one is taken only when the driver looks that way.
	bool bSeen[3];
	int32 Seen = 0;
	for (int32 I = 0; I < 3; ++I) Seen += bSeen[I] = FMath::Abs(FMath::FindDeltaAngleDegrees(HeadYaw, Yaws[I])) < ViewAngle / 2.f + (I == Inside ? 12.f : 6.f);
	if (Seen == 0) return;
	const float Interval = 1.f / (PicturesPerSecond * Seen);
	Waited = FMath::Min(Waited + DeltaSeconds, 2.f * Interval);  // when frames are slow, the mirrors slow down too
	if (Waited < Interval) return;
	Waited -= Interval;
	do Next = (Next + 1) % Cameras.Num(); while (!bSeen[Next]);
	Cameras[Next]->CaptureSceneDeferred();
}
