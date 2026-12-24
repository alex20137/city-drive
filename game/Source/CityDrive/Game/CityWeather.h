// Sun, sky, fog, street lamps, wet roads and rain, in four presets.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CityWeather.generated.h"

class UCityDriveAssets;
class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class UInstancedStaticMeshComponent;
class UPostProcessComponent;
class USkyAtmosphereComponent;
class USkyLightComponent;
class USpotLightComponent;
class UVolumetricCloudComponent;

UENUM(BlueprintType, meta = (ScriptName = "CityWeatherPreset"))  // Python drops the E and A, so without this the class and the enum share a name
enum class ECityWeather : uint8
{
	Clear,
	Rain,
	Dusk,
	NightFog UMETA(DisplayName = "Night fog"),
};

UCLASS()
class CITYDRIVE_API ACityWeather : public AActor
{
	GENERATED_BODY()

public:
	ACityWeather();

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weather")
	ECityWeather Preset = ECityWeather::Clear;

	/** Night fog only: the distance at which contrast falls to 5%. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weather", meta = (ClampMin = "15", ClampMax = "2000", Units = "m"))
	float FogVisibilityMetres = 60.f;

	/** Correct this if a post at the visibility distance is clearly easier or harder to see than it should be. See SETUP.md. */
	UPROPERTY(EditAnywhere, Category = "Weather", AdvancedDisplay)
	float FogDensityScale = 1.f;

	/** Shows the street as a good camera would: deeper shade, bright skies that may burn out, a little grain and darker corners. Off: as the eye sees it. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weather")
	bool bCameraLook = true;

	/** The way the light travels. -20 puts the sun in the west-south-west (compass bearing 250), as in the scene builder's previews. */
	UPROPERTY(EditAnywhere, Category = "Weather", AdvancedDisplay)
	float SunYaw = -20.f;

	UFUNCTION(BlueprintCallable, Category = "Weather")
	void SetWeather(ECityWeather NewPreset, float NewFogVisibilityMetres = 60.f);

	/** Light from a white pixel on the car's displays, which dim as it gets darker outside. */
	float ScreenBrightness() const;

	bool NeedsHeadlights() const { return Preset != ECityWeather::Clear; }

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	void Apply();
	void MakeLamps();
	USpotLightComponent* MakeLamp(const FVector& Place);
	void MakeRain();
	void ShadeNearestLamps(const FVector& From);
	void MoveStreetLamps(const FVector& From);
	void MoveRain(const FTransform& Car, float DeltaSeconds);

	UPROPERTY(VisibleAnywhere, Category = "Weather")
	TObjectPtr<UDirectionalLightComponent> Sun;

	UPROPERTY(VisibleAnywhere, Category = "Weather")
	TObjectPtr<USkyAtmosphereComponent> Sky;

	UPROPERTY(VisibleAnywhere, Category = "Weather")
	TObjectPtr<USkyLightComponent> SkyLight;

	UPROPERTY(VisibleAnywhere, Category = "Weather")
	TObjectPtr<UExponentialHeightFogComponent> Fog;

	UPROPERTY(VisibleAnywhere, Category = "Weather")
	TObjectPtr<UVolumetricCloudComponent> Clouds;

	UPROPERTY(VisibleAnywhere, Category = "Weather")
	TObjectPtr<UPostProcessComponent> Exposure;

	UPROPERTY(Transient)
	TObjectPtr<UCityDriveAssets> Assets;

	UPROPERTY(Transient)
	TArray<TObjectPtr<USpotLightComponent>> Lamps;

	/** In the whole city: a few lights that always hang in the lamps nearest to the car. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<USpotLightComponent>> StreetLamps;

	UPROPERTY(Transient)
	TObjectPtr<UInstancedStaticMeshComponent> Rain;

	TArray<FVector> Drops;
	TArray<FTransform> DropPoses;
	float SinceLampCheck = 1.f;
};
