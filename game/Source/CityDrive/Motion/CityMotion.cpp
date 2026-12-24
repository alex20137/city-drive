#include "Motion/CityMotion.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Game/CityDriveManager.h"
#include "Game/CityWeather.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Stream/CityStreamer.h"
#include "UObject/UObjectIterator.h"
#include "citystream/Stream.h"

namespace
{
	TAutoConsoleVariable<int32> Motion(TEXT("City.Motion"), 1, TEXT("0: nothing moves but the traffic and the people"));
	TAutoConsoleVariable<float> WindMetres(TEXT("City.Motion.WindMetres"), 60.f, TEXT("Trees and plants move in the wind this far from the eye"));
	TAutoConsoleVariable<int32> WindShadows(TEXT("City.Motion.WindShadows"), 0, TEXT("1: the shadows of trees move too (dear)"));
	TAutoConsoleVariable<int32> CloudsOn(TEXT("City.Motion.Clouds"), 1, TEXT("0: no cloud shadows"));
	TAutoConsoleVariable<int32> ThingsOn(TEXT("City.Motion.Things"), 1, TEXT("0: no birds, leaves, flags, steam and umbrellas"));

	// For pictures: City.At x,y,degrees puts the car somewhere else, so that one run can show many places.
	FAutoConsoleCommandWithWorldAndArgs AtCommand(TEXT("City.At"), TEXT("x y degrees, as for -At"), FConsoleCommandWithWorldAndArgsDelegate::CreateStatic([](const TArray<FString>& Args, UWorld* World) {
		ACityDriveManager* M = Cast<ACityDriveManager>(UGameplayStatics::GetActorOfClass(World, ACityDriveManager::StaticClass()));
		if (M && Args.Num() == 3 && !M->Drive().standAt(FCString::Atod(*Args[0]), FCString::Atod(*Args[1]), FMath::DegreesToRadians(FCString::Atod(*Args[2])))) UE_LOG(LogTemp, Error, TEXT("CityTest: no street at City.At %s"), *Args[0]);
	}));

	constexpr int32 Floats = 4;
	constexpr double M2 = 100;   // centimetres in a metre
	const FTransform Hidden(FQuat::Identity, FVector(0, 0, -100000), FVector(.0001));
	bool IsShown(const FTransform& T) { return T.GetLocation().Z > -50000; }

	double Chance(uint32 A, uint32 B = 0, uint32 C = 0)   // 0 to 1, always the same for the same three numbers
	{
		uint64 V = (uint64(A) * 1000003u + B) * 1000003u + C;
		V ^= V >> 33; V *= 0xff51afd7ed558ccdULL; V ^= V >> 33; V *= 0xc4ceb9fe1a85ec53ULL; V ^= V >> 33;
		return static_cast<double>(V >> 40) / (1 << 24);
	}
	double Ease(double T) { T = FMath::Clamp(T, 0., 1.); return T * T * (3 - 2 * T); }
	/** The same gusts as in the materials (Content/Python/city_motion.py): they run with the wind at 7 and 9 metres a second. */
	double Gust(const FVector& P, const FVector2D& D, double T)
	{
		const double A = (P.X * D.X + P.Y * D.Y) / M2, B = (P.Y * D.X - P.X * D.Y) / M2;
		const double G1 = .5 + .5 * FMath::Sin(6.2832 * (A - 7 * T) / 63 + 1.3 * FMath::Sin(B / 19)), G2 = .5 + .5 * FMath::Sin(6.2832 * (A - 9 * T) / 23 + 2.1 + B / 11), G3 = .65 + .35 * FMath::Sin(T * .11 + A / 170);
		return G1 * G1 * (.35 + .65 * G2) * G3;
	}

	struct FAirOf { float Mean, Gusts, Clouds; };
	const FAirOf Airs[] = {{.22f, .55f, .72f}, {.45f, .9f, 0.f}, {.12f, .35f, 0.f}, {.03f, .05f, 0.f}};   // clear, rain, dusk, night fog
	const int32 Pools[] = {45, 45, 45, 22, 60, 2, 8, 6, 64, 40};
	const TCHAR* const Shapes[] = {TEXT("Pigeon_Stand"), TEXT("Pigeon_Peck"), TEXT("Pigeon_Fly"), TEXT("Bird_Far"), TEXT("Leaf_Dry"), TEXT("Plastic_Bag"), TEXT("Flag"), TEXT("Tarpaulin"), TEXT("Umbrella"), TEXT("Puff")};
	const float Reach[] = {60, 60, 90, 0, 38, 70, 130, 120, 0, 70};
	const bool Shades[] = {true, true, false, false, false, false, false, true, true, false};
}

bool UCityMotion::IsOn() { static const bool bStill = FParse::Param(FCommandLine::Get(), TEXT("Still")); return !bStill && Motion.GetValueOnAnyThread() != 0; }
TStatId UCityMotion::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UCityMotion, STATGROUP_Tickables); }

TArray<FCityMotionSpot> UCityMotion::SpotsOf(const citystream::RawTile& Tile)
{
	TArray<FCityMotionSpot> All;
	const citystream::Vec2 Middle = citystream::centreOf(Tile.key);
	std::vector<citystream::Piece> One;
	for (uint8 Kind = FCityMotionSpot::Pigeons; Kind <= FCityMotionSpot::Tarp; ++Kind)
	{
		One = citystream::treePieces(Tile, Kind);   // place, height of the pavement and turn as for every other thing
		size_t N = 0;
		for (const citystream::Tree& T : Tile.trees)
		{
			if (T.kind != Kind || N >= One.size()) continue;
			const citystream::Piece& P = One[N++];
			FCityMotionSpot& S = All.AddDefaulted_GetRef();
			S.At = FVector(Middle.x * M2 + P.x, -Middle.y * M2 + P.y, P.z);
			S.Yaw = P.yaw;
			S.Kind = Kind;
			S.Value = T.size;
			S.Id = HashCombineFast(HashCombineFast(::GetTypeHash(Tile.key.x), ::GetTypeHash(Tile.key.y)), HashCombineFast(uint32(uint16(T.x)) << 16 | uint16(T.y), Kind)) | 1u;
		}
	}
	return All;
}

void UCityMotion::Dress(UStaticMeshComponent* C, uint8 Kind)
{
	if (!C) return;
	C->ShadowCacheInvalidationBehavior = WindShadows.GetValueOnGameThread() ? EShadowCacheInvalidationBehavior::Auto : EShadowCacheInvalidationBehavior::Rigid;
	C->SetWorldPositionOffsetDisableDistance(FMath::RoundToInt32(WindMetres.GetValueOnGameThread() * M2));
	C->SetEvaluateWorldPositionOffset(IsOn());
}

void UCityMotion::Begin()
{
	bBegan = true;
	FString Season(TEXT("summer"));
	FParse::Value(FCommandLine::Get(), TEXT("-Season="), Season);
	FParse::Value(FCommandLine::Get(), TEXT("-Seed="), Seed);
	bCold = Season == TEXT("winter") || Season == TEXT("autumn") || FParse::Param(FCommandLine::Get(), TEXT("Cold"));
	const double Turn = FMath::DegreesToRadians(200 + 80 * Chance(Seed, 1));   // mostly from the west
	Wind = FVector2D(-FMath::Cos(Turn), FMath::Sin(Turn));
	bMilan = Manager->WholeCity() == TEXT("milano");
	Values = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/CityDrive/Motion/MPC_Motion.MPC_Motion"));
	KitValues = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/CityStream/Kit/MPC_Kit.MPC_Kit"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	CloudShadow = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/CityDrive/Motion/M_Cloud_Shadow.M_Cloud_Shadow"));
	if (!Values) UE_LOG(LogTemp, Warning, TEXT("Motion: nothing to move with. Run Content/Python/import_motion.py"));

	FActorSpawnParameters How;
	How.ObjectFlags |= RF_Transient;
	Holder = GetWorld()->SpawnActor<AActor>(How);
	USceneComponent* Root = NewObject<USceneComponent>(Holder);
	Holder->SetRootComponent(Root);
	Root->RegisterComponent();
	for (int32 I = 0; I < Swarms; ++I)
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/CityDrive/Motion/%s.%s"), Shapes[I], Shapes[I]));
		if (!Mesh) continue;
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Holder);
		C->SetMobility(EComponentMobility::Movable);
		C->SetupAttachment(Root);
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetCanEverAffectNavigation(false);
		C->SetCastShadow(Shades[I]);
		C->SetVisibleInRayTracing(I == Umbrella);
		C->bAffectDynamicIndirectLighting = false;
		C->bAffectDistanceFieldLighting = false;
		C->SetNumCustomDataFloats(Floats);
		C->SetHasPerInstancePrevTransforms(true);
		if (Reach[I] > 0) C->SetCullDistances(FMath::RoundToInt32(Reach[I] * 80), FMath::RoundToInt32(Reach[I] * M2));
		C->RegisterComponent();
		Meshes.Add(C);
		FSwarm& S = Swarm[I];
		S.Mesh = C;
		S.Now.Init(Hidden, Pools[I]);
		S.Was = S.Now;
		S.Data.SetNumZeroed(Pools[I] * Floats);
		C->AddInstances(S.Now, false, true, false);
	}

	// The hand-made square has flocks that stand like stones. Living ones take their place.
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (!It->ActorHasTag(TEXT("CityImport")) || It->IsHidden()) continue;
		TInlineComponentArray<UStaticMeshComponent*> Parts(*It);
		for (UStaticMeshComponent* C : Parts)
		{
			if (!C->GetStaticMesh() || !C->GetStaticMesh()->GetPathName().Contains(TEXT("street3_pigeons"))) continue;
			OldPigeons.Add(C);
			const auto Flock = [&](const FTransform& T) {
				FCityMotionSpot& S = OfSquare.AddDefaulted_GetRef();
				S.At = T.GetLocation(); S.Kind = FCityMotionSpot::Pigeons; S.Value = C->GetStaticMesh()->GetPathName().Contains(TEXT("_a")) ? 6 : 3; S.Id = 0x80000000u + OfSquare.Num();
			};
			if (const UInstancedStaticMeshComponent* Many = Cast<UInstancedStaticMeshComponent>(C))
				for (int32 I = 0; I < Many->GetInstanceCount(); ++I) { FTransform T; Many->GetInstanceTransform(I, T, true); Flock(T); }
			else Flock(C->GetComponentTransform());
		}
	}
}

void UCityMotion::Show(ESwarm Which, int32 Slot, const FTransform& At, float A, float B, float C, float D)
{
	FSwarm& S = Swarm[Which];
	if (!S.Mesh || !S.Now.IsValidIndex(Slot)) return;
	S.Now[Slot] = At;
	const float New[Floats] = {A, B, C, D};
	if (FMemory::Memcmp(&S.Data[Slot * Floats], New, sizeof New) == 0) return;
	FMemory::Memcpy(&S.Data[Slot * Floats], New, sizeof New);
	S.bDirty = true;
}

void UCityMotion::Clear()
{
	for (FSwarm& S : Swarm)
	{
		Swap(S.Now, S.Was);
		for (FTransform& T : S.Now) T = Hidden;
	}
}

void UCityMotion::Send()
{
	for (FSwarm& S : Swarm)
	{
		if (!S.Mesh) continue;
		const bool bEmpty = !S.Now.ContainsByPredicate(&IsShown);
		if (bEmpty && S.bEmpty) continue;
		S.bEmpty = bEmpty;
		// What has just come up from below or goes back there must not streak across the picture.
		for (int32 I = 0; I < S.Now.Num(); ++I) if (!IsShown(S.Now[I]) || !IsShown(S.Was[I])) S.Was[I] = S.Now[I];
		if (S.bDirty) S.Mesh->SetCustomData(0, S.Now.Num() - 1, S.Data, false);
		S.bDirty = false;
		S.Mesh->BatchUpdateInstancesTransforms(0, S.Now, S.Was, true, true, false);
	}
}

void UCityMotion::Tick(float DeltaSeconds)
{
	if (!Manager) Manager = Cast<ACityDriveManager>(UGameplayStatics::GetActorOfClass(this, ACityDriveManager::StaticClass()));
	if (!Weather) Weather = Cast<ACityWeather>(UGameplayStatics::GetActorOfClass(this, ACityWeather::StaticClass()));
	if (!Manager || !Weather || !Manager->Drive().running()) return;
	if (!bBegan) Begin();
	const bool bWant = IsOn(), bRain = Weather->Preset == ECityWeather::Rain;
	SinceDress += DeltaSeconds;
	static float ShownMetres = -1; static int32 ShownShadows = -1;
	if (bWant != bOn || ShownMetres != WindMetres.GetValueOnGameThread() || ShownShadows != WindShadows.GetValueOnGameThread())
	{
		bOn = bWant; ShownMetres = WindMetres.GetValueOnGameThread(); ShownShadows = WindShadows.GetValueOnGameThread();
		for (TObjectIterator<UStaticMeshComponent> It; It; ++It)   // only after a switch was turned
			if (It->GetWorld() == GetWorld() && It->WorldPositionOffsetDisableDistance > 0) { Dress(*It, 0); It->MarkRenderStateDirty(); }
		for (const TWeakObjectPtr<UStaticMeshComponent>& C : OldPigeons) if (C.IsValid()) C->SetVisibility(!bOn);
	}
	bWet = bRain;
	Was = Now;
	// The drive's own clock, so that the same moment of the same drive looks the same. Before it starts and after it has ended time goes on by itself.
	if (bOn) Now = Manager->IsOver() ? Now + DeltaSeconds : Manager->Drive().time() + 100 * Chance(Seed, 2);
	if (Now < Was || Now - Was > 1) Was = Now;
	const APlayerCameraManager* Eyes = UGameplayStatics::GetPlayerCameraManager(this, 0);
	const FVector Eye = Eyes ? Eyes->GetCameraLocation() : FVector::ZeroVector;
	const citybridge::EgoView& Ego = Manager->Drive().ego();
	const FVector Car(Ego.at.cm.x, Ego.at.cm.y, Ego.at.cm.z);
	const double Yaw = FMath::DegreesToRadians(Ego.at.yawDeg);
	CarSpeed = Ego.speedKmh / 3.6;

	Blow(Eye);
	Clouds();
	Clear();
	if (bOn && ThingsOn.GetValueOnGameThread())
	{
		SinceGather += DeltaSeconds;
		if (SinceGather > .5 || FVector::DistSquared2D(Car, LastCar) > FMath::Square(3000.)) { SinceGather = 0; Gather(Eye); }
		Pigeons(Car, FVector(FMath::Cos(Yaw), FMath::Sin(Yaw), 0) * CarSpeed * M2);
		Birds(Eye);
		Kerbs();
		Air(Eye);
		Cloth();
		Umbrellas();
	}
	Tram(Eye, DeltaSeconds);
	LastCar = Car;
	Send();
}

// ---- values for the materials

void UCityMotion::Blow(const FVector& Eye)
{
	if (!Values) return;
	const FAirOf& A = Airs[static_cast<int32>(Weather->Preset)];
	const auto Number = [&](const TCHAR* Name, double V) { UKismetMaterialLibrary::SetScalarParameterValue(this, Values, Name, static_cast<float>(V)); };
	Number(TEXT("Time"), Now);
	Number(TEXT("TimeBefore"), Was);
	UKismetMaterialLibrary::SetVectorParameterValue(this, Values, TEXT("Wind"), FLinearColor(Wind.X, Wind.Y, bOn ? A.Mean : 0, bOn ? A.Gusts : 0));
	UKismetMaterialLibrary::SetVectorParameterValue(this, Values, TEXT("Eye"), FLinearColor(Eye.X, Eye.Y, Eye.Z, WindMetres.GetValueOnGameThread() * M2));
	if (KitValues) UKismetMaterialLibrary::SetScalarParameterValue(this, KitValues, TEXT("Clock"), static_cast<float>(Now));
}

void UCityMotion::Clouds()
{
	// A light function on the sun, only under a clear sky; otherwise there is none and it costs nothing.
	UDirectionalLightComponent* Sun = Weather->FindComponentByClass<UDirectionalLightComponent>();
	const float Strength = bOn && CloudsOn.GetValueOnGameThread() ? Airs[static_cast<int32>(Weather->Preset)].Clouds : 0;
	if (!Sun || !CloudShadow || !Values) return;
	if (Strength > 0 && !Sun->LightFunctionMaterial) { Sun->SetLightFunctionFadeDistance(400000); Sun->SetLightFunctionMaterial(CloudShadow); }
	if (Strength <= 0 && Sun->LightFunctionMaterial == CloudShadow) Sun->SetLightFunctionMaterial(nullptr);
	if (Strength <= 0) return;
	const FVector D = Sun->GetForwardVector();
	UKismetMaterialLibrary::SetVectorParameterValue(this, Values, TEXT("Sun"), FLinearColor(D.X, D.Y, D.Z, Strength));
}

// ---- places

void UCityMotion::Gather(const FVector& Eye)
{
	Near.Reset();
	const UCityStreamer* City = GetWorld()->GetSubsystem<UCityStreamer>();
	if (City && City->IsOpen()) City->MotionSpots(Eye, 130, Near);
	if (!City || !City->IsOpen() || City->HasSquare())
		for (const FCityMotionSpot& S : OfSquare) if (FVector::DistSquared2D(S.At, Eye) < FMath::Square(130 * M2)) Near.Add(S);
	Near.Sort([&Eye](const FCityMotionSpot& A, const FCityMotionSpot& B) { const double X = FVector::DistSquared2D(A.At, Eye), Y = FVector::DistSquared2D(B.At, Eye); return X != Y ? X < Y : A.Id < B.Id; });
	// A flock keeps its slot as long as it is among the nearest.
	TArray<const FCityMotionSpot*> Want;
	for (const FCityMotionSpot& S : Near) if (S.Kind == FCityMotionSpot::Pigeons && Want.Num() < UE_ARRAY_COUNT(Flocks) && FVector::DistSquared2D(S.At, Eye) < FMath::Square(75 * M2)) Want.Add(&S);
	for (FFlock& F : Flocks)
	{
		const int32 At = Want.IndexOfByPredicate([&F](const FCityMotionSpot* S) { return F.bUsed && S->Id == F.Id; });
		if (At == INDEX_NONE) F.bUsed = false; else Want.RemoveAt(At);
	}
	for (const FCityMotionSpot* S : Want)
		for (FFlock& F : Flocks)
			if (!F.bUsed) { F = FFlock(); F.bUsed = true; F.Id = S->Id; F.Spot = *S; break; }
}

// ---- birds

void UCityMotion::Pigeons(const FVector& Car, const FVector& Speed)
{
	const double V = Speed.Size() / M2;
	for (int32 F = 0; F < UE_ARRAY_COUNT(Flocks); ++F)
	{
		FFlock& K = Flocks[F];
		if (!K.bUsed) continue;
		const FVector To = K.Spot.At - Car;
		const double Far = To.Size2D() / M2, Ahead = V > .5 ? FVector::DotProduct(To, Speed) / Speed.Size() / M2 : 0;
		// They do not wait for the bumper: about a second and a half before a car is level with them they are gone.
		if (K.Fled < 0 && !bWet && V > 1.5 && Far < 16 && Ahead > -2 && Ahead < 3 + 1.5 * V) { K.Fled = Now; K.Side = FVector::CrossProduct(Speed, To).Z >= 0 ? 1 : -1; if (Ahead > 1) K.Back = -1; }
		if (K.Fled >= 0 && K.Back < 0 && Now - K.Fled > 25 && (Far > 35 || V < .5)) K.Back = Now;
		if (K.Back >= 0 && Now - K.Back > 6) K.Fled = K.Back = -1;
		const int32 Count = FMath::Clamp<int32>(K.Spot.Value, 1, 9);
		const FVector Off = V > .5 && K.Fled == Now ? Speed.GetSafeNormal2D() : FVector::ZeroVector;
		if (!Off.IsZero()) K.Spot.Yaw = FMath::RadiansToDegrees(FMath::Atan2(Off.Y, Off.X)) + 62 * K.Side;   // away from the street and a little along it
		for (int32 I = 0; I < Count; ++I)
		{
			const int32 Slot = F * 9 + I;
			const uint32 Who = K.Id ^ Seed * 2654435761u;
			const double Phase = Chance(Who, I, 1), Step = 2.6 + 2.2 * Chance(Who, I, 2), T = Now / Step + Phase, Turn = FMath::FloorToDouble(T), Part = T - Turn;
			const auto Place = [&](double N) {   // where a bird stands in its Nth rest; one time in three it stays where it was
				if (Chance(Who, I, 100 + uint32(int64(N))) < .34) N -= 1;
				const double A = 6.2832 * Chance(Who, I * 31 + 7, uint32(int64(N))), R = 105 * FMath::Sqrt(Chance(Who, I * 31 + 8, uint32(int64(N))));
				return FVector(R * FMath::Cos(A), R * FMath::Sin(A), 0);
			};
			const FVector From = Place(Turn - 1), Goal = Place(Turn);
			const double Walk = Ease(Part / .34);
			FVector At = K.Spot.At + FMath::Lerp(From, Goal, Walk);
			const bool bWalks = Part < .34 && !From.Equals(Goal, 1);
			double Yaw = From.Equals(Goal, 1) ? 360 * Chance(Who, I, 5) : FMath::RadiansToDegrees(FMath::Atan2(Goal.Y - From.Y, Goal.X - From.X));
			if (bWalks) At.Z += 1.6 * FMath::Abs(FMath::Sin(Part / .34 * 18.8));   // hops
			const double Size = .94 + .12 * Chance(Who, I, 3), Tone = Chance(Who, I, 4);
			const double Late = .45 * Chance(Who, I, 6);
			double Out = K.Fled >= 0 ? Now - K.Fled - Late : -1;
			if (K.Back >= 0) Out = 4.2 - (Now - K.Back - Late * 3);   // the same way back, slower at the end
			if (Out > 4.2) continue;
			if (Out > 0)
			{
				const double S = Out < 2 ? 1.4 * Out + 1.7 * Out * Out : 9.6 + 8.2 * (Out - 2), H = FMath::Min(.8 * Out + 1.25 * Out * Out, 13.);
				const double Dir = FMath::DegreesToRadians(K.Spot.Yaw + 46 * (Chance(Who, I, 9) - .5));
				At += FVector(FMath::Cos(Dir) * S, FMath::Sin(Dir) * S, H + .25) * M2;
				Yaw = FMath::RadiansToDegrees(Dir) + (K.Back >= 0 ? 180 : 0);
				const double Up = K.Back >= 0 ? -8 : FMath::Lerp(38., 12., FMath::Min(Out / 1.5, 1.));
				Show(Fly, Slot, FTransform(FRotator(Up, Yaw, 0), At, FVector(Size)), Phase * 6.28f, K.Back >= 0 ? .7f : 1.f, Tone);
				continue;
			}
			const bool bPecks = !bWalks && !bWet && FMath::Frac(Now * 1.3 + Phase * 7) < .45 && Chance(Who, I, 300 + uint32(int64(Turn))) < .7;
			Show(bPecks ? Peck : Stand, Slot, FTransform(FRotator(0, Yaw, 0), At, FVector(Size)), 0, 0, Tone);
		}
	}
}

/** Rooks and gulls that turn high over the roofs, one company to every 700 m; the two nearest are drawn. */
void UCityMotion::Birds(const FVector& Eye)
{
	if (bWet || Weather->Preset == ECityWeather::NightFog) return;
	constexpr double Cell = 70000;
	struct FGroup { FVector At; uint32 Id; double Far; };
	TArray<FGroup, TInlineAllocator<9>> All;
	const int32 X0 = FMath::FloorToInt32(Eye.X / Cell), Y0 = FMath::FloorToInt32(Eye.Y / Cell);
	for (int32 X = X0 - 1; X <= X0 + 1; ++X)
		for (int32 Y = Y0 - 1; Y <= Y0 + 1; ++Y)
		{
			const uint32 Id = HashCombineFast(::GetTypeHash(X), ::GetTypeHash(Y)) ^ Seed;
			const FVector At((X + .2 + .6 * Chance(Id, 1)) * Cell, (Y + .2 + .6 * Chance(Id, 2)) * Cell, 5200 + 3500 * Chance(Id, 3));
			All.Add({At, Id, FVector::Dist2D(At, Eye)});
		}
	All.Sort([](const FGroup& A, const FGroup& B) { return A.Far < B.Far; });
	for (int32 G = 0; G < 2; ++G)
		for (int32 I = 0; I < 5 + static_cast<int32>(6 * Chance(All[G].Id, 4)); ++I)
		{
			const uint32 Id = All[G].Id;
			const double R = 1500 + 2300 * Chance(Id, 5, I), Way = Chance(Id, 6) < .5 ? 1 : -1, A = Way * Now * 850 / R + 6.2832 * Chance(Id, 7, I);
			const FVector Drift(1800 * FMath::Sin(Now * .021 + Id % 7), 1800 * FMath::Cos(Now * .017), 0);
			const FVector At = All[G].At + Drift + FVector(R * FMath::Cos(A), R * FMath::Sin(A), 500 * FMath::Sin(Now * .13 + I * 1.7) + 1300 * (Chance(Id, 8, I) - .5));
			const float Beats = FMath::Clamp(static_cast<float>(2.2 * FMath::Sin(Now * .45 + I * 2.4) - .4), 0.f, 1.f);   // a few strokes, then they glide
			Show(Far, G * 11 + I, FTransform(FRotator(0, FMath::RadiansToDegrees(A) + 90 * Way, 22 * Way), At, FVector(1)), I * .9f, .12f + .6f * Beats, bMilan ? .2f : .0f);
		}
}

// ---- leaves and a bag

void UCityMotion::Kerbs()
{
	if (bWet) return;   // wet leaves stick
	const double Breeze = Weather->Preset == ECityWeather::NightFog ? 0 : 1;
	int32 Run = 0, Bags = 0;
	for (const FCityMotionSpot& S : Near)
	{
		if (Breeze <= 0) break;
		const FVector Along = FRotator(0, S.Yaw, 0).Vector(), Side(-Along.Y, Along.X, 0);
		const double Way = Along.X * Wind.X + Along.Y * Wind.Y >= 0 ? 1 : -1;
		if (S.Kind == FCityMotionSpot::Drift && Run < 6)
		{
			for (int32 I = 0; I < 10; ++I)
			{
				// It rests and runs by turns: the speed is V (1 + sin), never backwards. After 14 m another leaf takes its place.
				const double V = .35 + .5 * Chance(S.Id, 1, I), W = .55 + .5 * Chance(S.Id, 2, I), P = 6.2832 * Chance(S.Id, 3, I), Length = 14;
				const double Gone = V * (Now - FMath::Cos(W * Now + P) / W) + Length * Chance(S.Id, 4, I), X = Gone - Length * FMath::FloorToDouble(Gone / Length), Fast = .5 + .5 * FMath::Sin(W * Now + P);
				const double Small = Ease(X / .6) * Ease((Length - X) / .6) * (.7 + .6 * Chance(S.Id, 5, I));
				const double Up = Fast * FMath::Abs(FMath::Sin(Gone * 2.3 + P)) * (2 + 12 * Chance(S.Id, 6, I));
				const FVector At = S.At + Along * (Way * (X - Length / 2) * M2) + Side * (16 * (Chance(S.Id, 7, I) - .5) + 5 * FMath::Sin(Gone * 1.7)) + FVector(0, 0, -11.6 + Up);
				Show(Leaf, Run * 10 + I, FTransform(FRotator(Fast * 160 * FMath::Sin(Gone * 3.1), Gone * 140 + 57 * P, Fast * 120 * FMath::Sin(Gone * 2.3 + 1)), At, FVector(FMath::Max(.01, Small))), static_cast<float>(Chance(S.Id, 8, I)));
			}
			++Run;
		}
		if (S.Kind == FCityMotionSpot::Bag && Bags < Pools[Bag] && FVector::DistSquared2D(S.At, LastCar) < FMath::Square(70 * M2))
		{
			// Back and forth within three metres on the pavement, along it and never towards the lane.
			const double A = Now * .23 + S.Id % 13, X = 1.5 * FMath::Sin(A) + .5 * FMath::Sin(2.7 * A + 1), Fast = FMath::Abs(FMath::Cos(A));
			const FVector At = S.At + Along * (X * M2) + Side * (14 * FMath::Sin(1.9 * A)) + FVector(0, 0, 26 * Fast * FMath::Square(FMath::Sin(3.3 * A)));
			Show(Bag, Bags++, FTransform(FRotator(25 * Fast * FMath::Sin(4 * A), 60 * X + 30 * FMath::Sin(A * 2.2), 30 * Fast * FMath::Sin(3.1 * A)), At, FVector(1)), static_cast<float>(Chance(S.Id, 9)));
		}
	}
}

// ---- steam and exhaust

void UCityMotion::Air(const FVector& Eye)
{
	if (!bCold) return;
	int32 Slot = 0;
	const auto Cloud = [&](const FVector& At, double Metres, double Thick, double Spin) {
		if (Slot >= Pools[Puff]) return;
		// Sheets that look at the driver. Close to the eye they fade, so that none fills the windscreen.
		const FVector Look = Eye - At;
		const double Fade = FMath::Clamp((Look.Size() / M2 - 4) / 5, 0., 1.);
		Show(Puff, Slot++, FTransform(FRotationMatrix::MakeFromXZ(Look, FVector::UpVector).ToQuat(), At, FVector(Metres)), static_cast<float>(Thick * Fade), static_cast<float>(Spin));
	};
	int32 Holes = 0;
	for (const FCityMotionSpot& S : Near)
	{
		if (S.Kind != FCityMotionSpot::Steam || Holes >= 3) continue;
		++Holes;
		for (int32 I = 0; I < 5; ++I)
		{
			const double T = Now * .21 + I * .2 + Chance(S.Id, 1), Age = T - FMath::FloorToDouble(T), Lean = Age * Age * (60 + 140 * Gust(S.At, Wind, Now));
			Cloud(S.At + FVector(Wind.X * Lean, Wind.Y * Lean, 12 + 210 * Age), .3 + 1.1 * Age, .30 * Ease(Age / .15) * (1 - Ease(Age)), I * 1.7 + FMath::FloorToDouble(T) * 2.4);
		}
	}
	// Exhaust shows behind cars that stand or crawl in the cold.
	int32 Cars = 0;
	for (const citybridge::VehicleView& V : Manager->Drive().moving())
	{
		if (Cars >= 7) break;
		if (V.model > citybridge::Model::Bus || (V.id % 5) == 0) continue;   // trams and bicycles have none, one car in five is electric
		const FVector At(V.at.cm.x, V.at.cm.y, V.at.cm.z);
		if (FVector::DistSquared2D(At, Eye) > FMath::Square(45 * M2) || FVector::DistSquared2D(At, Eye) < FMath::Square(4 * M2)) continue;
		++Cars;
		const double Yaw = FMath::DegreesToRadians(V.at.yawDeg);
		const FVector Ahead(FMath::Cos(Yaw), FMath::Sin(Yaw), 0), Side(-Ahead.Y, Ahead.X, 0), Pipe = At - Ahead * (V.length * 50 + 8) + Side * (V.width * 28) + FVector(0, 0, 27);
		for (int32 I = 0; I < 3; ++I)
		{
			const double T = Now * .75 + I / 3. + Chance(V.id, 1), Age = T - FMath::FloorToDouble(T);
			Cloud(Pipe - Ahead * (75 * Age) + FVector(Wind.X, Wind.Y, 0) * (40 * Age * Age) + FVector(0, 0, 40 * Age), .16 + .62 * Age, (V.braking ? .22 : .12) * (1 - Ease(Age)) * Ease(Age / .1), I * 2.1 + FMath::FloorToDouble(T));
		}
	}
}

// ---- cloth

void UCityMotion::Cloth()
{
	int32 Flags = 0, Piles = 0;
	for (const FCityMotionSpot& S : Near)
	{
		if (S.Kind == FCityMotionSpot::Flag && Flags < Pools[Flag]) Show(Flag, Flags++, FTransform(FRotator(0, S.Yaw, 0), S.At + FVector(0, 0, S.Value * 10.), FVector(1)), bMilan ? 1.f : 0.f, static_cast<float>(Chance(S.Id, 1)));
		if (S.Kind == FCityMotionSpot::Tarp && Piles < Pools[Tarp]) Show(Tarp, Piles++, FTransform(FRotator(0, S.Yaw + (S.Id % 2 ? 180 : 0), 0), S.At, FVector(.9 + .25 * Chance(S.Id, 1), .9 + .2 * Chance(S.Id, 2), .85 + .3 * Chance(S.Id, 3))), static_cast<float>(Chance(S.Id, 4)));
	}
}

void UCityMotion::Umbrellas()
{
	if (!bWet) return;
	for (const citybridge::PersonView& P : Manager->Drive().people())
	{
		if (Chance(P.id, 11) > .66) continue;
		const double Yaw = P.at.yawDeg, Sway = P.walking ? FMath::Sin(P.stride * 4.5) : .3 * FMath::Sin(Now * .8 + P.id);
		const FVector Ahead = FRotator(0, Yaw, 0).Vector(), Side(-Ahead.Y, Ahead.X, 0);
		// Over the head and never in front of the face: a driver has to see where somebody looks.
		const FVector At = FVector(P.at.cm.x, P.at.cm.y, P.at.cm.z) + Ahead * 10 + Side * (9 + Sway) + FVector(0, 0, 4 * Chance(P.id, 12) + FMath::Abs(Sway) * 1.5);
		Show(Umbrella, P.slot, FTransform(FRotator(-4 + 2 * Sway, Yaw, 3 * Sway), At, FVector(1)), static_cast<float>(Chance(P.id, 13)));
	}
}

// ---- contact wires

void UCityMotion::Tram(const FVector& Eye, float DeltaSeconds)
{
	if (!Values) return;
	const citybridge::VehicleView* Best = nullptr;
	double Far = FMath::Square(180 * M2);
	for (const citybridge::VehicleView& V : Manager->Drive().moving())
	{
		if (V.model != citybridge::Model::TramPower) continue;
		const double D = FMath::Square(V.at.cm.x - Eye.X) + FMath::Square(V.at.cm.y - Eye.Y) - (V.id == TramId ? 1e6 : 0);
		if (D < Far) { Far = D; Best = &V; }
	}
	FLinearColor At(0, 0, 0, 0), Going(1, 0, 0, 0);
	if (Best)
	{
		const FVector P(Best->at.cm.x, Best->at.cm.y, 0);
		const double Yaw = FMath::DegreesToRadians(Best->at.yawDeg), Moved = Best->id == TramId && DeltaSeconds > 1e-4 ? FVector::Dist2D(P, LastTram) / M2 / DeltaSeconds : 0;
		TramSpeed = Best->id == TramId ? FMath::Lerp(TramSpeed, FMath::Min(Moved, 20.), FMath::Min(1., 3. * DeltaSeconds)) : 0;
		TramId = Best->id;
		LastTram = P;
		At = FLinearColor(P.X, P.Y, 0, bOn ? 1 : 0);
		Going = FLinearColor(FMath::Cos(Yaw), FMath::Sin(Yaw), TramSpeed, 0);
	}
	else TramId = -1;
	UKismetMaterialLibrary::SetVectorParameterValue(this, Values, TEXT("Tram"), At);
	UKismetMaterialLibrary::SetVectorParameterValue(this, Values, TEXT("TramGoing"), Going);
}
