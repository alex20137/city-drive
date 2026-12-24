#include "Stream/CityStreamer.h"

#include <algorithm>
#include <atomic>

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "MeshCardBuild.h"
#include "MeshCardRepresentation.h"
#include "Misc/CommandLine.h"
#include "Misc/Compression.h"
#include "Misc/Parse.h"
#include "Motion/CityMotion.h"
#include "StaticMeshResources.h"
#include "Stream/CityKit.h"
#include "Stream/CityStreetKit.h"
#include "Tasks/Task.h"
#include "citydrive/Clearance.h"
#include "citystream/Stream.h"

using namespace citystream;

/** A mesh ready for the engine, filled on a background thread. */
struct FCityFilled
{
	TUniquePtr<FStaticMeshRenderData> Data;
	TArray<int32> Slots;   // material of each section
};

namespace
{
	TAutoConsoleVariable<float> StepMs(TEXT("City.Stream.BudgetMs"), 1.5f, TEXT("Milliseconds per frame the game thread may spend on putting the city up"));
	TAutoConsoleVariable<float> DetailMetres(TEXT("City.Stream.DetailMetres"), 300.f, TEXT("Facade pieces and paint stand this far round the car"));
	TAutoConsoleVariable<float> BodyMetres(TEXT("City.Stream.BodyMetres"), 1000.f, TEXT("Streets and houses stand this far round the car"));
	TAutoConsoleVariable<float> SkyMetres(TEXT("City.Stream.SkylineMetres"), 4000.f, TEXT("The skyline stands this far round the car"));
	TAutoConsoleVariable<int32> PortionSize(TEXT("City.Stream.Portion"), 512, TEXT("Most copies handed over at once"));
	TAutoConsoleVariable<float> Dense(TEXT("City.Stream.Dense"), 1.f, TEXT("For measurements: this many times as many facade pieces"));
	TAutoConsoleVariable<int32> PiecesInRays(TEXT("City.Stream.PiecesInRays"), 0, TEXT("1: facade pieces are part of the ray tracing scene too"));
	TAutoConsoleVariable<int32> WallsInRays(TEXT("City.Stream.WallsInRays"), 1, TEXT("1: house walls are part of the ray tracing scene"));

	TAutoConsoleVariable<int32> Trees(TEXT("City.Stream.Trees"), 2, TEXT("Trees of the map: 0 none, 1 as far as the facade pieces, 2 as far as the houses"));

	// Street trees are by far the dearest of the things on the streets (their leaves are cut-outs). Under an overcast sky their
	// shadows hardly show and cost 9 ms, so in rain they cast none and are drawn less far.
	TAutoConsoleVariable<float> TreeMetres(TEXT("City.Stream.TreeMetres"), 280.f, TEXT("Street trees are drawn this far"));
	TAutoConsoleVariable<float> PlantReach(TEXT("City.Stream.PlantReach"), 1.f, TEXT("Grass, hedges and bushes are drawn this many times as far"));
	TAutoConsoleVariable<float> WetTreeMetres(TEXT("City.Stream.WetTreeMetres"), 140.f, TEXT("The same in rain"));

	void DressTree(UInstancedStaticMeshComponent* C, bool bWet)
	{
		const float Draw = (bWet ? WetTreeMetres : TreeMetres).GetValueOnGameThread();
		// Near, middle and far tree are three meshes; each is drawn only over its own stretch. The square's own trees have just the near one.
		const FString Name = C->GetStaticMesh() ? C->GetStaticMesh()->GetPathName() : FString();
		const bool bMid = Name.EndsWith(TEXT("_Mid")), bFar = Name.EndsWith(TEXT("_Far")), bNear = !bMid && !bFar && Name.Contains(TEXT("street4_tree_"));
		const float To = FMath::Min(Draw, bNear ? CityStreet::kMidMetres : bMid ? CityStreet::kFarMetres : Draw);
		C->InstanceMinDrawDistance = FMath::RoundToInt32((bMid ? CityStreet::kMidMetres : bFar ? CityStreet::kFarMetres : 0.f) * 100);
		C->SetCastShadow(!bWet && !bFar);
		C->SetCullDistances(FMath::RoundToInt32((bNear || bMid ? To : To * .85f) * 100), FMath::RoundToInt32(To * 100));
		C->MarkRenderStateDirty();
	}
	TAutoConsoleVariable<float> RoadWear(TEXT("City.RoadWear"), -1.f, TEXT("State of roads, paint and pavements: 0 Switzerland, 1 as bad as it gets, -1 as the city is. Repairs change with the next streets that load"));
	float WearOf(const std::string& City)
	{
		const float Set = RoadWear.GetValueOnAnyThread();
		return Set >= 0 ? FMath::Min(Set, 1.f) : City == "milano" ? .42f : .65f;
	}
	constexpr int32 kTasks = 2;
	constexpr double kCm = 100;

	/** Order of UCityStreamer::Materials. The first six are citystream::Ground, the next five citystream::Paint. */
	enum EMaterial { MatPaint = static_cast<int32>(citystream::Ground::Count), MatWall = MatPaint + static_cast<int32>(citystream::Paint::Count), MatSky, MatKit, MatCount };
	const TCHAR* const kMaterials[MatCount] = {
		TEXT("/Game/CityDrive/Materials/M_Road_Asphalt.M_Road_Asphalt"), TEXT("/Game/CityStream/M_City_Setts.M_City_Setts"), TEXT("/Game/CityStream/M_City_Paving.M_City_Paving"),
		TEXT("/Game/CityStream/M_City_Kerb.M_City_Kerb"), TEXT("/Game/CityStream/M_City_Plain.M_City_Plain"), TEXT("/Game/CityDrive/Motion/M_City_Wire.M_City_Wire"), TEXT("/Game/CityDrive/Materials/M_Road_Paint.M_Road_Paint"),
		TEXT("/Game/CityDrive/Materials/MI_Road_Paint_Old.MI_Road_Paint_Old"), TEXT("/Game/CityStream/M_Road_Lane.M_Road_Lane"), TEXT("/Game/CityStream/M_City_Setts_Lane.M_City_Setts_Lane"),
		TEXT("/Game/CityStream/M_Road_Repair.M_Road_Repair"), TEXT("/Game/CityStream/M_City_Wall.M_City_Wall"), TEXT("/Game/CityStream/M_City_Sky.M_City_Sky"),
		TEXT("/Game/CityStream/M_City_Kit.M_City_Kit")};

	bool Unzip(const uint8_t* From, uint32_t Packed, uint8_t* To, uint32_t Raw)
	{
		return FCompression::UncompressMemory(NAME_Zlib, To, Raw, From, Packed);
	}

	const TCHAR* const kSigns[] = {TEXT("sign_post"), TEXT("sign_disc"), TEXT("sign_up"), TEXT("sign_down"), TEXT("sign_octagon"), TEXT("sign_square"), TEXT("sign_diamond")};   // citystream::Shape
	constexpr uint8 kLamp = 2;
	const FVector kLampHead(0, 161, 815);           // of the lamp above, a little below its lens

	struct FPlace
	{
		Layer Which;
		Key At;
		bool operator==(const FPlace&) const = default;
	};
	uint32 GetTypeHash(const FPlace& P) { return HashCombine(HashCombine(::GetTypeHash(P.At.x), ::GetTypeHash(P.At.y)), ::GetTypeHash(static_cast<uint8>(P.Which))); }

	FCityFilled Fill(const Mesh& From, int32 FirstMaterial, bool bRays)
	{
		FCityFilled To;
		if (From.ranges.empty()) return To;
		To.Data = MakeUnique<FStaticMeshRenderData>();
		To.Data->AllocateLODResources(1);
		FStaticMeshLODResources& L = To.Data->LODResources[0];
		const uint32 N = static_cast<uint32>(From.corners.size());
		TArray<FVector3f> Places;
		Places.SetNumUninitialized(N);
		L.VertexBuffers.StaticMeshVertexBuffer.Init(N, 1, false);
		L.VertexBuffers.ColorVertexBuffer.Init(N, false);
		FBox3f Box(ForceInit);
		for (uint32 I = 0; I < N; ++I)
		{
			const Mesh::Corner& C = From.corners[I];
			Places[I] = FVector3f(C.x, C.y, C.z);
			Box += Places[I];
			const FVector3f Z(C.nx, C.ny, C.nz);
			const FVector3f X = FMath::Abs(Z.Z) > .5f ? FVector3f(1, 0, 0) : FVector3f(-Z.Y, Z.X, 0);
			L.VertexBuffers.StaticMeshVertexBuffer.SetVertexTangents(I, X, FVector3f::CrossProduct(Z, X), Z);
			L.VertexBuffers.StaticMeshVertexBuffer.SetVertexUV(I, 0, FVector2f(C.u, C.v));
			L.VertexBuffers.ColorVertexBuffer.VertexColor(I) = FColor(C.r, C.g, C.b, C.a);
		}
		L.VertexBuffers.PositionVertexBuffer.Init(Places, false);
		L.bHasColorVertexData = true;
		TArray<uint32> Order(From.indices.data(), static_cast<int32>(From.indices.size()));
		L.IndexBuffer.SetIndices(Order, N > MAX_uint16 ? EIndexBufferStride::Force32Bit : EIndexBufferStride::Force16Bit);
		for (const Mesh::Range& R : From.ranges)
		{
			FStaticMeshSection& S = L.Sections.AddDefaulted_GetRef();
			S.MaterialIndex = To.Slots.Num();
			S.FirstIndex = R.first;
			S.NumTriangles = R.indices / 3;
			S.MinVertexIndex = R.low;
			S.MaxVertexIndex = R.high;
			S.bForceOpaque = true;
			To.Slots.Add(FirstMaterial + static_cast<int32>(R.material));
		}
		To.Data->Bounds = FBoxSphereBounds(FBox(Box));
		To.Data->ScreenSize[0].Default = 0;
		if (bRays)
		{
			To.Data->InitializeRayTracingRepresentationFromRenderingLODs();
			// Light bounces off six flat pictures of the tile; that is enough for ground.
			L.CardRepresentationData = new FCardRepresentationData;
			L.CardRepresentationData->MeshCardsBuildData.Bounds = FBox(Box);
			MeshCardRepresentation::SetCardsFromBounds(L.CardRepresentationData->MeshCardsBuildData);
		}
		return To;
	}

	/** Copies of one mesh of the kit, at most as many as one step hands over. */
	struct FPortion
	{
		int32 Kit = 0;
		TArray<FTransform> Places;
		TArray<float> Looks;
	};

	void Share(const std::vector<Piece>& From, int32 Kit, int32 Most, int32 Times, TArray<FPortion>& To)
	{
		for (int32 Round = 0; Round < Times; ++Round)
			for (size_t At = 0; At < From.size(); At += Most)
			{
				FPortion& P = To.AddDefaulted_GetRef();
				P.Kit = Kit;
				const int32 N = static_cast<int32>(FMath::Min<size_t>(Most, From.size() - At));
				P.Places.Reserve(N);
				P.Looks.Reserve(N * kLooks);
				for (int32 I = 0; I < N; ++I)
				{
					const Piece& W = From[At + I];
					const FQuat Turn(FVector::ZAxisVector, FMath::DegreesToRadians(static_cast<double>(W.yaw)));
					FVector Spot(W.x, W.y, W.z);
					if (Round) Spot += Turn.RotateVector(FVector(45. * Round, 6. * Round, 40. * Round));  // measurements only: more of them, all to be seen
					P.Places.Emplace(Turn, Spot, FVector(W.scaleX, W.scaleY, W.scaleZ));
					P.Looks.Append(W.look, kLooks);
				}
			}
	}
}

/** One part of the city on its way from the file to the street. */
struct UCityStreamer::FBuilt
{
	FPlace Place;
	bool bGood = false, bRays = false;
	FCityFilled Mesh, Wires;
	TArray<FPortion> Portions;
	TArray<FVector> Lamps;
	TArray<FCityMotionSpot> Spots;
	TArray<FVector3f> Posts;   // trees, lamps and sign posts: x east, y north, radius; metres
	int32 Next = 0;   // step that comes next
};

struct UCityStreamer::FStanding
{
	bool bComplete = false;
	int32 Copies = 0;
	TArray<TWeakObjectPtr<UPrimitiveComponent>> Parts;
	TArray<FVector> Lamps;
	TArray<FCityMotionSpot> Spots;
	TArray<FVector3f> Posts;   // trees, lamps and sign posts: x east, y north, radius; metres
};

struct UCityStreamer::FInner
{
	CityFile File;
	TUniquePtr<RingPlanner> Planner;
	TMap<FPlace, FStanding> Standing;
	TSet<FPlace> Coming;                     // asked for, not complete yet
	TArray<TSharedPtr<FBuilt>> Ready;        // filled, being put up; the first one is next
	TQueue<TSharedPtr<FBuilt>, EQueueMode::Mpsc> Done;
	TArray<UE::Tasks::FTask> Tasks;
	std::atomic<int32> Running{0};
	std::vector<Want> Wanted;
	TArray<TWeakObjectPtr<UPrimitiveComponent>> Leaving;
	TArray<TWeakObjectPtr<UInstancedStaticMeshComponent>> Trees;   // of the tiles and of the square, to be dressed again when it starts or stops raining
	UMaterialParameterCollection* Sky = nullptr;
	bool bWet = false;
	Vec2 Car, Speed;
	double LastPlan = -1;
};

UCityStreamer::UCityStreamer() = default;
UCityStreamer::UCityStreamer(FVTableHelper& Helper) : Super(Helper) {}
UCityStreamer::~UCityStreamer() = default;

TStatId UCityStreamer::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UCityStreamer, STATGROUP_Tickables); }

void UCityStreamer::Deinitialize()
{
	bOpen = false;
	if (Inner) UE::Tasks::Wait(Inner->Tasks);
	Inner.Reset();
	Super::Deinitialize();
}

bool UCityStreamer::OpenCity(const FString& File)
{
	Inner = MakeUnique<FInner>();
	std::string Why;
	if (!Inner->File.open(TCHAR_TO_UTF8(*File), &Unzip, Why))
	{
		ProblemText = UTF8_TO_TCHAR(Why.c_str());
		UE_LOG(LogTemp, Error, TEXT("City: %s"), *ProblemText);
		return false;
	}
	for (const TCHAR* Path : kMaterials)
	{
		UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, Path);
		if (!M) UE_LOG(LogTemp, Warning, TEXT("City: no material %s. Run Content/Python/make_city_materials.py"), Path);
		Materials.Add(M);
	}
	Kit = CityKit::Load(Materials[MatWall], Materials[MatKit], /*milan*/ Inner->File.city() != "bucuresti");
	Woods = Kit.Num();
	FString Season(TEXT("summer"));
	FParse::Value(FCommandLine::Get(), TEXT("-Season="), Season);
	for (const CityStreet::FThing& T : CityStreet::kThings)
	{
		const bool bStands = CityStreet::Stands(T.Season, Season);
		UStaticMesh* M = bStands ? LoadObject<UStaticMesh>(nullptr, T.Path) : nullptr;
		if (!M && bStands) UE_LOG(LogTemp, Warning, TEXT("City: no %s. Run Content/Python/import_city.py"), T.Path);
		Kit.Add(M);
	}
	Posts = Kit.Num();
	for (const TCHAR* Name : kSigns)
	{
		UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/CityStream/Signs/%s.%s"), Name, Name));
		if (!M) UE_LOG(LogTemp, Warning, TEXT("City: no %s. Run Content/Python/import_signs.py"), Name);
		Kit.Add(M);
	}
	RingPlanner::Rings Rings;
	Rings.detail = DetailMetres.GetValueOnGameThread();
	Rings.body = BodyMetres.GetValueOnGameThread();
	Rings.sky = SkyMetres.GetValueOnGameThread();
	Inner->Planner = MakeUnique<RingPlanner>(Inner->File, Rings);
	// The hand-made square brings its own ground and made-up streets beyond it. In the whole city the real ones take their place.
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		if (const UStaticMeshComponent* C = It->FindComponentByClass<UStaticMeshComponent>(); C && C->GetStaticMesh() && C->GetStaticMesh()->GetPathName().StartsWith(TEXT("/Game/CityDrive/PiataRomana/")))
			if (const FName Name = C->GetStaticMesh()->GetFName(); Name == TEXT("Ground") || Name == TEXT("Markings") || Name == TEXT("Lawns") || Name == TEXT("Far_buildings")) It->SetActorHiddenInGame(true);
	const bool bSquare = bHasSquare = Inner->File.city() == "bucuresti";
	if (!bSquare)   // nothing of the square belongs into another city
		for (TActorIterator<AActor> It(GetWorld()); It; ++It)
			if (It->ActorHasTag(TEXT("CityImport"))) It->SetActorHiddenInGame(true);
	if (bSquare)
		for (const TCHAR* Part : {TEXT("Ground"), TEXT("Markings"), TEXT("Lawns")})
		{
			UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/CityStream/Place/PiataRomana/Square_%s.Square_%s"), Part, Part));
			if (!M) { UE_LOG(LogTemp, Warning, TEXT("City: the ground of the hand-made square is missing (%s). Run Content/Python/import_city_place.py"), Part); continue; }
			UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Holder(), NAME_None, RF_Transient);
			C->SetMobility(EComponentMobility::Static);
			C->SetupAttachment(Holder()->GetRootComponent());
			C->SetStaticMesh(M);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->RegisterComponent();
		}
	// Beyond the last tile there is still ground, deeper than the deepest underpass.
	{
		Mesh Far;
		const float Half = 1500000, Deep = -1400;
		for (const FVector2f& P : {FVector2f(-1, -1), FVector2f(1, -1), FVector2f(1, 1), FVector2f(-1, 1)}) Far.corners.push_back({P.X * Half, P.Y * Half, Deep, 0, 0, 1, 0, 0, 92, 90, 80, 255});
		Far.indices = {0, 2, 1, 0, 3, 2};
		Far.ranges.push_back({static_cast<uint32_t>(citystream::Ground::Plain), 0, 6, 0, 3});
		FBuilt B;
		B.Mesh = Fill(Far, 0, false);
		Put(B.Mesh, false, FVector::ZeroVector)->RegisterComponent();
	}
	// The words on the shop signs of the facade kit are Romanian or Italian.
	if (UMaterialParameterCollection* Signs = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/CityStream/Kit/MPC_Kit.MPC_Kit"), nullptr, LOAD_NoWarn | LOAD_Quiet))
		UKismetMaterialLibrary::SetScalarParameterValue(this, Signs, TEXT("Milan"), Inner->File.city() == "milano" ? 1 : 0);
	if (UMaterialParameterCollection* Road = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/CityStream/Road/MPC_Road.MPC_Road"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		UKismetMaterialLibrary::SetScalarParameterValue(this, Road, TEXT("Wear"), WearOf(Inner->File.city()));
		UKismetMaterialLibrary::SetScalarParameterValue(this, Road, TEXT("Milan"), Inner->File.city() == "milano" ? 1 : 0);
	}
	Inner->Sky = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/CityDrive/Materials/MPC_Weather.MPC_Weather"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		if (It->ActorHasTag(TEXT("CityImport")))
			if (UInstancedStaticMeshComponent* C = It->FindComponentByClass<UInstancedStaticMeshComponent>(); C && C->GetStaticMesh() && C->GetStaticMesh()->GetPathName().Contains(TEXT("_tree_")))
				Inner->Trees.Add(C);
	bOpen = true;
	UE_LOG(LogTemp, Display, TEXT("City: %s with %d tiles, %d of them with facade pieces"), UTF8_TO_TCHAR(Inner->File.city().c_str()), static_cast<int32>(Inner->File.count(Part::Tile)), static_cast<int32>(Inner->File.count(Part::Pieces)));
	return true;
}

void UCityStreamer::Follow(const FVector2D& Metres, const FVector2D& MetresPerSecond)
{
	if (!Inner) return;
	Inner->Car = {Metres.X, Metres.Y};
	Inner->Speed = {MetresPerSecond.X, MetresPerSecond.Y};
}

void UCityStreamer::JumpTo(const FVector2D& Metres)
{
	Follow(Metres, FVector2D::ZeroVector);
	bHurry = true;
	if (Inner) Inner->LastPlan = -1;
}

bool UCityStreamer::IsReady(double Metres) const
{
	if (!bOpen || Inner->LastPlan < 0) return false;
	for (const Want& W : Inner->Wanted)
	{
		if (W.layer == Layer::Sky || W.distance > Metres) continue;
		const FStanding* S = Inner->Standing.Find({W.layer, W.key});
		if (!S || !S->bComplete) return false;
	}
	return true;
}

TArray<FVector3f> UCityStreamer::PostsNear(const FVector2D& Metres) const
{
	TArray<FVector3f> Near;
	if (!bOpen) return Near;
	const Key Here{FMath::FloorToInt32(Metres.X / kTile), FMath::FloorToInt32(Metres.Y / kTile)};
	for (int32 X = -1; X <= 1; ++X)
		for (int32 Y = -1; Y <= 1; ++Y)
			if (const FStanding* S = Inner->Standing.Find({Layer::Body, {Here.x + X, Here.y + Y}})) Near.Append(S->Posts);
	return Near;
}

TArray<FVector> UCityStreamer::LampsNear(const FVector& Place, int32 Most) const
{
	TArray<FVector> Near;
	if (!bOpen) return Near;
	const Key Here{FMath::FloorToInt32(Place.X / kCm / kTile), FMath::FloorToInt32(-Place.Y / kCm / kTile)};
	for (int32 X = -1; X < 2; ++X)
		for (int32 Y = -1; Y < 2; ++Y)
			if (const FStanding* S = Inner->Standing.Find({Layer::Body, {Here.x + X, Here.y + Y}})) Near.Append(S->Lamps);
	Near.Sort([&Place](const FVector& A, const FVector& B) { return FVector::DistSquared2D(A, Place) < FVector::DistSquared2D(B, Place); });
	if (Near.Num() > Most) Near.SetNum(Most);
	return Near;
}

void UCityStreamer::MotionSpots(const FVector& Place, double Metres, TArray<FCityMotionSpot>& To) const
{
	if (!bOpen) return;
	const double Far = FMath::Square(Metres * kCm);
	for (const auto& [At, S] : Inner->Standing)
		if (At.Which == Layer::Detail)
			for (const FCityMotionSpot& Spot : S.Spots)
				if (FVector::DistSquared2D(Spot.At, Place) < Far) To.Add(Spot);
}

AActor* UCityStreamer::Holder()
{
	if (Ground) return Ground;
	FActorSpawnParameters How;
	How.ObjectFlags |= RF_Transient;
	Ground = GetWorld()->SpawnActor<AActor>(How);
	USceneComponent* Root = NewObject<USceneComponent>(Ground);
	Root->SetMobility(EComponentMobility::Static);
	Ground->SetRootComponent(Root);
	Root->RegisterComponent();
	return Ground;
}

// ---- background threads

void UCityStreamer::Start()
{
	const int32 Most = FMath::Max(1, PortionSize.GetValueOnGameThread()), Times = FMath::Max(1, FMath::RoundToInt32(Dense.GetValueOnGameThread()));
	for (const Want& W : Inner->Wanted)
	{
		if (Inner->Running >= kTasks || Inner->Ready.Num() >= 2 * kTasks) return;
		const FPlace At{W.layer, W.key};
		if (Inner->Coming.Contains(At) || Inner->Standing.Contains(At)) continue;
		if (W.layer == Layer::Detail)
		{
			const FStanding* Body = Inner->Standing.Find({Layer::Body, W.key});
			if (!Body || !Body->bComplete) continue;
		}
		Inner->Coming.Add(At);
		++Inner->Running;
		FInner* I = Inner.Get();  // Deinitialize waits for the tasks before this goes
		const int32 Turn = Times, Share512 = Most, FirstTree = Woods, FirstSign = Posts;
		const bool bTrees = Trees.GetValueOnGameThread() == (W.layer == Layer::Body ? 2 : 1);
		I->Tasks.RemoveAllSwap([](const UE::Tasks::FTask& T) { return T.IsCompleted(); });
		I->Tasks.Add(UE::Tasks::Launch(TEXT("CityTile"), [I, At, Turn, Share512, FirstTree, FirstSign, bTrees]
		{
			TSharedPtr<FBuilt> B = MakeShared<FBuilt>();
			B->Place = At;
			if (At.Which == Layer::Sky)
			{
				RawSky Raw;
				B->bGood = I->File.read(At.At, Raw);
				if (B->bGood) B->Mesh = Fill(skyMesh(Raw), MatSky, false);
			}
			else
			{
				RawTile Raw;
				B->bGood = I->File.read(At.At, Raw);
				if (B->bGood && At.Which == Layer::Body)
				{
					B->bRays = true;
					Mesh Floor = groundMesh(Raw);
					B->Wires = Fill(takeOut(Floor, static_cast<uint32_t>(citystream::Ground::Wire)), 0, false);   // cables swing, so they are a mesh of their own
					B->Mesh = Fill(Floor, 0, true);
					Share(wallPieces(Raw), CityKit::Wall, Share512, 1, B->Portions);
				}
				if (B->bGood)
					for (int32 K = 0; K < UE_ARRAY_COUNT(CityStreet::kThings); ++K)
					{
						const CityStreet::FThing& T = CityStreet::kThings[K];
						if (T.bFar ? !bTrees : At.Which != Layer::Detail) continue;
						std::vector<Piece> Things = treePieces(Raw, T.Kind);
						if (T.Variant) Things.erase(std::remove_if(Things.begin(), Things.end(), [&](const Piece& W) { return (T.Of ? CityStreet::ShapeOf(W.x, W.y, T.Of) : CityStreet::VariantOf(T.Kind, At.At.x, At.At.y, W.x, W.y)) != T.Variant; }), Things.end());
						if (T.Down != 0) for (Piece& W : Things) W.z -= T.Down;
						Share(Things, FirstTree + K, T.Of ? 2048 : Share512, 1, B->Portions);   // plants are many and small: fewer, larger lots
					}
				if (B->bGood && At.Which == Layer::Body)
				{
					const Vec2 Middle = centreOf(At.At, kTile);
					for (const Tree& W : Raw.trees)
						if (const double Radius = citydrive::postRadius(W.kind); Radius > 0) B->Posts.Add(FVector3f(static_cast<float>(Middle.x + W.x * .01), static_cast<float>(Middle.y + W.y * .01), static_cast<float>(Radius)));
					for (const Sign& W : Raw.signs)
						if (W.kind == 0) B->Posts.Add(FVector3f(static_cast<float>(Middle.x + W.x * .01), static_cast<float>(Middle.y + W.y * .01), .03f));
					for (const Piece& W : treePieces(Raw, kLamp))
						B->Lamps.Add(FVector(Middle.x * kCm + W.x, -Middle.y * kCm + W.y, W.z) + FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(static_cast<double>(W.yaw))).RotateVector(kLampHead));
				}
				if (B->bGood && At.Which == Layer::Detail) B->Spots = UCityMotion::SpotsOf(Raw);
				if (B->bGood && At.Which == Layer::Detail)
				{
					B->Mesh = Fill(paintMesh(Raw, WearOf(I->File.city())), MatPaint, false);
					for (int32 K = 0; K < UE_ARRAY_COUNT(kSigns); ++K) Share(signPieces(Raw, static_cast<uint8_t>(K), I->File.city() == "milano"), FirstSign + K, Share512, 1, B->Portions);
					RawPieces Pieces;
					if (I->File.has(Part::Pieces, At.At))
					{
						B->bGood = I->File.read(At.At, Pieces);
						if (B->bGood)
							for (const Group& G : Pieces.groups) Share(kitPieces(Pieces, G), CityKit::IndexOf(G.part, G.variant), Share512, Turn, B->Portions);
					}
				}
			}
			I->Done.Enqueue(MoveTemp(B));
			--I->Running;
		}, UE::Tasks::ETaskPriority::BackgroundNormal));
	}
}

// ---- game thread

void UCityStreamer::Finish(UPrimitiveComponent* Part, FStanding& To)
{
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->SetGenerateOverlapEvents(false);
	Part->SetCanEverAffectNavigation(false);
	Part->bAffectDistanceFieldLighting = false;
	Part->RegisterComponent();
	To.Parts.Add(Part);
	++Numbers.Components;
}

UStaticMeshComponent* UCityStreamer::Put(FCityFilled& B, bool bRays, const FVector& Centre)
{
	UStaticMesh* M = NewObject<UStaticMesh>(Holder(), NAME_None, RF_Transient);
	M->NeverStream = true;
	M->bSupportRayTracing = bRays;
	TArray<FStaticMaterial> Slots;
	for (int32 Slot : B.Slots) Slots.Emplace(Materials[Slot]);
	M->SetStaticMaterials(Slots);
	M->SetRenderData(MoveTemp(B.Data));
	M->InitResources();
	M->CalculateExtendedBounds();

	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Holder(), NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Static);
	C->SetRelativeLocation(Centre);
	C->SetupAttachment(Holder()->GetRootComponent());
	C->SetStaticMesh(M);
	C->SetCastShadow(false);
	C->SetVisibleInRayTracing(bRays);
	C->bAffectDynamicIndirectLighting = bRays;
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	return C;
}

/** One small piece of work. True when nothing is left to do for this part of the city. */
bool UCityStreamer::Step(FBuilt& B)
{
	FStanding& S = Inner->Standing.FindOrAdd(B.Place);
	const Vec2 Middle = centreOf(B.Place.At, B.Place.Which == Layer::Sky ? kSkyCell : kTile);
	const FVector Centre(Middle.x * kCm, -Middle.y * kCm, 0);
	const int32 N = B.Next++;
	if (N == 0) S.Lamps = MoveTemp(B.Lamps);
	if (N == 0) { S.Spots = MoveTemp(B.Spots); S.Posts = MoveTemp(B.Posts); }
	if (N == 0 && B.Mesh.Data) Finish(Put(B.Mesh, B.bRays, Centre), S);
	if (N == 0 && B.Wires.Data)
	{
		UStaticMeshComponent* W = Put(B.Wires, false, Centre);
		W->SetCullDistance(40000);
		UCityMotion::Dress(W, 0);
		Finish(W, S);
	}
	const int32 At = N - 1;
	if (B.Portions.IsValidIndex(At))
	{
		FPortion& P = B.Portions[At];
		if (UStaticMesh* M = Kit.IsValidIndex(P.Kit) ? Kit[P.Kit] : nullptr)
		{
			const bool bWall = P.Kit == CityKit::Wall, bRays = bWall ? WallsInRays.GetValueOnGameThread() != 0 : PiecesInRays.GetValueOnGameThread() != 0;
			UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Holder(), NAME_None, RF_Transient);
			C->SetMobility(EComponentMobility::Static);
			C->SetRelativeLocation(Centre);
			C->SetupAttachment(Holder()->GetRootComponent());
			C->SetStaticMesh(M);
			C->SetUseConservativeBounds(true);
			C->SetNumCustomDataFloats(kLooks);
			C->AddInstances(P.Places, false, false, false);
			C->SetCustomData(0, P.Places.Num() - 1, P.Looks, false);
			C->SetVisibleInRayTracing(bRays);
			C->bAffectDynamicIndirectLighting = bRays;
			if (const int32 T = P.Kit - Woods; T >= 0 && T < UE_ARRAY_COUNT(CityStreet::kThings))
			{
				const CityStreet::FThing& How = CityStreet::kThings[T];
				C->SetCastShadow(How.bShadow);
				if (How.Kind <= 1)
				{
					DressTree(C, Inner->bWet);
					Inner->Trees.Add(C);
				}
				else if (How.Of)
				{
					C->InstanceMinDrawDistance = FMath::RoundToInt32(How.From * PlantReach.GetValueOnGameThread() * kCm);
					const float To = How.Draw * PlantReach.GetValueOnGameThread() * kCm;
					C->SetCullDistances(FMath::RoundToInt32(How.bMore ? To : To * .8f), FMath::RoundToInt32(To));
				}
				else if (How.Draw > 0) C->SetCullDistances(FMath::RoundToInt32(How.Draw * .85f * kCm), FMath::RoundToInt32(How.Draw * kCm));
				UCityMotion::Dress(C, How.Kind);
			}
			if (const int32 Small = P.Kit - CityKit::First(TEXT("x_cu_gas")); Small >= 0 && Small < 13 * CityKit::Variants)
			{
				const int32 Family = Small / CityKit::Variants;   // small things of the fronts, in the order of closeup::Family: pipes (6) and cables (5) are seen from further away
				const float Draw = Family == 6 ? 260 : Family == 5 ? 150 : 90;
				C->SetCullDistances(FMath::RoundToInt32(Draw * .85f * kCm), FMath::RoundToInt32(Draw * kCm));
				C->SetCastShadow(Family != 3 && Family != 4 && Family != 8);   // paper, plates and grilles lie flat on the wall
			}
			Finish(C, S);
			S.Copies += P.Places.Num();
			Numbers.Copies += P.Places.Num();
		}
		P = FPortion();
	}
	if (B.Next <= B.Portions.Num()) return false;
	S.bComplete = true;
	Inner->Coming.Remove(B.Place);
	(B.Place.Which == Layer::Body ? Numbers.Bodies : B.Place.Which == Layer::Detail ? Numbers.Details : Numbers.Skylines)++;
	return true;
}

void UCityStreamer::PutUp(double Until)
{
	TSharedPtr<FBuilt> New;
	while (Inner->Done.Dequeue(New))
	{
		if (!New->bGood)
		{
			// A damaged tile stays empty; it must not stop the drive or be read again every frame.
			++Numbers.Damaged;
			UE_LOG(LogTemp, Error, TEXT("City: tile %d,%d is damaged"), New->Place.At.x, New->Place.At.y);
			Inner->Standing.FindOrAdd(New->Place).bComplete = true;
			Inner->Coming.Remove(New->Place);
			continue;
		}
		Inner->Ready.Add(New);
	}
	bool bFirst = true;
	while (!Inner->Ready.IsEmpty() && (bFirst || FPlatformTime::Seconds() < Until))
	{
		bFirst = false;
		const double Before = FPlatformTime::Seconds();
		FBuilt& B = *Inner->Ready[0];
		const bool bMesh = B.Next == 0, bDone = Step(B);
		const float Took = static_cast<float>((FPlatformTime::Seconds() - Before) * 1000);
		if (Took > Numbers.LongestStepMs) { Numbers.LongestStepMs = Took; Numbers.LongestStep = bMesh ? TEXT("mesh") : B.Place.Which == Layer::Body ? TEXT("walls") : TEXT("pieces"); }
		if (bDone) Inner->Ready.RemoveAt(0);
	}
}

void UCityStreamer::TakeDown(double Until)
{
	while (!Inner->Leaving.IsEmpty() && FPlatformTime::Seconds() < Until)
	{
		const double Before = FPlatformTime::Seconds();
		if (UPrimitiveComponent* C = Inner->Leaving.Pop(EAllowShrinking::No).Get())
		{
			C->DestroyComponent();
			--Numbers.Components;
		}
		const float Took = static_cast<float>((FPlatformTime::Seconds() - Before) * 1000);
		if (Took > Numbers.LongestStepMs) { Numbers.LongestStepMs = Took; Numbers.LongestStep = TEXT("removal"); }
	}
}

void UCityStreamer::Plan()
{
	const double Now = GetWorld()->GetRealTimeSeconds();
	if (Inner->LastPlan >= 0 && Now - Inner->LastPlan < .2) return;
	Inner->LastPlan = Now;
	Inner->Planner->move(Inner->Car, Inner->Speed);
	Inner->Wanted = Inner->Planner->wanted();
	for (auto It = Inner->Standing.CreateIterator(); It; ++It)
	{
		if (!It->Value.bComplete || !Inner->Planner->leaves(It->Key.Which, It->Key.At)) continue;
		if (It->Key.Which == Layer::Body && (Inner->Standing.Contains({Layer::Detail, It->Key.At}) || Inner->Coming.Contains({Layer::Detail, It->Key.At}))) continue;
		Inner->Leaving.Append(It->Value.Parts);
		Numbers.Copies -= It->Value.Copies;
		--(It->Key.Which == Layer::Body ? Numbers.Bodies : It->Key.Which == Layer::Detail ? Numbers.Details : Numbers.Skylines);
		It.RemoveCurrent();
	}
	Numbers.Waiting = 0;
	Numbers.NearestHole = -1;
	for (const Want& W : Inner->Wanted)
	{
		const FStanding* S = Inner->Standing.Find({W.layer, W.key});
		if (S && S->bComplete) continue;
		++Numbers.Waiting;
		if (W.layer == Layer::Body && Numbers.NearestHole < 0) Numbers.NearestHole = FMath::FloorToInt32(W.distance);
	}
}

void UCityStreamer::Tick(float DeltaSeconds)
{
	const double Began = FPlatformTime::Seconds();
	if (const bool bWet = Inner->Sky && UKismetMaterialLibrary::GetScalarParameterValue(this, Inner->Sky, TEXT("Wetness")) > .05f; bWet != Inner->bWet)
	{
		Inner->bWet = bWet;
		Inner->Trees.RemoveAllSwap([](const TWeakObjectPtr<UInstancedStaticMeshComponent>& C) { return !C.IsValid(); });
		for (const TWeakObjectPtr<UInstancedStaticMeshComponent>& C : Inner->Trees) DressTree(C.Get(), bWet);
	}
	Plan();
	Start();
	const double Until = Began + (bHurry ? 1000. : StepMs.GetValueOnGameThread()) / 1000;
	PutUp(Until);
	TakeDown(Until);
	if (bHurry && Numbers.Waiting == 0) bHurry = false;
	Numbers.SpentMs = static_cast<float>((FPlatformTime::Seconds() - Began) * 1000);
}
