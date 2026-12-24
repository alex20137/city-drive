#include "Stream/CityKit.h"

#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "MeshDescription.h"
#include "MeshDescriptionBuilder.h"
#include "Stream/CityKitSizes.h"
#include "StaticMeshAttributes.h"

namespace
{
	using FCorners = TArray<FVector>;

	void Quad(FMeshDescriptionBuilder& B, FPolygonGroupID Group, const FVector (&P)[4], const FVector2D (&Uv)[4])
	{
		const FVector N = FVector::CrossProduct(P[1] - P[0], P[2] - P[0]).GetSafeNormal();
		FVertexInstanceID I[4];
		for (int32 K = 0; K < 4; ++K)
		{
			I[K] = B.AppendInstance(B.AppendVertex(P[K]));
			B.SetInstanceNormal(I[K], N);
			B.SetInstanceUV(I[K], Uv[K], 0);
			B.SetInstanceColor(I[K], FVector4f(1, 1, 1, 1));
		}
		B.AppendTriangle(I[0], I[2], I[1], Group);
		B.AppendTriangle(I[0], I[3], I[2], Group);
	}

	UStaticMesh* Make(const TCHAR* Name, UMaterialInterface* Material, TFunctionRef<void(FMeshDescriptionBuilder&, FPolygonGroupID)> Shape)
	{
#if WITH_EDITOR
		FMeshDescription Description;
		FStaticMeshAttributes Attributes(Description);
		Attributes.Register();
		FMeshDescriptionBuilder Builder;
		Builder.SetMeshDescription(&Description);
		Builder.EnablePolyGroups();
		Builder.SetNumUVLayers(1);
		const FPolygonGroupID Group = Builder.AppendPolygonGroup();
		Shape(Builder, Group);
		UStaticMesh* Mesh = NewObject<UStaticMesh>(GetTransientPackage(), Name, RF_Transient);
		Mesh->GetStaticMaterials().Emplace(Material);
		FMeshNaniteSettings Nanite = Mesh->GetNaniteSettings();
		Nanite.bEnabled = true;
		Mesh->SetNaniteSettings(Nanite);
		UStaticMesh::FBuildMeshDescriptionsParams How;
		How.bMarkPackageDirty = false;
		How.bBuildSimpleCollision = false;
		How.bCommitMeshDescription = true;
		How.bFastBuild = false;
		Mesh->BuildFromMeshDescriptions({&Description}, How);
		return Mesh;
#else
		return nullptr;
#endif
	}
}

int32 CityKit::First(const TCHAR* Name)
{
	for (int32 Part = 0; Part < UE_ARRAY_COUNT(kKitSizes); ++Part) if (FCString::Strcmp(kKitSizes[Part].Name, Name) == 0) return IndexOf(static_cast<uint8>(Part), 0);
	return MAX_int32 / 2;
}

TArray<TObjectPtr<UStaticMesh>> CityKit::Load(UMaterialInterface* WallMaterial, UMaterialInterface* PieceMaterial, bool bMilan)
{
	TArray<TObjectPtr<UStaticMesh>> All;
	All.SetNum(1 + UE_ARRAY_COUNT(kKitSizes) * Variants);
	const double Began = FPlatformTime::Seconds();
	int32 Imported = 0, Made = 0;
	All[Wall] = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/CityStream/Kit/Wall.Wall"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!All[Wall])
		// One metre along, one metre up. The front lies at y = 0 and looks towards +y; only it has a picture, the other faces are marked by a negative v.
		All[Wall] = Make(TEXT("StandInWall"), WallMaterial, [](FMeshDescriptionBuilder& B, FPolygonGroupID G)
		{
			const auto P = [](int32 X, int32 Y, int32 Z) { return FVector(X * 100., Y ? 0. : -25., Z * 100.); };
			const FVector2D Plain[4] = {{-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}};
			Quad(B, G, {P(1, 1, 0), P(0, 1, 0), P(0, 1, 1), P(1, 1, 1)}, {{1, 0}, {0, 0}, {0, 1}, {1, 1}});
			Quad(B, G, {P(0, 0, 0), P(1, 0, 0), P(1, 0, 1), P(0, 0, 1)}, Plain);
			Quad(B, G, {P(0, 1, 0), P(0, 0, 0), P(0, 0, 1), P(0, 1, 1)}, Plain);
			Quad(B, G, {P(1, 0, 0), P(1, 1, 0), P(1, 1, 1), P(1, 0, 1)}, Plain);
			Quad(B, G, {P(1, 1, 1), P(0, 1, 1), P(0, 0, 1), P(1, 0, 1)}, Plain);
		});
	int32 FirstOwn = 0;   // the parts of Bucharest stand at the end of the list, from this one on
	while (FirstOwn < UE_ARRAY_COUNT(kKitSizes) && FCString::Strcmp(kKitSizes[FirstOwn].Name, TEXT("mag_win")) != 0) ++FirstOwn;
	for (int32 Part = 0; Part < UE_ARRAY_COUNT(kKitSizes); ++Part)
	{
		if (bMilan == (Part >= FirstOwn)) continue;
		int32 Real = 0;   // the kit may have fewer kinds of a piece than the building rules ask for: then the ones it has are used again
		for (int32 V = 0; V < FMath::Min(Variants, kKitSizes[Part].Variants); ++V)
		{
			const FKitSize& Size = kKitSizes[Part];
			const FString Name = FString::Printf(TEXT("%s_%c"), Size.Name, TEXT('a') + V);
			UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/CityStream/Kit/%s.%s"), *Name, *Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
			if (Mesh) { ++Imported; ++Real; }
			else if (Real > 0) Mesh = All[IndexOf(Part, V % Real)];
			else
			{
				// A relief with a window in it: sill, frame and glass at different depths, cut into about as many triangles as the real piece has.
				Mesh = Make(*(TEXT("StandIn_") + Name), PieceMaterial, [&Size, V](FMeshDescriptionBuilder& B, FPolygonGroupID G)
				{
					const int32 N = FMath::Clamp(FMath::RoundToInt32(FMath::Sqrt(Size.Triangles / 2.0)), 1, 60);
					const double W = Size.Width * 100, H = Size.Height * 100;
					const auto Deep = [&](double U, double Z)
					{
						const double A = FMath::Abs(U - .5) * 2, C = FMath::Abs(Z - .5) * 2;
						if (N < 4) return 0.;
						if (A < .45 && C < .6) return A < .04 || C > .54 || A > .4 ? -14. : -20.;
						if (A < .55 && C < .68) return 5. + V;
						return 1.5 * FMath::Sin(Z * 40 + V);
					};
					const auto P = [&](int32 I, int32 J) { const double U = double(I) / N, Z = double(J) / N; return FVector((U - .5) * W, Deep(U, Z), Z * H); };
					for (int32 J = 0; J < N; ++J)
						for (int32 I = 0; I < N; ++I)
						{
							const auto Uv = [&](int32 A, int32 C) { return FVector2D(double(A) / N, double(C) / N); };
							Quad(B, G, {P(I + 1, J), P(I, J), P(I, J + 1), P(I + 1, J + 1)}, {Uv(I + 1, J), Uv(I, J), Uv(I, J + 1), Uv(I + 1, J + 1)});
						}
				});
				++Made;
			}
			All[IndexOf(Part, V)] = Mesh;
		}
	}
	UE_LOG(LogTemp, Display, TEXT("City: %d kit meshes imported, %d stand-ins made, in %.1f s"), Imported, Made, FPlatformTime::Seconds() - Began);
	return All;
}
