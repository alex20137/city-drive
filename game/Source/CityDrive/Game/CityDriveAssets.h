// What import_city.py hands to the game: every imported part with its pivot, and the materials it made.
#pragma once

#include "CoreMinimal.h"
#include "Bridge/CityCoords.h"
#include "Bridge/DriveSession.h"
#include "Engine/DataAsset.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "CityDriveAssets.generated.h"

class UMaterialInterface;
class UMaterialParameterCollection;
class UStaticMesh;
class UTextureLightProfile;

inline FVector ToUnreal(const citybridge::Vec3& V) { return FVector(V.x, V.y, V.z); }
inline FTransform ToUnreal(const citybridge::Placement& P) { return FTransform(FRotator(P.pitchDeg, P.yawDeg, P.rollDeg), ToUnreal(P.cm)); }

/** The rules in CityCoords.h for Python and Blueprints, so that no script needs its own copy. */
UCLASS()
class CITYDRIVE_API UCityDriveCoords : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Metres east, north, up to Unreal centimetres. */
	UFUNCTION(BlueprintPure, Category = "City Drive")
	static FVector SimToUnreal(FVector Metres);

	/** Heading in radians anticlockwise from east to Unreal yaw in degrees. */
	UFUNCTION(BlueprintPure, Category = "City Drive")
	static double HeadingToYaw(double HeadingRadians);

	/** A glTF point in metres, y up, to Unreal centimetres. */
	UFUNCTION(BlueprintPure, Category = "City Drive")
	static FVector GltfToUnreal(FVector Metres);

	/** A glTF rotation quaternion to an Unreal one. */
	UFUNCTION(BlueprintPure, Category = "City Drive")
	static FQuat GltfRotationToUnreal(double X, double Y, double Z, double W);

	/** For the import script: marks a material as usable on many copies at once and, if it is solid, on Nanite meshes. Unmarked, Unreal draws
	    the simplified copy of a Nanite mesh and plain grey on instanced ones. Returns false if the material refuses. */
	UFUNCTION(BlueprintCallable, Category = "City Drive")
	static bool AllowUses(UMaterialInterface* Material);
};

/** One mesh of an imported file. */
USTRUCT(BlueprintType)
struct FCityPart
{
	GENERATED_BODY()

	/** Node name in the file, for example Wheel_FL. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Part")
	FName PartName;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Part")
	TObjectPtr<UStaticMesh> Mesh;

	/** Where the part's own origin sits in the whole object, in centimetres. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Part")
	FVector Pivot = FVector::ZeroVector;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Part")
	FQuat PivotRotation = FQuat::Identity;

	/** True when the importer already moved the vertices to their place in the whole object. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Part")
	bool bBaked = false;

	/** Mesh to whole object, after a turn about the part's own origin. */
	FTransform Place(const FQuat& Turn = FQuat::Identity) const
	{
		const FTransform Rest(PivotRotation, Pivot);
		const FTransform Turned = FTransform(Turn) * Rest;
		return bBaked ? Rest.Inverse() * Turned : Turned;
	}
};

USTRUCT(BlueprintType)
struct FCityModel
{
	GENERATED_BODY()

	/** File name without .glb, for example traffic_saloon. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Model")
	FName ModelName;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Model")
	TArray<FCityPart> Parts;

	/** People only: metres walked while the poses Walk_00, Walk_01 and so on go round once. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Model")
	double CycleMetres = 0.0;
};

UCLASS(BlueprintType)
class CITYDRIVE_API UCityDriveAssets : public UDataAsset
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City Drive")
	TArray<FCityModel> Models;

	/** Street lamp heads in Unreal centimetres. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City Drive")
	TArray<FVector> LampHeads;

	/** Texture parameter: Reflection. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City Drive")
	TObjectPtr<UMaterialInterface> MirrorMaterial;

	/** Colour from per-instance data 0 to 2. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City Drive")
	TObjectPtr<UMaterialInterface> PaintMaterial;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City Drive")
	TObjectPtr<UMaterialInterface> RainMaterial;

	/** Texture parameter: Picture. Scalar parameter: Brightness. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City Drive")
	TObjectPtr<UMaterialInterface> ScreenMaterial;

	/** Dipped beam of the learner's car, from tools/headlight_beam.py. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City Drive")
	TObjectPtr<UTextureLightProfile> HeadlightBeam;

	/** Scalar parameters: Wetness and Evening (how far lit rooms and street lamps are switched on), 0 to 1. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City Drive")
	TObjectPtr<UMaterialParameterCollection> WeatherParameters;

	const FCityModel* Find(FName ModelName) const;

	/** The asset the import script makes, or null before it has run. */
	static UCityDriveAssets* Load();
};
