#include "Game/CityTestRun.h"

#include "Components/StaticMeshComponent.h"
#include "DynamicRHI.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "RenderUtils.h"
#include "UObject/UObjectIterator.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

ACityTestRun::ACityTestRun()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bTickEvenWhenPaused = true;
}

bool ACityTestRun::Read()
{
	FString Text;
	if (!FParse::Value(FCommandLine::Get(), TEXT("-Shots="), Text, false)) return false;
	FParse::Value(FCommandLine::Get(), TEXT("-ShotName="), Name);
	TArray<FString> Parts;
	Text.ParseIntoArray(Parts, TEXT(","));
	for (const FString& P : Parts) Times.Add(FCString::Atod(*P));
	Times.Sort();
	// Console commands to try, one group per part: -Steps="r.A 1|r.B 2;r.A 0". The parts can then be compared within one run.
	if (FParse::Value(FCommandLine::Get(), TEXT("-Steps="), Text, false)) Text.ParseIntoArray(Steps, TEXT(";"), false);
	bProfile = FParse::Param(FCommandLine::Get(), TEXT("Profile"));
	UE_LOG(LogTemp, Display, TEXT("CityTest %s: %d pictures planned, the last at %.0f s"), *Name, Times.Num(), Times.Num() ? Times.Last() : 0.0);
	return Times.Num() > 0;
}

// Which meshes are drawn in full detail (Nanite), and which only as their simplified copy?
void ACityTestRun::Geometry()
{
	UE_LOG(LogTemp, Display, TEXT("CityTest started. Nanite in use: %d, 64-bit atomics: %d"), UseNanite(GMaxRHIShaderPlatform), GRHISupportsAtomicUInt64 ? 1 : 0);
	int32 Asked = 0, Built = 0, Total = 0;
	int64 Full = 0, Simple = 0;
	for (TObjectIterator<UStaticMesh> It; It; ++It)
	{
		if (!It->GetPathName().StartsWith(TEXT("/Game/CityDrive"))) continue;
		++Total;
		const bool bOn = It->IsNaniteEnabled(), bData = It->HasValidNaniteData();
		Asked += bOn;
		Built += bData;
		const int32 Many = bData ? It->GetNumNaniteTriangles() : 0, Few = It->GetNumTriangles(0);
		Full += Many;
		Simple += Few;
		if (Total % 40 == 1) UE_LOG(LogTemp, Display, TEXT("CityTest mesh %s: asked %d, built %d, %d triangles in full, %d simplified"), *It->GetName(), bOn, bData, Many, Few);
	}
	UE_LOG(LogTemp, Display, TEXT("CityTest %d meshes, %d should have full detail, %d have it; %lld triangles in full, %lld simplified"), Total, Asked, Built, Full, Simple);
}

void ACityTestRun::Step()
{
	if (!Steps.IsValidIndex(Next)) return;
	TArray<FString> Commands;
	Steps[Next].ParseIntoArray(Commands, TEXT("|"));
	for (const FString& C : Commands) GEngine->Exec(GetWorld(), *C);
	UE_LOG(LogTemp, Display, TEXT("CityTest %s part %d uses: %s"), *Name, Next, *Steps[Next]);
}

void ACityTestRun::Report()
{
	if (Frames.Num() < 5) return;
	double Sum = 0, GpuSum = 0;
	for (float F : Frames) Sum += F;
	for (float G : Gpu) GpuSum += G;
	Frames.Sort();
	const double Mean = Sum / Frames.Num(), Slow = Frames[FMath::Min(Frames.Num() - 1, Frames.Num() * 99 / 100)];
	UE_LOG(LogTemp, Display, TEXT("CityTest %s part %d: %d frames, mean %.1f ms (%.1f fps), slowest 1%% %.1f ms, GPU %.1f ms"), *Name, Next, Frames.Num(), Mean, 1000 / Mean, Slow, GpuSum / Frames.Num());
	// Other programs that use the graphics chip make many frames slow; the fastest tenth shows what the game itself needs.
	Gpu.Sort();
	const int32 Calm = FMath::Max(1, Frames.Num() / 10);
	double CalmFrame = 0, CalmGpu = 0;
	for (int32 I = 0; I < Calm; ++I) { CalmFrame += Frames[I]; CalmGpu += Gpu[I]; }
	UE_LOG(LogTemp, Display, TEXT("CityTest %s part %d: fastest tenth %.1f ms, GPU %.1f ms; middle frame %.1f ms, GPU %.1f ms"), *Name, Next, CalmFrame / Calm, CalmGpu / Calm, Frames[Frames.Num() / 2], Gpu[Gpu.Num() / 2]);
	Frames.Reset();
	Gpu.Reset();
}

void ACityTestRun::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const double Now = FPlatformTime::Seconds();
	if (Start == 0) { Start = Last = Now; Geometry(); Step(); return; }
	if (Skip > 0)  // writing a picture is slow and is not part of the game
	{
		if (--Skip == 5) Step();  // only now: the picture is to show the part that ends with it
	}
	else
	{
		Frames.Add(static_cast<float>((Now - Last) * 1000));
		Gpu.Add(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()));
	}
	Last = Now;
	if (Next < Times.Num() && Now - Start >= Times[Next])
	{
		Report();
		FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir() / TEXT("Shots") / FString::Printf(TEXT("%s_%d.png"), *Name, Next + 1), true, false);
		++Next;
		Skip = 10;
		if (bProfile) GEngine->Exec(GetWorld(), TEXT("ProfileGPU"));
	}
	else if (Next == Times.Num() && Skip == 0) FPlatformMisc::RequestExit(false);
}
