#include "Game/CityDriveManager.h"

#include "Sound/CitySound.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Game/CityDriveAssets.h"
#include "Game/CityDrivePawn.h"
#include "Game/CityWeather.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/Compression.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Stream/CityStreamer.h"

using namespace citybridge;

namespace
{
	// An unused instance waits far underground, too small to draw.
	const FTransform Hidden(FQuat(0, 0, 0, 1), FVector(0, 0, -100000), FVector(0.0001));
	constexpr int32 Floats = 4;
	const FName PaintSlot(TEXT("CarPaint"));
	/** Pixels worked out in full for each frame, as many as in 75% of 1920 x 1080. The upscaler makes the rest, whatever the size of the window. */
	TAutoConsoleVariable<float> DrawnPixels(TEXT("City.DrawnMegapixels"), 1.17f, TEXT("Pixels drawn per frame in millions; 0 leaves r.ScreenPercentage alone"));

	ECityPartRole RoleOf(const FString& Name)
	{
		if (Name.StartsWith(TEXT("Wheel_"))) return ECityPartRole::Wheel;
		if (Name == TEXT("Lights_Brake")) return ECityPartRole::Brake;
		if (Name == TEXT("Lights_Tail") || Name == TEXT("Lights_Head")) return ECityPartRole::Running;
		if (Name == TEXT("Indicator_L")) return ECityPartRole::IndicatorLeft;
		if (Name == TEXT("Indicator_R")) return ECityPartRole::IndicatorRight;
		if (Name.StartsWith(TEXT("Lens_Red"))) return ECityPartRole::Red;
		if (Name.StartsWith(TEXT("Lens_Amber"))) return ECityPartRole::Amber;
		if (Name.StartsWith(TEXT("Lens_Green"))) return ECityPartRole::Green;
		return ECityPartRole::Fixed;
	}
	bool IsPersonInside(const FName& Part) { return Part == TEXT("Driver") || Part == TEXT("Rider"); }
}

ACityDriveManager::ACityDriveManager()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
}

void ACityDriveManager::ReadOptions()
{
	// From the map address (?Lesson=b2?Level=3) or the command line (-Lesson=b2 -Level=3); the command line wins.
	FString Text;
	if (const AGameModeBase* Mode = GetWorld()->GetAuthGameMode())
	{
		const FString& O = Mode->OptionsString;
		if (UGameplayStatics::HasOption(O, TEXT("Lesson"))) bAsk = false;
		if (UGameplayStatics::HasOption(O, TEXT("Lesson"))) Lesson = UGameplayStatics::ParseOption(O, TEXT("Lesson"));
		Level = UGameplayStatics::GetIntOption(O, TEXT("Level"), Level);
		Seed = UGameplayStatics::GetIntOption(O, TEXT("Seed"), Seed);
		bRide = UGameplayStatics::HasOption(O, TEXT("Ride"));
	}
	const TCHAR* Line = FCommandLine::Get();
	if (FParse::Value(Line, TEXT("-Lesson="), Lesson)) bAsk = false;
	FParse::Value(Line, TEXT("-Pick="), Pick);
	FParse::Value(Line, TEXT("-GoTo="), GoTo);
	bTell = FParse::Value(Line, TEXT("-StreamLog="), Text);
	if (FParse::Value(Line, TEXT("-At="), Text, false))
	{
		TArray<FString> Numbers;
		Text.ParseIntoArray(Numbers, TEXT(","));
		for (const FString& N : Numbers) StartAt.Add(FCString::Atod(*N));
	}
	FParse::Value(Line, TEXT("-Level="), Level);
	FParse::Value(Line, TEXT("-Seed="), Seed);
	FParse::Value(Line, TEXT("-Density="), Density);
	bRide = bRide || FParse::Param(Line, TEXT("Ride"));
	Level = FMath::Clamp(Level, 1, 5);
	FParse::Value(Line, TEXT("-Season="), Season);
	int32 Body = 1;
	if (FParse::Value(Line, TEXT("-Body="), Body)) Extras.physics = Body != 0;
	int32 Others = 2;
	if (FParse::Value(Line, TEXT("-Drivers="), Others)) Extras.drivers = FMath::Clamp(Others, 0, 4);
	bAsk &= !bRide || Pick >= 0 || !GoTo.IsEmpty();

	if (Weather)
	{
		float Metres = Weather->FogVisibilityMetres;
		FParse::Value(Line, TEXT("-Visibility="), Metres);
		ECityWeather Kind = Weather->Preset;
		if (FParse::Value(Line, TEXT("-Weather="), Text))
		{
			if (Text == TEXT("clear")) Kind = ECityWeather::Clear;
			else if (Text == TEXT("rain")) Kind = ECityWeather::Rain;
			else if (Text == TEXT("dusk")) Kind = ECityWeather::Dusk;
			else if (Text == TEXT("nightfog")) Kind = ECityWeather::NightFog;
			else UE_LOG(LogTemp, Warning, TEXT("Unknown weather '%s'. Use clear, rain, dusk or nightfog."), *Text);
		}
		if (FParse::Value(Line, TEXT("-Look="), Text)) Weather->bCameraLook = Text != TEXT("eye");
		Weather->SetWeather(Kind, Metres);
	}
}

bool ACityDriveManager::LoadCity(TArray<uint8>& Json)
{
	// A whole city (made by unreal/tools/citymap): Bucharest, or what -City= names. A lesson, or -City=square, takes place on the square alone.
	// Only cleaned data: never read city-drive/data/*.json here, whose remarks come partly from Google Street View.
	// import_city.py copies the square into Content/Data so that a packaged game has it.
	TArray<FString> Places;
	const auto File = [this](const TCHAR* Kind) { return FPaths::ProjectContentDir() / TEXT("Data") / City + Kind; };
	if (FParse::Value(FCommandLine::Get(), TEXT("-City="), City)) City = FPaths::GetBaseFilename(City).ToLower();
	else if (bAsk) City = TEXT("bucuresti");
	if (City == TEXT("square")) City.Empty();
	if (City == TEXT("bucuresti") && !(FPaths::FileExists(File(TEXT(".city"))) && FPaths::FileExists(File(TEXT(".tiles")))))
	{
		UE_LOG(LogTemp, Warning, TEXT("City: the files of the whole city are missing in Content/Data, so there is only the square"));
		City.Empty();
	}
	if (!City.IsEmpty())
	{
		Places.Add(File(TEXT(".city")));
		if (City == TEXT("milano") && Lesson.StartsWith(TEXT("b"))) Lesson = TEXT("m1");  // the lessons of Bucharest start in Bucharest
	}
	else Places = {FPaths::ProjectContentDir() / TEXT("Data/bucuresti.json"), FPaths::ProjectDir() / TEXT("../data/clean/bucuresti.json")};
	for (const FString& Place : Places)
		if (FPaths::FileExists(Place) && FFileHelper::LoadFileToArray(Json, *Place))
		{
			// The cars and people beside the traffic (made by tools/citystream/make_life). Without them the streets are only emptier.
			if (!City.IsEmpty() && FPaths::FileExists(File(TEXT(".life")))) FFileHelper::LoadFileToArray(CityLife, *File(TEXT(".life")));
			return true;
		}
	ProblemText = City.IsEmpty() ? FString(TEXT("Map data not found. Run Content/Python/import_city.py in the editor.")) : FString::Printf(TEXT("There is no city called %s in Content/Data."), *City);
	return false;
}

void ACityDriveManager::BeginPlay()
{
	Super::BeginPlay();
	Weather = Cast<ACityWeather>(UGameplayStatics::GetActorOfClass(this, ACityWeather::StaticClass()));
	if (!Weather) Weather = GetWorld()->SpawnActor<ACityWeather>();
	ReadOptions();
	DressForSeason();
	Assets = UCityDriveAssets::Load();
	if (!Assets) ProblemText = TEXT("Models not imported yet. Run Content/Python/import_city.py in the editor.");
	if (LoadCity(CityJson)) Restart();
	Sound = NewObject<UCitySound>(this);
	Sound->SetupAttachment(GetRootComponent());
	Sound->RegisterComponent();
	Sound->Begin();
	// Input first, then this, so that a key press reaches the car in the same frame.
	if (APlayerController* Player = UGameplayStatics::GetPlayerController(this, 0)) AddTickPrerequisiteActor(Player);
}

void ACityDriveManager::DressForSeason()
{
	// The level holds the greenery of every season, each marked Season_spring and so on. Without greenery for the season, any other will do.
	TMap<FName, TArray<AActor*>> Seasons;
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		for (const FName& Tag : It->Tags)
			if (Tag.ToString().StartsWith(TEXT("Season_"))) Seasons.FindOrAdd(Tag).Add(*It);
	FName Wanted(*(TEXT("Season_") + Season));
	if (!Seasons.IsEmpty() && !Seasons.Contains(Wanted))
	{
		UE_LOG(LogTemp, Warning, TEXT("No greenery for season '%s'"), *Season);
		Wanted = Seasons.CreateConstIterator().Key();
	}
	for (const TPair<FName, TArray<AActor*>>& S : Seasons)
		for (AActor* Plant : S.Value) Plant->SetActorHiddenInGame(S.Key != Wanted);
}

void ACityDriveManager::KeepPixels()
{
	const float Millions = DrawnPixels.GetValueOnGameThread();
	FVector2D Size(0, 0);
	if (GEngine && GEngine->GameViewport) GEngine->GameViewport->GetViewportSize(Size);
	if (Millions <= 0 || Size.X < 1 || (Size == PixelsFor && Millions == MillionsWas)) return;
	PixelsFor = Size;
	MillionsWas = Millions;
	const float Percent = FMath::Clamp(100.f * FMath::Sqrt(Millions * 1e6f / static_cast<float>(Size.X * Size.Y)), 40.f, 100.f);
	if (IConsoleVariable* Setting = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"))) Setting->Set(Percent, ECVF_SetByCode);
	UE_LOG(LogTemp, Display, TEXT("CityTest window %.0f x %.0f, drawn at %.0f%%"), Size.X, Size.Y, Percent);
}

void ACityDriveManager::Restart()
{
	std::string Error;
	const std::string_view Json(reinterpret_cast<const char*>(CityJson.GetData()), static_cast<size_t>(CityJson.Num()));
	const auto Unzip = [](const uint8_t* From, std::size_t Size, uint8_t* To, std::size_t RawSize) {
		return FCompression::UncompressMemory(NAME_Zlib, To, static_cast<int64>(RawSize), From, static_cast<int64>(Size));
	};
	if (!Session.start(Json, TCHAR_TO_UTF8(*Lesson), Level, static_cast<uint32>(Seed), bRide, Error, Unzip,
		std::string_view(reinterpret_cast<const char*>(CityLife.GetData()), static_cast<size_t>(CityLife.Num())), Density, Extras))
	{
		ProblemText = FString(UTF8_TO_TCHAR(Error.c_str()));
		UE_LOG(LogTemp, Error, TEXT("%s"), *ProblemText);
		return;
	}
	if (!City.IsEmpty() && !Session.lifeProblem().empty()) UE_LOG(LogTemp, Warning, TEXT("City: the pavements stay empty: %s"), UTF8_TO_TCHAR(Session.lifeProblem().c_str()));
	bEnded = false;
	ArrivedFor = 0;
	Recent.Reset();
	if (StartAt.Num() == 3 && !Session.standAt(StartAt[0], StartAt[1], FMath::DegreesToRadians(StartAt[2]))) UE_LOG(LogTemp, Error, TEXT("CityTest: no street at the place given with -At"));
	if (Meshes.IsEmpty()) BuildPools();
	PlaceStanding();
	StandingChanges = Session.standingChanges();
	if (bAsk) Session.openChoices();
}

void ACityDriveManager::Choose()
{
	if (Session.choosing()) { Session.closeChoices(); return; }
	if (FMath::Abs(Session.ego().speedKmh) > 3)
	{
		Message M;
		M.title = "Stop before you touch the screen";
		M.advice = "Pull over where it is safe, then choose a place.";
		M.t = Session.time();
		Recent.Add(M);
		return;
	}
	bEnded = false;
	ArrivedFor = 0;
	Session.openChoices();
}

void ACityDriveManager::Go()
{
	if (!Session.goToChoice()) return;
	bEnded = false;
	ArrivedFor = 0;
	Recent.Reset();
}

void ACityDriveManager::Again()
{
	if (!Session.driveAgain()) return;
	bEnded = false;
	ArrivedFor = 0;
	Recent.Reset();
}

// ---- pools

TArray<FCityPool> ACityDriveManager::MakePools(FName ModelName, bool bMoving, bool bPaint)
{
	TArray<FCityPool> Pools;
	const FCityModel* Model = Assets ? Assets->Find(ModelName) : nullptr;
	if (!Model) return Pools;
	for (const FCityPart& Part : Model->Parts)
	{
		if (!Part.Mesh || (!bMoving && IsPersonInside(Part.PartName))) continue;
		UInstancedStaticMeshComponent* Mesh = NewObject<UInstancedStaticMeshComponent>(this);
		Mesh->SetupAttachment(GetRootComponent());
		Mesh->SetMobility(EComponentMobility::Movable);
		Mesh->SetStaticMesh(Part.Mesh);
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetNumCustomDataFloats(Floats);
		Mesh->SetHasPerInstancePrevTransforms(bMoving);
		if (bPaint && Assets->PaintMaterial && Mesh->GetMaterialIndex(PaintSlot) != INDEX_NONE) Mesh->SetMaterialByName(PaintSlot, Assets->PaintMaterial);
		Mesh->RegisterComponent();
		Meshes.Add(Mesh);

		FCityPool Pool;
		Pool.Mesh = Mesh;
		Pool.Part = &Part;
		Pool.bMoving = bMoving;
		Pool.Rest = Part.Place();
		Pool.Role = RoleOf(Part.PartName.ToString());
		Pool.Radius = FMath::Max(0.1, Part.Pivot.Z / kCmPerMetre);  // the axle is one radius above the road
		Pools.Add(MoveTemp(Pool));
	}
	return Pools;
}

FCityPool ACityDriveManager::MakeShape(const TCHAR* EngineMesh, const FTransform& Rest, bool bMoving)
{
	FCityPool Pool;
	Pool.Mesh = NewObject<UInstancedStaticMeshComponent>(this);
	Pool.Mesh->SetupAttachment(GetRootComponent());
	Pool.Mesh->SetMobility(EComponentMobility::Movable);
	Pool.Mesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, EngineMesh));
	Pool.Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Pool.Mesh->SetNumCustomDataFloats(Floats);
	Pool.Mesh->SetHasPerInstancePrevTransforms(bMoving);
	if (Assets && Assets->PaintMaterial) Pool.Mesh->SetMaterial(0, Assets->PaintMaterial);
	Pool.Mesh->RegisterComponent();
	Meshes.Add(Pool.Mesh);
	Pool.Rest = Rest;
	Pool.bMoving = bMoving;
	return Pool;
}

void ACityDriveManager::BuildPools()
{
	for (int32 M = 0; M < kModels; ++M)
	{
		const FName Name(UTF8_TO_TCHAR(assetName(static_cast<Model>(M))));
		Moving[M] = MakePools(Name, true, true);
		Standing[M] = MakePools(Name, false, true);
		if (Moving[M].IsEmpty()) Moving[M].Add(MakeShape(TEXT("/Engine/BasicShapes/Cube.Cube"), FTransform(FVector(0, 0, 50)), true));
		if (Standing[M].IsEmpty()) Standing[M].Add(MakeShape(TEXT("/Engine/BasicShapes/Cube.Cube"), FTransform(FVector(0, 0, 50)), false));
	}
	BuildPeople();
	Poles = MakePools(TEXT("street_signal_pole"), false, false);
	Masts = MakePools(TEXT("street_signal_mast_arm"), false, false);
	StopSigns = MakePools(TEXT("street_sign_stop"), false, false);
	GiveWaySigns = MakePools(TEXT("street_sign_give_way"), false, false);
}

void ACityDriveManager::BuildPeople()
{
	if (Assets)
		for (const FCityModel& Model : Assets->Models)
		{
			if (!Model.ModelName.ToString().StartsWith(TEXT("people_"))) continue;
			FCityWalker Walker;
			for (FCityPool& Pose : MakePools(Model.ModelName, true, false))
				if (Pose.Part->PartName.ToString().StartsWith(TEXT("Walk_")) || Pose.Part->PartName == TEXT("Stand")) Walker.Poses.Add(MoveTemp(Pose));
			Walker.Poses.Sort([](const FCityPool& A, const FCityPool& B) {
				const bool bA = A.Part->PartName == TEXT("Stand"), bB = B.Part->PartName == TEXT("Stand");
				return bA != bB ? bB : A.Part->PartName.ToString() < B.Part->PartName.ToString();
			});
			Walker.Phases = Walker.Poses.Num() - 1;
			if (Model.CycleMetres > 0) Walker.Cycle = Model.CycleMetres;
			if (Walker.Phases > 0) Walkers.Add(MoveTemp(Walker));
		}
	if (!Walkers.IsEmpty()) return;
	// Until people have been imported, a coat and a head stand in for them.
	People.Add(MakeShape(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"), FTransform(FQuat::Identity, FVector(0, 0, 73), FVector(.30, .44, 1.46)), true));
	People.Add(MakeShape(TEXT("/Engine/BasicShapes/Sphere.Sphere"), FTransform(FQuat::Identity, FVector(0, 0, 160), FVector(.21, .19, .25)), true));
}

void ACityDriveManager::Grow(FCityPool& Pool, int32 Count)
{
	const int32 Have = Pool.Now.Num();
	if (Count <= Have) return;
	TArray<FTransform> More;
	More.Init(Hidden, Count - Have);
	Pool.Mesh->AddInstances(More, false, true, false);
	Pool.Now.Append(More);
	Pool.Before.Append(More);
	Pool.Data.SetNumZeroed(Count * Floats);
}

void ACityDriveManager::Hide(TArray<FCityPool>& Pools)
{
	for (FCityPool& P : Pools)
	{
		Swap(P.Now, P.Before);
		for (FTransform& T : P.Now) T = Hidden;
	}
}

void ACityDriveManager::Show(FCityPool& P, int32 Slot, const FTransform& Whole, bool bFresh, double Travelled)
{
	const FTransform Local = P.Role == ECityPartRole::Wheel && P.Part
		? P.Part->Place(FQuat(FVector::YAxisVector, FMath::DegreesToRadians(FMath::Fmod(wheelRollDeg(Travelled, P.Radius), 360.0))))
		: P.Rest;
	P.Now[Slot] = Local * Whole;
	if (bFresh) P.Before[Slot] = P.Now[Slot];
}

void ACityDriveManager::Send(TArray<FCityPool>& Pools)
{
	// Nothing in use now, and nothing the last time either: there is no change to send.
	const auto Idle = [](FCityPool& P) {
		const bool bEmpty = !P.Now.ContainsByPredicate([](const FTransform& T) { return T.GetLocation().Z > -50000; });
		const bool bSame = bEmpty && P.bWasEmpty;
		P.bWasEmpty = bEmpty;
		return bSame;
	};
	for (FCityPool& P : Pools)
	{
		if (P.Now.IsEmpty()) continue;
		if (!P.bMoving)
		{
			// The engine stops the game if it is given previous transforms for a component that does not keep them.
			if (!Idle(P)) P.Mesh->BatchUpdateInstancesTransforms(0, P.Now, true, false, true);
			continue;
		}
		// A slot that has just been emptied must not streak across the screen on its way underground.
		for (int32 I = 0; I < P.Now.Num(); ++I)
			if (P.Now[I].GetLocation().Z < -50000 || P.Before[I].GetLocation().Z < -50000) P.Before[I] = P.Now[I];
		if (!Idle(P)) P.Mesh->BatchUpdateInstancesTransforms(0, P.Now, P.Before, true, false, false);
	}
}

void ACityDriveManager::Glow(FCityPool& P, int32 Slot, float Value)
{
	float& Was = P.Data[Slot * Floats + 3];
	if (Was == Value) return;
	Was = Value;
	P.Mesh->SetCustomDataValue(Slot, 3, Value, true);
}

void ACityDriveManager::Paint(FCityPool& P, int32 Slot, const Colour& C)
{
	float* D = &P.Data[Slot * Floats];
	if (D[0] == C.r && D[1] == C.g && D[2] == C.b) return;
	D[0] = C.r; D[1] = C.g; D[2] = C.b;
	for (int32 I = 0; I < 3; ++I) P.Mesh->SetCustomDataValue(Slot, I, D[I], true);
}

// ---- drawing

namespace
{
	FTransform WholeVehicle(const VehicleView& V)
	{
		FTransform T = ToUnreal(V.at);
		if (V.model == Model::Box) T.SetScale3D(FVector(V.length, V.width, V.height));  // the cube is one metre wide
		return T;
	}
}

void ACityDriveManager::PlaceStanding()
{
	for (int32 M = 0; M < kModels; ++M)
	{
		Hide(Standing[M]);
		for (FCityPool& P : Standing[M]) Grow(P, Session.standingSlots(static_cast<Model>(M)));
	}
	for (const VehicleView& V : Session.standing())
		for (FCityPool& P : Standing[static_cast<int32>(V.model)])
		{
			Show(P, V.slot, WholeVehicle(V), true);
			Paint(P, V.slot, V.paint);
			if (P.Role == ECityPartRole::Fixed || P.Role == ECityPartRole::Wheel) Glow(P, V.slot, V.own);  // lamps of parked cars stay dark
		}
	for (TArray<FCityPool>& Pools : Standing) Send(Pools);

	for (TArray<FCityPool>* Pools : {&Poles, &Masts, &StopSigns, &GiveWaySigns}) Hide(*Pools);
	PostSlot.Reset();
	int32 PoleCount = 0, MastCount = 0;
	for (const SignalPost& S : Session.signalPosts()) PostSlot.Add(S.mast ? MastCount++ : PoleCount++);
	ShownLight.Init(-1, PostSlot.Num());
	for (FCityPool& P : Poles) Grow(P, PoleCount);
	for (FCityPool& P : Masts) Grow(P, MastCount);
	for (int32 I = 0; I < PostSlot.Num(); ++I)
	{
		const SignalPost& S = Session.signalPosts()[I];
		for (FCityPool& P : S.mast ? Masts : Poles) Show(P, PostSlot[I], ToUnreal(S.at), true);
	}
	Send(Poles);
	Send(Masts);

	int32 Stops = 0, GiveWays = 0;
	for (const SignPost& S : Session.signs())
	{
		const int32 Slot = S.stop ? Stops++ : GiveWays++;
		for (FCityPool& P : S.stop ? StopSigns : GiveWaySigns)
		{
			Grow(P, Slot + 1);
			Show(P, Slot, ToUnreal(S.at), true);
		}
	}
	Send(StopSigns);
	Send(GiveWaySigns);
}

void ACityDriveManager::DrawMoving()
{
	const float Running = Weather && Weather->NeedsHeadlights() ? 1.f : 0.f;
	for (int32 M = 0; M < kModels; ++M)
	{
		Hide(Moving[M]);
		for (FCityPool& P : Moving[M]) Grow(P, Session.movingSlots(static_cast<Model>(M)));
	}
	for (const VehicleView& V : Session.moving())
	{
		const FTransform Whole = WholeVehicle(V);
		for (FCityPool& P : Moving[static_cast<int32>(V.model)])
		{
			Show(P, V.slot, Whole, V.fresh, V.travelled);
			switch (P.Role)
			{
			case ECityPartRole::Brake: Glow(P, V.slot, V.braking ? 1.f : 0.f); break;
			case ECityPartRole::Running: Glow(P, V.slot, P.Part && P.Part->PartName == TEXT("Lights_Head") ? FMath::Max(Running, .12f) : Running); break;  // daytime lamps in front
			case ECityPartRole::IndicatorLeft: Glow(P, V.slot, V.left ? 1.f : 0.f); break;
			case ECityPartRole::IndicatorRight: Glow(P, V.slot, V.right ? 1.f : 0.f); break;
			case ECityPartRole::Wheel: Glow(P, V.slot, V.own); break;
			default: Paint(P, V.slot, V.paint); Glow(P, V.slot, V.own); break;
			}
		}
	}
	for (TArray<FCityPool>& Pools : Moving) Send(Pools);
}

void ACityDriveManager::DrawPeople()
{
	Hide(People);
	for (FCityPool& P : People) Grow(P, Session.peopleSlots());
	for (FCityWalker& W : Walkers)
	{
		Hide(W.Poses);
		for (FCityPool& P : W.Poses) P.Used = 0;
	}
	while (PersonWas.Num() < Session.peopleSlots()) PersonWas.Add(Hidden);
	for (const PersonView& V : Session.people())
	{
		FTransform Whole = ToUnreal(V.at);
		if (!Walkers.IsEmpty())
		{
			FCityWalker& W = Walkers[V.id % Walkers.Num()];
			// Not everybody starts on the same foot.
			const double Turn = V.stride / W.Cycle + .37 * (V.id % 11);
			const int32 Phase = V.walking ? FMath::Min(W.Phases - 1, FMath::FloorToInt32((Turn - FMath::FloorToDouble(Turn)) * W.Phases)) : W.Phases;
			FCityPool& P = W.Poses[Phase];
			// The next free slot of this pose: a slot of their own in every pose for everybody would be a hundred for each one shown.
			const int32 Slot = P.Used++;
			Grow(P, P.Used);
			Show(P, Slot, Whole, false);
			const bool bNear = FVector::DistSquared(PersonWas[V.slot].GetLocation(), Whole.GetLocation()) < 100.0 * 100.0;
			P.Before[Slot] = P.Rest * (bNear ? PersonWas[V.slot] : Whole);
			Paint(P, Slot, V.coat);
			PersonWas[V.slot] = Whole;
			continue;
		}
		if (V.walking) Whole.AddToTranslation(FVector(0, 0, 3.0 * FMath::Abs(FMath::Sin(V.stride * UE_DOUBLE_PI / 0.7))));  // a step every 70 cm
		for (int32 I = 0; I < People.Num(); ++I)
		{
			Show(People[I], V.slot, Whole, false);
			Paint(People[I], V.slot, I == 0 ? V.coat : Colour{.42f, .26f, .18f});
		}
	}
	Send(People);
	for (FCityWalker& W : Walkers) Send(W.Poses);
}

void ACityDriveManager::DrawSignals()
{
	for (int32 I = 0; I < PostSlot.Num(); ++I)
	{
		const citydrive::Light Light = Session.light(I);
		if (ShownLight[I] == static_cast<int32>(Light)) continue;
		ShownLight[I] = static_cast<int32>(Light);
		for (FCityPool& P : Session.signalPosts()[I].mast ? Masts : Poles)
		{
			if (P.Role == ECityPartRole::Red) Glow(P, PostSlot[I], Light == citydrive::Light::Red ? 1.f : 0.f);
			if (P.Role == ECityPartRole::Amber) Glow(P, PostSlot[I], Light == citydrive::Light::Amber ? 1.f : 0.f);
			if (P.Role == ECityPartRole::Green) Glow(P, PostSlot[I], Light == citydrive::Light::Green ? 1.f : 0.f);
		}
	}
}

void ACityDriveManager::Hear(float DeltaSeconds)
{
	if (!Sound) return;
	if (!Session.sim() || IsOver()) { Sound->Quiet(); return; }
	citysound::Around A;
	A.paused = Session.paused();
	A.lampLeft = Session.ego().left;
	A.lampRight = Session.ego().right;
	if (Weather)
	{
		A.rain = Weather->Preset == ECityWeather::Rain ? 0.7f : 0.f;
		A.night = Weather->Preset == ECityWeather::NightFog;
	}
	Sound->Follow(*Session.sim(), A, DeltaSeconds);
}

void ACityDriveManager::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Session.running()) return;
	ACityDrivePawn* Pawn = Cast<ACityDrivePawn>(UGameplayStatics::GetPlayerPawn(this, 0));
	if (Pawn) Pawn->Serve(*this);
	KeepPixels();
	if (!IsOver())
	{
		Inputs In = Pawn ? Pawn->ReadControls() : Inputs();
		if (Session.choosing()) In = {0, 0, .6, false};
		SincePosts += DeltaSeconds;
		if (const UCityStreamer* Streamer = GetWorld()->GetSubsystem<UCityStreamer>(); Streamer && Streamer->IsOpen() && Session.clearance() && SincePosts > 1.f)
		{
			SincePosts = 0;
			std::vector<citydrive::RoadPost> Posts;
			for (const FVector3f& P : Streamer->PostsNear(FVector2D(Session.sim()->player().x, Session.sim()->player().y))) Posts.push_back({P.X, P.Y, P.Z, 0});
			Session.setRoadPosts(std::move(Posts));
		}
		Session.tick(DeltaSeconds, In);
	}
	if (!GoTo.IsEmpty() && Session.choosing() && Session.time() > 6)
	{
		for (const TCHAR C : GoTo) Session.type(static_cast<char>(C));
		UE_LOG(LogTemp, Display, TEXT("CityTest search '%s': %d found%s"), *GoTo, static_cast<int32>(Session.choices().size()), Session.choices().empty() ? TEXT("") : *(TEXT(", going to ") + FString(UTF8_TO_TCHAR(Session.choices()[0].name.c_str()))));
		GoTo.Empty();
		Go();
	}
	if (Pick >= 0 && Session.choosing() && Session.time() > 6) { Session.moveChoice(Pick); Pick = -1; Go(); }
	// After arriving there is time to stop. Then the drive is talked over.
	if (Session.done() && !Session.choosing())
	{
		ArrivedFor += DeltaSeconds;
		if (FMath::Abs(Session.ego().speedKmh) < 2 || ArrivedFor > 15) bEnded = true;
	}
	if (FMath::Abs(Session.ego().speedKmh) > 5) bCard = false;  // read it standing; on the way the road comes first
	if (StandingChanges != Session.standingChanges()) { StandingChanges = Session.standingChanges(); PlaceStanding(); }

	std::vector<Message> New;
	if (Session.takeMessages(New))
		for (const Message& M : New)
		{
			Recent.Add(M);
			if (bTell) UE_LOG(LogTemp, Display, TEXT("CityTest event at %.0f s, (%.0f, %.0f): %s"), M.t, Session.ego().at.cm.x / 100, -Session.ego().at.cm.y / 100, UTF8_TO_TCHAR(M.title.c_str()));
		}
	Recent.RemoveAll([this](const Message& M) { return Session.time() - M.t > 7.0; });

	DrawMoving();
	DrawPeople();
	DrawSignals();
	Hear(DeltaSeconds);
	if (Pawn) Pawn->Follow(Session, Weather && Weather->NeedsHeadlights(), Weather ? Weather->ScreenBrightness() : 1.f, DeltaSeconds);
}
