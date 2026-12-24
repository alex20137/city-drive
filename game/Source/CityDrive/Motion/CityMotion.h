// What moves without being traffic: wind for the materials, cloud shadows, pigeons, birds, leaves, a bag, steam, exhaust, flags, umbrellas,
// contact wires after a tram. Everything is a function of the drive's own time and of seeds, so a run can be repeated.
// -Still on the command line, or City.Motion 0, turns all of it off. Nothing here is part of the simulation: no car sees or avoids it.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "CityMotion.generated.h"

class ACityDriveManager;
class ACityWeather;
class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UMaterialParameterCollection;
class UStaticMeshComponent;
namespace citystream { struct RawTile; }

/** A place from the tile files where something moves (tools/citystream/motion_things.h). */
struct FCityMotionSpot
{
	enum EKind : uint8 { Pigeons = 200, Drift, Bag, Steam, Flag, Tarp };
	FVector At = FVector::ZeroVector;   // on the pavement, centimetres
	float Yaw = 0;                      // degrees
	uint8 Kind = 0, Value = 0;
	uint32 Id = 0;
};

UCLASS()
class CITYDRIVE_API UCityMotion : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool DoesSupportWorldType(const EWorldType::Type Type) const override { return Type == EWorldType::Game || Type == EWorldType::PIE; }
	virtual void Tick(float DeltaSeconds) override;
	virtual TStatId GetStatId() const override;

	/** Reads the places out of a tile. Safe on any thread. */
	static TArray<FCityMotionSpot> SpotsOf(const citystream::RawTile& Tile);
	/** Tells a tree, a plant or a cable how far off it may move, before or after it is registered. Kind as in Stream/CityStreetKit.h. */
	static void Dress(UStaticMeshComponent* C, uint8 Kind);
	static bool IsOn();

private:
	/** Copies of one small mesh. A slot keeps its thing from frame to frame, so that its motion since the last frame is known. */
	struct FSwarm
	{
		UInstancedStaticMeshComponent* Mesh = nullptr;
		TArray<FTransform> Now, Was;
		TArray<float> Data;
		bool bEmpty = true, bDirty = false;
	};
	enum ESwarm { Stand, Peck, Fly, Far, Leaf, Bag, Flag, Tarp, Umbrella, Puff, Swarms };
	struct FFlock
	{
		uint32 Id = 0;
		FCityMotionSpot Spot;
		double Fled = -1, Back = -1;   // when they flew up, and when they came back
		double Side = 1;               // which way they flew
		bool bUsed = false;
	};

	void Begin();
	void Clear();
	void Show(ESwarm Which, int32 Slot, const FTransform& At, float A = 0, float B = 0, float C = 0, float D = 0);
	void Send();
	void Gather(const FVector& Eye);
	void Blow(const FVector& Eye);
	void Clouds();
	void Pigeons(const FVector& Car, const FVector& Speed);
	void Birds(const FVector& Eye);
	void Kerbs();
	void Air(const FVector& Eye);
	void Cloth();
	void Umbrellas();
	void Tram(const FVector& Eye, float DeltaSeconds);

	UPROPERTY(Transient)
	TObjectPtr<AActor> Holder;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Meshes;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialParameterCollection> Values;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialParameterCollection> KitValues;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> CloudShadow;
	UPROPERTY(Transient)
	TObjectPtr<ACityDriveManager> Manager;
	UPROPERTY(Transient)
	TObjectPtr<ACityWeather> Weather;

	FSwarm Swarm[Swarms];
	FFlock Flocks[5];
	TArray<FCityMotionSpot> Near, OfSquare;
	TArray<TWeakObjectPtr<UStaticMeshComponent>> OldPigeons;
	FVector2D Wind = FVector2D(1, 0);
	double Now = 0, Was = 0, SinceGather = 1, SinceDress = 0;
	double TramSpeed = 0, CarSpeed = 0;
	FVector LastCar = FVector::ZeroVector, LastTram = FVector::ZeroVector;
	int32 TramId = -1;
	uint32 Seed = 1;
	bool bBegan = false, bOn = false, bCold = false, bMilan = false, bWet = false;
};
