// Developer tool: -Shots=8,20,35 saves a picture at those seconds, logs the frame times in between, and quits.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CityTestRun.generated.h"

UCLASS(NotPlaceable, Transient)
class CITYDRIVE_API ACityTestRun : public AActor
{
	GENERATED_BODY()

public:
	ACityTestRun();
	virtual void Tick(float DeltaSeconds) override;

	/** Reads the command line. False when no test was asked for. */
	bool Read();

private:
	void Geometry();
	void Report();
	void Step();

	TArray<double> Times;
	TArray<FString> Steps;      // console commands for each part
	bool bProfile = false;
	TArray<float> Frames, Gpu;  // milliseconds since the last picture
	FString Name = TEXT("shot");
	double Start = 0, Last = 0;
	int32 Next = 0, Skip = 0;
};
