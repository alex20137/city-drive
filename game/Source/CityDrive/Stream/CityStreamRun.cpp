#include "Stream/CityStreamRun.h"

#include "Bridge/CityCoords.h"
#include "DynamicRHI.h"
#include "Engine/World.h"
#include "Game/CityDriveManager.h"
#include "HAL/PlatformMemory.h"
#include "HAL/PlatformTime.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RenderTimer.h"
#include "Stream/CityStreamer.h"
#include "UnrealClient.h"

ACityStreamRun::ACityStreamRun()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics;   // after the manager has placed the car on its own street
}

bool ACityStreamRun::Read()
{
	const TCHAR* Line = FCommandLine::Get();
	FString City, Route, Text;
	if (!FParse::Value(Line, TEXT("-City="), City) || !FParse::Value(Line, TEXT("-Route="), Route)) return false;
	TArray<FString> Rows;
	if (!FFileHelper::LoadFileToStringArray(Rows, *Route)) { UE_LOG(LogTemp, Error, TEXT("CityTest: no route %s"), *Route); return false; }
	for (const FString& R : Rows)
	{
		FString X, Y;
		if (!R.Split(TEXT(" "), &X, &Y)) continue;
		const FVector2D P(FCString::Atod(*X), FCString::Atod(*Y));
		if (!Way.IsEmpty()) Length += FVector2D::Distance(P, Way.Last());
		Way.Add(P);
		Along.Add(Length);
	}
	double Number = 0;
	if (FParse::Value(Line, TEXT("-Kmh="), Number)) Speed = Number / 3.6;
	if (FParse::Value(Line, TEXT("-Minutes="), Number)) Seconds = Number * 60;
	if (FParse::Value(Line, TEXT("-From="), Number)) Gone = Number;
	FParse::Value(Line, TEXT("-Log="), LogFile);
	FParse::Value(Line, TEXT("-ShotName="), Name);
	if (FParse::Value(Line, TEXT("-RunShots="), Text, false))
	{
		TArray<FString> Parts;
		Text.ParseIntoArray(Parts, TEXT(","));
		for (const FString& P : Parts) Shots.Add(FCString::Atod(*P));
	}
	if (Way.Num() < 2) return false;
	UCityStreamer* Streamer = GetWorld()->GetSubsystem<UCityStreamer>();
	if (!Streamer || !Streamer->OpenCity(City)) return false;
	const FTransform First = At(Gone);
	Streamer->JumpTo(FVector2D(First.GetLocation().X / 100, -First.GetLocation().Y / 100));
	UE_LOG(LogTemp, Display, TEXT("CityTest %s: %.1f km of route, %.0f km/h, %.0f s"), *Name, Length / 1000, Speed * 3.6, Seconds);
	return true;
}

FTransform ACityStreamRun::At(double Metres) const
{
	const auto Spot = [this](double M)
	{
		M = FMath::Clamp(M, 0.0, Length - .01);
		const int32 I = FMath::Clamp(Algo::UpperBound(Along, M), 1, Way.Num() - 1);
		return FMath::Lerp(Way[I - 1], Way[I], (M - Along[I - 1]) / FMath::Max(1e-6, Along[I] - Along[I - 1]));
	};
	// Smoothed over a few metres, so that the car turns instead of jumping round corners. It keeps to the right of the middle line.
	FVector2D P(0, 0);
	for (int32 K = -3; K <= 3; ++K) P += Spot(Metres + K * 1.5) / 7;
	const FVector2D Ahead = (Spot(Metres + 5) - Spot(Metres - 5)).GetSafeNormal();
	P += FVector2D(Ahead.Y, -Ahead.X) * 1.9;
	return FTransform(FRotator(0, -FMath::RadiansToDegrees(FMath::Atan2(Ahead.Y, Ahead.X)), 0), FVector(P.X * 100, -P.Y * 100, 0));
}

void ACityStreamRun::Report()
{
	FString Csv = TEXT("t,frame,game,render,gpu,stream,copies,parts,waiting,hole,memory\n");
	for (const FFrame& F : Frames) Csv += FString::Printf(TEXT("%.3f,%.2f,%.2f,%.2f,%.2f,%.3f,%d,%d,%d,%d,%d\n"), F.T, F.Frame, F.Game, F.Render, F.Gpu, F.Stream, F.Copies, F.Parts, F.Waiting, F.Hole, F.Memory);
	if (!LogFile.IsEmpty()) FFileHelper::SaveStringToFile(Csv, *LogFile);
	const FCityStreamStats& S = GetWorld()->GetSubsystem<UCityStreamer>()->Stats();
	UE_LOG(LogTemp, Display, TEXT("CityTest %s: %d frames written, longest step %.2f ms (%s), %d damaged"), *Name, Frames.Num(), S.LongestStepMs, S.LongestStep, S.Damaged);
}

void ACityStreamRun::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const double Now = FPlatformTime::Seconds();
	UCityStreamer* Streamer = GetWorld()->GetSubsystem<UCityStreamer>();
	APawn* Pawn = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!Pawn || !Streamer) return;
	const FCityStreamStats& S = Streamer->Stats();
	if (Began == 0) Began = Now;
	if (!bMoving && (S.Waiting == 0 && Streamer->IsReady() ? ++Settle > 60 : false))
	{
		bMoving = true;
		Start = Last = Now;
		Skip = 1;
		UE_LOG(LogTemp, Display, TEXT("CityTest %s: everything stands after %.1f s: %d copies in %d parts"), *Name, Now - Began, S.Copies, S.Components);
	}
	if (bMoving) Gone += Speed * FMath::Min(.1f, DeltaSeconds);
	const FTransform Here = At(Gone);
	Pawn->SetActorLocationAndRotation(Here.GetLocation(), Here.GetRotation());
	const FVector V = Here.GetRotation().GetForwardVector() * (bMoving ? Speed : 0);
	Streamer->Follow(FVector2D(Here.GetLocation().X / 100, -Here.GetLocation().Y / 100), FVector2D(V.X, -V.Y));
	if (!bMoving) return;

	const double T = Now - Start;
	if (Skip > 0) --Skip;
	else
		Frames.Add({static_cast<float>(T), static_cast<float>((Now - Last) * 1000), FPlatformTime::ToMilliseconds(GGameThreadTime), FPlatformTime::ToMilliseconds(GRenderThreadTime),
			FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()), S.SpentMs, S.Copies, S.Components, S.Waiting, S.NearestHole, static_cast<int32>(FPlatformMemory::GetStats().UsedPhysical >> 20)});
	Last = Now;
	if (NextShot < Shots.Num() && T >= Shots[NextShot])
	{
		FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir() / TEXT("Shots") / FString::Printf(TEXT("%s_%d.png"), *Name, ++NextShot), false, false);
		Skip = 10;   // writing a picture is slow and is not part of the game
	}
	if (T >= Seconds || Gone >= Length - 20)
	{
		Report();
		FPlatformMisc::RequestExit(false);
		SetActorTickEnabled(false);
	}
}
