// The meshes the city is put together from: one plain wall, and the facade kit made by unreal/tools/assets (citygen::Part and its variants).
#pragma once

#include "CoreMinimal.h"

class UMaterialInterface;
class UStaticMesh;

namespace CityKit
{
	constexpr int32 Wall = 0;
	constexpr int32 Variants = 16;   // room for so many of each family
	constexpr int32 IndexOf(uint8 Part, uint8 Variant) { return 1 + Part * Variants + FMath::Min<int32>(Variant, Variants - 1); }

	/** Index of the first piece of a family, by its name in CityKitSizes.h. */
	int32 First(const TCHAR* Name);

	/** Everything by index; of the two cities' own parts only those of this city, the others stay null. Meshes that have not been imported are replaced by stand-ins of the right size and number of triangles. */
	TArray<TObjectPtr<UStaticMesh>> Load(UMaterialInterface* WallMaterial, UMaterialInterface* PieceMaterial, bool bMilan);
}
