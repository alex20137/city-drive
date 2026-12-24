#include "Game/CityDriveAssets.h"

#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "UObject/UObjectGlobals.h"

bool UCityDriveCoords::AllowUses(UMaterialInterface* Material)
{
	if (!Material) return false;
	const bool bMany = Material->CheckMaterialUsage(MATUSAGE_InstancedStaticMeshes);
	return (IsTranslucentBlendMode(*Material) || Material->CheckMaterialUsage(MATUSAGE_Nanite)) && bMany;
}

FVector UCityDriveCoords::SimToUnreal(FVector Metres) { return ToUnreal(citybridge::simToUnreal(Metres.X, Metres.Y, Metres.Z)); }
double UCityDriveCoords::HeadingToYaw(double HeadingRadians) { return citybridge::yawToUnreal(HeadingRadians); }
FVector UCityDriveCoords::GltfToUnreal(FVector Metres) { return ToUnreal(citybridge::gltfToUnreal(Metres.X, Metres.Y, Metres.Z)); }
FQuat UCityDriveCoords::GltfRotationToUnreal(double X, double Y, double Z, double W)
{
	const citybridge::Quat4 Q = citybridge::gltfToUnreal(citybridge::Quat4{X, Y, Z, W});
	return FQuat(Q.x, Q.y, Q.z, Q.w);
}

const FCityModel* UCityDriveAssets::Find(FName ModelName) const
{
	return Models.FindByPredicate([ModelName](const FCityModel& M) { return M.ModelName == ModelName; });
}

UCityDriveAssets* UCityDriveAssets::Load()
{
	return LoadObject<UCityDriveAssets>(nullptr, TEXT("/Game/CityDrive/DA_CityDrive.DA_CityDrive"), nullptr, LOAD_NoWarn | LOAD_Quiet);
}
