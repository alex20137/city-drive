#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "CityDriveGameMode.generated.h"

UCLASS()
class CITYDRIVE_API ACityDriveGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	ACityDriveGameMode();

	/** Makes sure the level has a manager, so that any map can be played. */
	virtual void StartPlay() override;
};
