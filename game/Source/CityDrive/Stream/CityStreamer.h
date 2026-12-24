// Puts the generated city up round the car and takes it away behind it. The files come from tools/make_tiles.cpp.
//
// Reading, unpacking and filling the meshes happens on background threads. The game thread only hands finished parts to the engine,
// one at a time, and stops as soon as its share of the frame is used up.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "CityStreamer.generated.h"

class UMaterialInterface;
class UPrimitiveComponent;
class UStaticMesh;
class UStaticMeshComponent;
struct FCityFilled;

struct FCityStreamStats
{
	int32 Bodies = 0, Details = 0, Skylines = 0;
	int32 Waiting = 0;          // parts that should stand and do not yet
	int32 NearestHole = -1;     // metres to the nearest ground that is missing; -1: none
	int32 Copies = 0;           // walls and facade pieces standing
	int32 Components = 0;
	float SpentMs = 0;          // on the game thread, in the last frame
	float LongestStepMs = 0;    // since the start
	const TCHAR* LongestStep = TEXT("");
	int32 Damaged = 0;
};

UCLASS()
class CITYDRIVE_API UCityStreamer : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	UCityStreamer();
	UCityStreamer(FVTableHelper& Helper);
	virtual ~UCityStreamer() override;

	virtual void Deinitialize() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickable() const override { return bOpen; }

	/** The .tiles file. False: missing or damaged, and Problem() says why. */
	bool OpenCity(const FString& File);
	bool IsOpen() const { return bOpen; }
	/** Is the hand-made square part of this city? */
	bool HasSquare() const { return bHasSquare; }
	const FString& Problem() const { return ProblemText; }

	/** Where the car is and how fast it goes; metres, x east, y north. Call every frame. */
	void Follow(const FVector2D& Metres, const FVector2D& MetresPerSecond);
	/** After a jump the time per frame is not limited until everything near stands. */
	void JumpTo(const FVector2D& Metres);
	/** Does the ground stand for this far round the car? */
	bool IsReady(double Metres = 300) const;
	const FCityStreamStats& Stats() const { return Numbers; }
	/** Heads of the street lamps that stand nearest to a place, in centimetres; at most Most of them. */
	TArray<FVector> LampsNear(const FVector& Place, int32 Most) const;
	/** Where something moves near a place (tools/citystream/motion_things.h). */
	void MotionSpots(const FVector& Place, double Metres, TArray<struct FCityMotionSpot>& To) const;
	/** Trees, lamps and sign posts of the tile at a place and its neighbours: x east, y north, radius, in metres. For the mirror distance. */
	TArray<FVector3f> PostsNear(const FVector2D& Metres) const;

private:
	struct FBuilt;
	struct FStanding;
	struct FJob;
	struct FInner;

	void Plan();
	void Start();
	void PutUp(double Until);
	bool Step(FBuilt& Job);
	UStaticMeshComponent* Put(FCityFilled& Mesh, bool bRays, const FVector& Centre);
	void TakeDown(double Until);
	AActor* Holder();
	void Finish(UPrimitiveComponent* Part, FStanding& To);

	/** Keeps alive what the plain structures only point to. */
	UPROPERTY(Transient)
	TObjectPtr<AActor> Ground;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInterface>> Materials;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMesh>> Kit;
	int32 Woods = 0;   // index of the first tree or lamp part in Kit
	int32 Posts = 0;   // where the post and the plates of the road signs begin in Kit

	TUniquePtr<FInner> Inner;
	FCityStreamStats Numbers;
	FString ProblemText;
	bool bOpen = false, bHurry = false, bHasSquare = false;
};
