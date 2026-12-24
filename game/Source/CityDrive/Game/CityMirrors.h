// The three mirrors: one scene capture each, taken in turn so that at most one runs per frame, and only of mirrors that are in the picture.
#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "CityMirrors.generated.h"

class UMaterialInstanceDynamic;
class UMaterialInterface;
class USceneCaptureComponent2D;
class UStaticMeshComponent;
class UTextureRenderTarget2D;

UCLASS()
class CITYDRIVE_API UCityMirrors : public USceneComponent
{
	GENERATED_BODY()

public:
	/** Glass meshes in the order left, right, centre; EyeCm is the driver's eye in the car; Side: what the door mirrors show of the car itself. */
	void Setup(UStaticMeshComponent* const (&Glass)[3], const FVector& EyeCm, UMaterialInterface* Material, const TArray<UStaticMeshComponent*>& Side);

	/** Call once per frame, after the car has moved. HeadYaw and ViewAngle (degrees) say which mirrors the driver sees; CabinLight is the light of the sky inside the car, Water how wet the glass is, 0 to 1. */
	void Update(float DeltaSeconds, float PicturesPerSecond, float HeadYaw, float ViewAngle, float CabinLight, float Water);

private:
	UPROPERTY(Transient)
	TArray<TObjectPtr<USceneCaptureComponent2D>> Cameras;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextureRenderTarget2D>> Targets;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> Images;

	float Yaws[3] = {};  // where each mirror is, seen from the driver
	int32 Next = 0;
	float Waited = 0.f;
};
