// Joins the generated city to the game: with -City=bucuresti or -City=milano it opens Content/Data/<city>.tiles, keeps the picture dark
// until the streets round the car stand, and then tells the loader every frame where the car is.
// For measurements: -StreamLog=<file.csv> writes down every frame, see unreal/tools/citystream/frames.py.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CityStreamHost.generated.h"

UCLASS(NotPlaceable, Transient)
class CITYDRIVE_API ACityStreamHost : public AActor
{
	GENERATED_BODY()

public:
	ACityStreamHost();
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Why) override;

	/** False when the game was started without a whole city, or its picture file is missing. */
	bool Open();

private:
	FVector2D Last = FVector2D::ZeroVector, Speed = FVector2D::ZeroVector;
	void Note();

	FString LogFile, Rows;
	double Began = 0, LastFrame = 0, FirstFrame = 0;
	bool bPlaced = false, bDark = true;
};
