#include "Stream/CityStreamHost.h"

#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "Game/CityDriveManager.h"
#include "GameFramework/Pawn.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMemory.h"
#include "HAL/PlatformTime.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "DynamicRHI.h"
#include "RenderTimer.h"
#include "Stream/CityStreamer.h"

ACityStreamHost::ACityStreamHost()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics;   // after the manager has moved the car
}

bool ACityStreamHost::Open()
{
	FString Route;
	const TCHAR* Line = FCommandLine::Get();
	const ACityDriveManager* Manager = Cast<ACityDriveManager>(UGameplayStatics::GetActorOfClass(this, ACityDriveManager::StaticClass()));
	if (!Manager || Manager->WholeCity().IsEmpty() || FParse::Value(Line, TEXT("-Route="), Route)) return false;   // with a route, CityStreamRun does this
	const FString File = FPaths::ProjectContentDir() / TEXT("Data") / Manager->WholeCity() + TEXT(".tiles");
	if (!IFileManager::Get().FileExists(*File))
	{
		UE_LOG(LogTemp, Error, TEXT("City: %s is missing. Make it with unreal/tools/citystream/make_tiles.sh"), *File);
		return false;
	}
	FParse::Value(Line, TEXT("-StreamLog="), LogFile);
	UCityStreamer* Streamer = GetWorld()->GetSubsystem<UCityStreamer>();
	Began = FPlatformTime::Seconds();
	return Streamer && Streamer->OpenCity(File);
}

void ACityStreamHost::Note()
{
	const double Now = FPlatformTime::Seconds();
	if (FirstFrame == 0) { FirstFrame = LastFrame = Now; Rows = TEXT("t,frame,game,render,gpu,stream,copies,parts,waiting,hole,memory,x,y,kmh\n"); return; }
	const FCityStreamStats& S = GetWorld()->GetSubsystem<UCityStreamer>()->Stats();
	Rows += FString::Printf(TEXT("%.3f,%.2f,%.2f,%.2f,%.2f,%.3f,%d,%d,%d,%d,%d,%.1f,%.1f,%.0f\n"), Now - FirstFrame, (Now - LastFrame) * 1000, FPlatformTime::ToMilliseconds(GGameThreadTime), FPlatformTime::ToMilliseconds(GRenderThreadTime),
		FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()), S.SpentMs, S.Copies, S.Components, S.Waiting, S.NearestHole, static_cast<int32>(FPlatformMemory::GetStats().UsedPhysical >> 20), Last.X, Last.Y, Speed.Size() * 3.6);
	LastFrame = Now;
}

void ACityStreamHost::EndPlay(const EEndPlayReason::Type Why)
{
	if (!Rows.IsEmpty()) FFileHelper::SaveStringToFile(Rows, *LogFile);
	Super::EndPlay(Why);
}

void ACityStreamHost::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UCityStreamer* Streamer = GetWorld()->GetSubsystem<UCityStreamer>();
	const APawn* Pawn = UGameplayStatics::GetPlayerPawn(this, 0);
	APlayerCameraManager* Eyes = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!Streamer || !Pawn) return;
	const FVector2D Here(Pawn->GetActorLocation().X / 100, -Pawn->GetActorLocation().Y / 100);
	if (!bPlaced || FVector2D::Distance(Here, Last) > 50)   // the start, or a new start somewhere else
	{
		bPlaced = bDark = true;
		Began = FPlatformTime::Seconds();
		Speed = FVector2D::ZeroVector;
		Streamer->JumpTo(Here);
	}
	else if (DeltaSeconds > 0) Speed = FMath::Lerp(Speed, (Here - Last) / DeltaSeconds, FMath::Min(1.f, 3 * DeltaSeconds));
	Last = Here;
	Streamer->Follow(Here, Speed);
	if (!bDark && !LogFile.IsEmpty()) Note();
	if (!bDark) return;
	const double Took = FPlatformTime::Seconds() - Began;
	if (Streamer->IsReady(250) || Took > 30)   // a fault in the file must not leave the driver in the dark
	{
		bDark = false;
		if (Eyes) Eyes->StartCameraFade(1, 0, .6f, FLinearColor::Black, false, false);
		UE_LOG(LogTemp, Display, TEXT("CityTest: the streets stand after %.1f s, %d copies"), Took, Streamer->Stats().Copies);
	}
	else if (Eyes) Eyes->SetManualCameraFade(1, FLinearColor::Black, false);
}
