// The learner's instruments and centre screen, drawn live on the car's two displays.
#pragma once

#include "CoreMinimal.h"
#include "Bridge/DriveSession.h"
#include "Components/ActorComponent.h"
#include "Game/CityNavigation.h"
#include "Game/CityText.h"
#include "CityDashboard.generated.h"

class UCanvas;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMeshComponent;
class UTextureRenderTarget2D;

UCLASS()
class CITYDRIVE_API UCityDashboard : public UActorComponent
{
	GENERATED_BODY()

public:
	void Setup(UStaticMeshComponent* Instruments, UStaticMeshComponent* Centre, UMaterialInterface* Material);
	/** Brightness is the light a white pixel gives off, on the scale of the scene. */
	void Update(const citybridge::DriveSession& Drive, bool bLights, float Brightness, float DeltaSeconds);

private:
	/** Draws on a display: first what lies under (or the dark ground), then letters, then strokes. */
	void Paint(UTextureRenderTarget2D* Target, int32 Display, const UTextureRenderTarget2D* Under, TFunctionRef<void(UCanvas&, CityText::FStrokes&)> Draw);
	void DrawInstruments(UCanvas& Canvas, CityText::FStrokes& Strokes, const citybridge::EgoView& Ego, double LimitKmh, bool bLights) const;

	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> Face;  // the dials without hands

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextureRenderTarget2D>> Targets;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> Pictures;

	FCityNavigation Navigation;
	FString Last[2];  // what each display shows now
	double Power = 0;
	int32 FaceDraws = 0;
	float Waited = 1.f;
};
