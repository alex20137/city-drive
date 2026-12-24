// Developer tool: moves the car along a route through the generated city at a fixed speed and writes down what every frame took.
// -City=<file.tiles> -Route=<file> [-Kmh=50] [-Minutes=4] [-From=<metres along the route>] [-Log=<file.csv>] [-Shots=.. -ShotName=..]
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CityStreamRun.generated.h"

UCLASS(NotPlaceable, Transient)
class CITYDRIVE_API ACityStreamRun : public AActor
{
	GENERATED_BODY()

public:
	ACityStreamRun();
	virtual void Tick(float DeltaSeconds) override;

	/** Reads the command line. False when no such run was asked for. */
	bool Read();

private:
	FTransform At(double Metres) const;
	void Report();

	struct FFrame { float T, Frame, Game, Render, Gpu, Stream; int32 Copies, Parts, Waiting, Hole, Memory; };
	TArray<FVector2D> Way;
	TArray<double> Along;
	TArray<FFrame> Frames;
	TArray<double> Shots;
	FString Name = TEXT("stream"), LogFile;
	double Speed = 50 / 3.6, Length = 0, Gone = 0, Seconds = 240, Start = 0, Last = 0, Began = 0;
	int32 NextShot = 0, Skip = 0, Settle = 0;
	bool bMoving = false;
};
