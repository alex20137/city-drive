#include "Game/CityWeather.h"

#include "Bridge/DriveSession.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/StaticMesh.h"
#include "Game/CityDriveAssets.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Stream/CityStreamer.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"

namespace
{
	// Brightness is relative, not physical: the imported lamps glow at about 1 to 25 units, so the midday sun is set to
	// 10 instead of 100,000 lux. ExposureLow and ExposureHigh are EV100 limits for that scale, ExposureBias is stops on top.
	// Night is held at one exposure: a camera free to adapt turns a dark street, and fog above all, into daylight.
	struct FPreset
	{
		float SunHeight, SunStrength;
		FLinearColor SunColour;
		float SkyStrength, Haze, VisibilityMetres, Wetness, ExposureLow, ExposureHigh, ExposureBias;
		float Evening;  // share of the lit rooms' full glow
		float ScreenLevel;                  // light from a white pixel of the car's displays
		float Headlights, HeadlightInAir;   // candelas on the lamps' scale, and how much of it the air in front lights up
		int32 LampShadows;                  // the nearest street lamps that also cast shadows
		bool bLamps, bRain;
	};
	const FPreset Presets[] = {
		/* Clear     */ {38.f, 10.f, FLinearColor(1.f, 1.f, 1.f), 1.5f, .5f, 9000.f, 0.f, 1.5f, 4.f, 1.f, 0.f, .8f, 300.f, 0.f, 0, false, false},
		/* Rain      */ {30.f, 1.5f, FLinearColor(.86f, .92f, 1.f), 1.6f, 4.f, 1200.f, .9f, -.8f, 2.f, 1.05f, .45f, .35f, 70.f, .05f, 0, false, true},
		/* Dusk      */ {3.5f, 4.f, FLinearColor(1.f, .82f, .62f), 1.5f, 1.3f, 5000.f, 0.f, -1.4f, 0.f, 1.15f, .4f, .25f, 40.f, 0.f, 2, true, false},
		/* Night fog */ {35.f, .008f, FLinearColor(.62f, .74f, 1.f), .7f, 1.f, 0.f, .35f, -2.8f, -2.8f, 0.f, .05f, .06f, 200.f, .03f, 4, true, false},
	};
	constexpr float LampCandelas = 45.f;    // about 0.6 units of light on the road under a head 8.3 m up
	constexpr int32 StreetLampCount = 20;   // beyond them only the lens glows
	constexpr float LampReach = 8000.f;     // a lamp farther than this lights nothing; it fades out over the last quarter
	constexpr int32 DropCount = 700;
	const FVector RainBox(1400.0, 1400.0, 700.0);

	// City.Weather clear|rain|dusk|nightfog, so that one test run can show all four from the same place.
	FAutoConsoleCommandWithWorldAndArgs WeatherCommand(TEXT("City.Weather"), TEXT("clear, rain, dusk or nightfog"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateStatic([](const TArray<FString>& Args, UWorld* World) {
			const TCHAR* const Names[] = {TEXT("clear"), TEXT("rain"), TEXT("dusk"), TEXT("nightfog")};
			ACityWeather* Weather = Cast<ACityWeather>(UGameplayStatics::GetActorOfClass(World, ACityWeather::StaticClass()));
			for (int32 I = 0; Weather && Args.Num() > 0 && I < 4; ++I)
				if (Args[0] == Names[I]) Weather->SetWeather(static_cast<ECityWeather>(I), Weather->FogVisibilityMetres);
		}));
}

ACityWeather::ACityWeather()
{
	PrimaryActorTick.bCanEverTick = true;

	Sun = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Sun"));
	SetRootComponent(Sun);
	Sun->SetMobility(EComponentMobility::Movable);
	Sun->bAtmosphereSunLight = true;

	Sky = CreateDefaultSubobject<USkyAtmosphereComponent>(TEXT("Sky"));
	Sky->SetupAttachment(Sun);

	SkyLight = CreateDefaultSubobject<USkyLightComponent>(TEXT("SkyLight"));
	SkyLight->SetupAttachment(Sun);
	SkyLight->SetMobility(EComponentMobility::Movable);
	SkyLight->bRealTimeCapture = true;

	Fog = CreateDefaultSubobject<UExponentialHeightFogComponent>(TEXT("Fog"));
	Fog->SetupAttachment(Sun);

	Clouds = CreateDefaultSubobject<UVolumetricCloudComponent>(TEXT("Clouds"));
	Clouds->SetupAttachment(Sun);
	Clouds->SetMaterial(LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst.m_SimpleVolumetricCloud_Inst")));

	Exposure = CreateDefaultSubobject<UPostProcessComponent>(TEXT("Exposure"));
	Exposure->SetupAttachment(Sun);
	Exposure->bUnbound = true;
}

void ACityWeather::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Apply();
}

void ACityWeather::BeginPlay()
{
	Super::BeginPlay();
	Assets = UCityDriveAssets::Load();
	MakeLamps();
	MakeRain();
	Apply();
}

void ACityWeather::SetWeather(ECityWeather NewPreset, float NewFogVisibilityMetres)
{
	Preset = NewPreset;
	FogVisibilityMetres = FMath::Clamp(NewFogVisibilityMetres, 15.f, 2000.f);
	Apply();
}

void ACityWeather::Apply()
{
	const FPreset& P = Presets[static_cast<int32>(Preset)];
	const bool bNightFog = Preset == ECityWeather::NightFog;
	const float Visibility = bNightFog ? FogVisibilityMetres : P.VisibilityMetres;

	Sun->SetWorldRotation(FRotator(-P.SunHeight, SunYaw, 0.f));
	Sun->SetIntensity(P.SunStrength);
	Sun->SetLightColor(P.SunColour);
	Sun->SetAtmosphereSunLight(true);
	SkyLight->SetIntensity(P.SkyStrength);
	Sky->SetMieScatteringScale(0.003996f * P.Haze);  // the first number is the engine's default

	Fog->SetFogDensity(static_cast<float>(citybridge::fogDensityForVisibility(Visibility)) * FogDensityScale);
	Fog->SetFogHeightFalloff(0.02f);  // almost the same density from the road to the rooftops
	// In clear air the sky already has its own haze; fog on top of it would darken the horizon.
	Fog->SetFogCutoffDistance(Preset == ECityWeather::Clear || Preset == ECityWeather::Dusk ? 150000.f : 0.f);
	// At night the far fog has its own dim colour. Left to the sky's ambient light it glows like an overcast noon.
	const UExponentialHeightFogComponent* Usual = GetDefault<UExponentialHeightFogComponent>();
	Fog->SetFogInscatteringColor(bNightFog ? FLinearColor(.0035f, .0042f, .006f) : Usual->FogInscatteringLuminance);
	Fog->SetSkyAtmosphereAmbientContributionColorScale(bNightFog ? FLinearColor::Black : Usual->SkyAtmosphereAmbientContributionColorScale);
	// No fog between the driver's eye and the windscreen or bonnet: it begins past the nose of the car.
	Fog->SetStartDistance(P.bRain || bNightFog ? 300.f : 0.f);
	Fog->SetVolumetricFogStartDistance(280.f);
	Fog->SetVolumetricFogNearFadeInDistance(250.f);
	Sun->SetVolumetricScatteringIntensity(bNightFog ? .3f : 1.f);
	SkyLight->SetVolumetricScatteringIntensity(bNightFog ? .15f : 1.f);
	// A short shadow where a thing meets the ground (wheels, feet), so that it does not seem to float.
	Sun->ContactShadowLengthInWS = true;
	Sun->ContactShadowLength = 45.f;
	Sun->MarkRenderStateDirty();
	Fog->SetVolumetricFog(P.bRain || bNightFog);  // it costs time and shows nothing in clear air
	Clouds->SetVisibility(!bNightFog);
	Fog->SetVolumetricFogDistance(FMath::Clamp(Visibility * 300.f, 6000.f, 20000.f));
	Fog->SetVolumetricFogScatteringDistribution(bNightFog ? 0.6f : 0.2f);
	Fog->SetVolumetricFogAlbedo(FColor(235, 238, 242));

	FPostProcessSettings& S = Exposure->Settings;
	S.bOverride_AutoExposureMethod = true;
	S.AutoExposureMethod = AEM_Histogram;
	S.bOverride_AutoExposureMinBrightness = true;
	S.AutoExposureMinBrightness = P.ExposureLow;
	S.bOverride_AutoExposureMaxBrightness = true;
	S.AutoExposureMaxBrightness = P.ExposureHigh;
	S.bOverride_AutoExposureBias = true;
	S.AutoExposureBias = P.ExposureBias;
	// The eye, and the camera of a phone, see into the shade while the street is sunny. The light in the shade was right (three stops below the sun),
	// but the engine's film curve printed it as black: 40 to 60 % of a street in shade lay below 40 of 255, in a photograph it is 3 %.
	const bool bSunny = Preset == ECityWeather::Clear;
	S.bOverride_FilmToe = S.bOverride_FilmSlope = true;
	S.FilmToe = bSunny ? .45f : .55f;    // the second number is the engine's own
	S.FilmSlope = bSunny ? .8f : .88f;
	S.bOverride_LocalExposureShadowContrastScale = true;
	S.LocalExposureShadowContrastScale = bSunny ? .62f : 1.f;
	S.bOverride_LocalExposureHighlightContrastScale = true;
	S.LocalExposureHighlightContrastScale = Preset != ECityWeather::Clear || bCameraLook ? 1.f : .85f;
	// The air already warms the sunlight; a camera's white balance takes most of that out again. Lower is cooler here.
	S.bOverride_WhiteTemp = true;
	S.WhiteTemp = Preset == ECityWeather::Clear ? 5900.f : 6500.f;
	S.bOverride_FilmGrainIntensity = true;
	S.FilmGrainIntensity = bCameraLook ? .18f : 0.f;
	S.bOverride_VignetteIntensity = true;
	S.VignetteIntensity = bCameraLook ? .35f : 0.f;
	S.bOverride_SceneFringeIntensity = true;
	S.SceneFringeIntensity = bCameraLook ? .12f : 0.f;
	S.bOverride_BloomIntensity = true;
	S.BloomIntensity = bNightFog ? .9f : bCameraLook ? .55f : .4f;  // at night the lamps get halos
	S.bOverride_ColorSaturation = true;
	S.ColorSaturation = bCameraLook ? FVector4(1.1, 1.1, 1.1, 1.0) : FVector4(1.0, 1.0, 1.0, 1.0);
	S.bOverride_ColorContrast = true;
	S.ColorContrast = bCameraLook ? FVector4(1.1, 1.1, 1.1, 1.0) : FVector4(1.0, 1.0, 1.0, 1.0);
	S.bOverride_MotionBlurAmount = true;
	S.MotionBlurAmount = 0.f;

	for (USpotLightComponent* Lamp : Lamps) Lamp->SetVisibility(P.bLamps);
	for (USpotLightComponent* Lamp : StreetLamps) Lamp->SetVisibility(P.bLamps);
	if (Rain) Rain->SetVisibility(P.bRain);
	if (Assets && Assets->WeatherParameters) UKismetMaterialLibrary::SetScalarParameterValue(this, Assets->WeatherParameters, TEXT("Wetness"), P.Wetness);
	if (Assets && Assets->WeatherParameters) UKismetMaterialLibrary::SetScalarParameterValue(this, Assets->WeatherParameters, TEXT("Evening"), P.Evening);
}

float ACityWeather::ScreenBrightness() const
{
	return Presets[static_cast<int32>(Preset)].ScreenLevel;
}

USpotLightComponent* ACityWeather::MakeLamp(const FVector& Place)
{
	USpotLightComponent* Lamp = NewObject<USpotLightComponent>(this);
	Lamp->SetMobility(EComponentMobility::Movable);
	Lamp->SetWorldLocationAndRotation(Place, FRotator(-90.f, 0.f, 0.f));
	Lamp->SetIntensityUnits(ELightUnits::Candelas);
	Lamp->SetIntensity(LampCandelas);
	Lamp->SetLightColor(FLinearColor(1.f, .74f, .45f));
	Lamp->SetInnerConeAngle(30.f);
	Lamp->SetOuterConeAngle(72.f);
	Lamp->SetAttenuationRadius(2600.f);
	Lamp->SetCastShadows(false);
	Lamp->MaxDrawDistance = LampReach;
	Lamp->MaxDistanceFadeRange = LampReach / 4;
	Lamp->ContactShadowLengthInWS = true;
	Lamp->ContactShadowLength = 35.f;
	Lamp->RegisterComponent();
	return Lamp;
}

void ACityWeather::MakeLamps()
{
	if (!Assets || Lamps.Num() > 0) return;
	for (const FVector& Head : Assets->LampHeads) Lamps.Add(MakeLamp(Head - FVector(0, 0, 6)));
}

void ACityWeather::MoveStreetLamps(const FVector& From)
{
	const UCityStreamer* City = GetWorld()->GetSubsystem<UCityStreamer>();
	if (!City || !City->IsOpen()) return;
	if (!City->HasSquare())
		for (USpotLightComponent* Lamp : Lamps) Lamp->SetVisibility(false);
	TArray<FVector> Wanted = City->LampsNear(From, StreetLampCount);
	// A light stays where it is as long as its lamp is among the nearest, so that nothing flickers.
	TArray<USpotLightComponent*> Free;
	for (USpotLightComponent* Lamp : StreetLamps)
	{
		const int32 At = Wanted.IndexOfByPredicate([Lamp](const FVector& P) { return FVector::DistSquared(P, Lamp->GetComponentLocation()) < 1; });
		if (At == INDEX_NONE) Free.Add(Lamp);
		else { Wanted.RemoveAtSwap(At); Lamp->SetVisibility(true); }
	}
	for (const FVector& Place : Wanted)
	{
		if (Free.IsEmpty()) { StreetLamps.Add(MakeLamp(Place)); continue; }
		USpotLightComponent* Lamp = Free.Pop(EAllowShrinking::No);
		Lamp->SetWorldLocation(Place);
		Lamp->SetVisibility(true);
	}
	for (USpotLightComponent* Lamp : Free) Lamp->SetVisibility(false);
}

void ACityWeather::ShadeNearestLamps(const FVector& From)
{
	TArray<USpotLightComponent*> Sorted;
	for (USpotLightComponent* Lamp : Lamps) Sorted.Add(Lamp);
	for (USpotLightComponent* Lamp : StreetLamps) Sorted.Add(Lamp);
	Sorted.Sort([&From](const USpotLightComponent& A, const USpotLightComponent& B) {
		return FVector::DistSquared(A.GetComponentLocation(), From) < FVector::DistSquared(B.GetComponentLocation(), From);
	});
	for (int32 I = 0; I < Sorted.Num(); ++I) Sorted[I]->SetCastShadows(I < Presets[static_cast<int32>(Preset)].LampShadows);
}

void ACityWeather::MakeRain()
{
	if (!Assets || !Assets->RainMaterial || Rain) return;
	Rain = NewObject<UInstancedStaticMeshComponent>(this);
	Rain->SetMobility(EComponentMobility::Movable);
	Rain->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder")));
	Rain->SetMaterial(0, Assets->RainMaterial);
	Rain->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Rain->SetCastShadow(false);
	Rain->RegisterComponent();
	FRandomStream Random(5);
	for (int32 I = 0; I < DropCount; ++I) Drops.Add(FVector(Random.FRand(), Random.FRand(), Random.FRand()) * RainBox);
	DropPoses.Init(FTransform(FQuat::Identity, FVector(0, 0, -50000), FVector(0.001)), DropCount);
	Rain->AddInstances(DropPoses, false, true, false);
}

void ACityWeather::MoveRain(const FTransform& Car, float DeltaSeconds)
{
	const FVector Corner = Car.GetLocation() - FVector(RainBox.X / 2, RainBox.Y / 2, 50);
	const auto Wrap = [](double V, double Size) { V = FMath::Fmod(V, Size); return V < 0 ? V + Size : V; };
	for (int32 I = 0; I < Drops.Num(); ++I)
	{
		FVector& D = Drops[I];
		D.Z = Wrap(D.Z - 850.0 * DeltaSeconds, RainBox.Z);
		// Drops keep their place in the world while the box around them follows the car.
		const FVector At = Corner + FVector(Wrap(D.X - Corner.X, RainBox.X), Wrap(D.Y - Corner.Y, RainBox.Y), D.Z);
		const FVector In = Car.InverseTransformPosition(At);
		const bool bInCabin = FMath::Abs(In.X) < 220 && FMath::Abs(In.Y) < 95 && In.Z < 155;
		DropPoses[I] = FTransform(FQuat::Identity, bInCabin ? FVector(0, 0, -50000) : At, FVector(0.002, 0.002, 0.22));
	}
	Rain->BatchUpdateInstancesTransforms(0, DropPoses, true, true, true);
}

void ACityWeather::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const APawn* Car = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!Car) return;
	const FPreset& P = Presets[static_cast<int32>(Preset)];
	// The car's own headlights, as strong as this light calls for: full strength at dusk burns the cars ahead white.
	TInlineComponentArray<USpotLightComponent*> Own(Car);
	for (USpotLightComponent* Light : Own)
	{
		if (Light->Intensity <= 0.f) continue;  // no beam shape, so the car left it dark
		if (Light->Intensity != P.Headlights) Light->SetIntensity(P.Headlights);
		if (Light->VolumetricScatteringIntensity != P.HeadlightInAir) Light->SetVolumetricScatteringIntensity(P.HeadlightInAir);
		// A lamp this close to the eye hides its own shadows from the driver; drawing them costs time and shows nothing.
		if (Light->CastShadows) Light->SetCastShadows(false);
	}
	if (P.bRain && Rain) MoveRain(Car->GetActorTransform(), DeltaSeconds);
	SinceLampCheck += DeltaSeconds;
	if (P.bLamps && SinceLampCheck > 0.5f)
	{
		SinceLampCheck = 0.f;
		MoveStreetLamps(Car->GetActorLocation());
		ShadeNearestLamps(Car->GetActorLocation());
	}
}
