// Steps the drive, and moves the car, the traffic, the people and the signal lights to match.
#pragma once

#include "CoreMinimal.h"
#include "Bridge/DriveSession.h"
#include "GameFramework/Actor.h"
#include "CityDriveManager.generated.h"

class ACityDrivePawn;
class ACityWeather;
class UCitySound;
class UCityDriveAssets;
class UInstancedStaticMeshComponent;
struct FCityPart;

/** What a part of a vehicle or signal does. */
enum class ECityPartRole : uint8 { Fixed, Wheel, Brake, Running, IndicatorLeft, IndicatorRight, Red, Amber, Green };

/** One mesh drawn once per vehicle, signal or person. Instance index = slot in DriveSession. */
struct FCityPool
{
	UInstancedStaticMeshComponent* Mesh = nullptr;
	FTransform Rest;            // mesh to whole object, for parts that never turn
	const FCityPart* Part = nullptr;
	ECityPartRole Role = ECityPartRole::Fixed;
	double Radius = 0.33;       // metres, for wheels
	bool bMoving = false;       // keeps last frame's transforms, for motion vectors
	TArray<FTransform> Now, Before;
	TArray<float> Data;         // four per instance: red, green, blue, glow
	bool bWasEmpty = false;
	int32 Used = 0;             // for people, who get their slots anew in every frame
};

/** One modelled person: a mesh for every phase of the walk, then one for standing still. */
struct FCityWalker
{
	TArray<FCityPool> Poses;
	int32 Phases = 0;
	double Cycle = 1.4;
};

UCLASS()
class CITYDRIVE_API ACityDriveManager : public AActor
{
	GENERATED_BODY()

public:
	ACityDriveManager();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Starts the lesson again from the beginning. */
	void Restart();
	void EndDrive() { bEnded = true; }
	/** Shows the list of places on the navigation screen. The car has to stand still. */
	void Choose();
	/** Sets off for the chosen place. */
	void Go();
	/** Drives the last stretch once more. */
	void Again();

	citybridge::DriveSession& Drive() { return Session; }
	const citybridge::DriveSession& Drive() const { return Session; }
	bool IsOver() const { return bEnded; }
	bool IsRide() const { return bRide; }
	/** The whole city this drive takes place in: bucuresti or milano. Empty for the square alone, where the lessons take place. */
	const FString& WholeCity() const { return City; }
	const FString& Problem() const { return ProblemText; }
	const TArray<citybridge::Message>& Messages() const { return Recent; }
	/** What is different in this country: shown once, before the car moves off for the first time. */
	bool ShowsCard() const { return bCard && !City.IsEmpty() && Recent.IsEmpty(); }

private:
	void ReadOptions();
	bool LoadCity(TArray<uint8>& Json);
	void BuildPools();
	TArray<FCityPool> MakePools(FName Model, bool bMoving, bool bPaint);
	FCityPool MakeShape(const TCHAR* EngineMesh, const FTransform& Rest, bool bMoving);
	void Grow(FCityPool& Pool, int32 Count);
	void Show(FCityPool& Pool, int32 Slot, const FTransform& Whole, bool bFresh, double Travelled = 0);
	void Hide(TArray<FCityPool>& Pools);
	void Send(TArray<FCityPool>& Pools);
	void Glow(FCityPool& Pool, int32 Slot, float Value);
	void Paint(FCityPool& Pool, int32 Slot, const citybridge::Colour& C);
	void PlaceStanding();
	void DrawMoving();
	void BuildPeople();
	void DrawPeople();
	void DrawSignals();
	void Hear(float DeltaSeconds);

	citybridge::DriveSession Session;
	TArray<uint8> CityJson, CityLife;
	float Density = -1;  // how full the streets are: -Density=0 to 1.5; without it the level says
	TArray<FCityPool> Moving[citybridge::kModels];
	TArray<FCityPool> Standing[citybridge::kModels];
	TArray<FCityPool> People, Poles, Masts, StopSigns, GiveWaySigns;
	TArray<FCityWalker> Walkers;
	TArray<FTransform> PersonWas;  // where each slot's person was last frame, whatever the pose
	TArray<int32> PostSlot;
	TArray<int32> ShownLight;
	TArray<citybridge::Message> Recent;

	/** Keeps the instanced meshes alive; the pools above only point to them. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Meshes;

	UPROPERTY(Transient)
	TObjectPtr<UCityDriveAssets> Assets;

	UPROPERTY(Transient)
	TObjectPtr<ACityWeather> Weather;

	UPROPERTY(Transient)
	TObjectPtr<UCitySound> Sound;

	FString ProblemText;
	FString Lesson = TEXT("b1");
	int32 Level = 2;
	int32 Seed = 1;
	bool bRide = false;
	bool bEnded = false;
	bool bCard = true;
	citybridge::Realism Extras;  // -Body=0: without weight and tyres; -Drivers=0 to 4: the others as people, from off to rough
	bool bAsk = true;  // no lesson was named, so ask where to go
	FString Season = TEXT("summer");  // spring or summer
	FVector2D PixelsFor = FVector2D::ZeroVector;
	float MillionsWas = 0;
	void DressForSeason();
	void KeepPixels();
	int32 Pick = -1;  // for tests: takes this line of the list by itself
	FString GoTo;     // for tests: looks for this street and sets off, -GoTo="radu beller"
	FString City;
	bool bTell = false;   // for tests: what happens on the way goes to the log
	TArray<double> StartAt;  // for tests: begins somewhere else, -At=x,y,heading (metres, degrees anticlockwise from east)
	double ArrivedFor = 0;
	float SincePosts = 10;   // seconds since the mirror distance was told about lamps, trees and sign posts
	int32 StandingChanges = 0;
};
