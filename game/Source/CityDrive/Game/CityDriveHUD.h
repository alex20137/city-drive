// Speed, next turn and messages while driving; the debrief afterwards.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "CityDriveHUD.generated.h"

class ACityDriveManager;

UCLASS()
class CITYDRIVE_API ACityDriveHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;

private:
	void DrawDrive(const ACityDriveManager& Manager);
	void DrawDebrief(const ACityDriveManager& Manager);
	/** Coordinates are for a screen 1080 high. Align: 0 left, 0.5 centred, 1 right. */
	void Write(const FString& Text, float X, float Y, float Size, const FLinearColor& Colour, float Align = 0.f);

	float Unit = 1.f;   // screen pixels per design pixel
	float Wide = 1920.f;
};
