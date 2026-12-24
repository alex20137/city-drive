// A phone-style navigation app for the car's centre screen: a tilted map that follows the car, the route with
// the traffic on it, the next turn with its lanes, warnings, speed and arrival time.
#pragma once

#include "CoreMinimal.h"
#include "Bridge/DriveSession.h"
#include "Game/CityText.h"

class UCanvas;

class FCityNavigation
{
public:
	/** Moves the view along. Call as often as the screen may be drawn. */
	void Follow(const citybridge::DriveSession& Drive, float DeltaSeconds);
	/** Changes whenever the picture would. */
	FString Fingerprint() const;
	void Draw(UCanvas& Canvas, CityText::FStrokes& Strokes, const FVector2D& Size, const citybridge::DriveSession& Drive, bool bNight) const;

private:
	struct FRoad { TArray<FVector2D> Points; float Half = 3; int32 Class = 0; FString Name; };
	struct FPin { FVector2D At; int32 Kind = 0; };  // 0 traffic light, 1 warning
	struct FAhead { FVector2D At; float Slow = 0; };  // a point of the route, and how slow the traffic is there: 0 free .. 1 standing

	void DrawChoices(UCanvas& Canvas, CityText::FStrokes& Strokes, const FVector2D& Size, const citybridge::DriveSession& Drive, bool bNight) const;
	void Learn(const citybridge::DriveSession& Drive);
	void ReadTraffic(const citybridge::DriveSession& Drive, float Seconds);
	void ReadRoute(const citybridge::DriveSession& Drive);
	void ReadLanes(const citybridge::DriveSession& Drive);
	void ReadWarning(const citybridge::DriveSession& Drive);

	const citydrive::City* Known = nullptr;
	FVector2D LearntAt = FVector2D::ZeroVector;  // where the car was when the roads around it were read
	TArray<FRoad> Roads;
	TArray<FPin> Lights, Vans;
	TArray<float> Slowness;  // per stretch of road, smoothed

	TArray<FAhead> Ahead;
	FVector2D TurnAt = FVector2D::ZeroVector, Finish = FVector2D::ZeroVector;
	bool bTurn = false, bFinish = false;
	double Remaining = 0, Seconds = 0;
	struct FLane { int32 Arrow = 0; bool bGood = false; };  // -1 left, 0 straight on, 1 right
	TArray<FLane> Lanes;  // left lane first
	FString Warning;
	int32 WarningMetres = 0;

	FVector2D Car = FVector2D::ZeroVector;
	double Heading = 0, View = 0, Scale = 6;
	bool bStarted = false;
	float SinceTraffic = 10.f;
	FString Choosing;
};
