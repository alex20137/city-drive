// The glass of the learner's car: reflection of the dashboard, dust, tint, rain drops, and the wipers that clear them.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "CityCabin.generated.h"

class ACityWeather;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMeshComponent;
struct FCityPart;

UCLASS()
class CITYDRIVE_API UCityCabin : public UActorComponent
{
	GENERATED_BODY()

public:
	/** Call for every part of the car as it is made. Parts that are neither glass nor wiper are ignored. */
	void Add(UStaticMeshComponent* Mesh, const FCityPart& Part);

	/** Call once per frame. */
	void Update(float DeltaSeconds);

	/** How wet the glass is, 0 to 1. */
	float Wet() const { return Water; }

	/** Materials made by Content/Python/import_cabin.py, or Otherwise if that has not run. */
	static UMaterialInterface* Material(const TCHAR* Name, UMaterialInterface* Otherwise = nullptr);

private:
	struct FPane { UStaticMeshComponent* Mesh; UMaterialInterface* Dry; UMaterialInstanceDynamic* Wet; };
	struct FWiper { UStaticMeshComponent* Mesh = nullptr; const FCityPart* Part = nullptr; };

	void Show(bool bWet);

	TArray<FPane> Panes;
	FWiper Wipers[2];

	UPROPERTY(Transient)
	TArray<TObjectPtr<UObject>> Held;  // keeps the materials above alive

	TWeakObjectPtr<ACityWeather> Weather;
	float Phase = 0.f;    // seconds since the wipers set off
	int32 Cycle = 0;
	float Water = 0.f;    // 0 dry .. 1 as wet as it gets
	float Clock = 0.f;
	bool bShownWet = false;
};
