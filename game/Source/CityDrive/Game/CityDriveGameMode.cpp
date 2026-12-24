#include "Game/CityDriveGameMode.h"

#include "Engine/World.h"
#include "Game/CityDriveHUD.h"
#include "Game/CityDriveManager.h"
#include "Game/CityDrivePawn.h"
#include "Game/CityTestRun.h"
#include "Kismet/GameplayStatics.h"
#include "Stream/CityStreamHost.h"
#include "Stream/CityStreamRun.h"

ACityDriveGameMode::ACityDriveGameMode()
{
	DefaultPawnClass = ACityDrivePawn::StaticClass();
	HUDClass = ACityDriveHUD::StaticClass();
}

void ACityDriveGameMode::StartPlay()
{
	if (!UGameplayStatics::GetActorOfClass(this, ACityDriveManager::StaticClass())) GetWorld()->SpawnActor<ACityDriveManager>();
	Super::StartPlay();
	if (ACityTestRun* Test = GetWorld()->SpawnActor<ACityTestRun>(); Test && !Test->Read()) Test->Destroy();
	if (ACityStreamRun* Run = GetWorld()->SpawnActor<ACityStreamRun>(); Run && !Run->Read()) Run->Destroy();
	if (ACityStreamHost* City = GetWorld()->SpawnActor<ACityStreamHost>(); City && !City->Open()) City->Destroy();
}
