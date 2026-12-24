// The learner's car: its parts, the driver's eye, the mirrors, and the controls.
#pragma once

#include "CoreMinimal.h"
#include "Bridge/DriveSession.h"
#include "GameFramework/Pawn.h"
#include "InputCoreTypes.h"
#include "CityDrivePawn.generated.h"

class ACityDriveManager;
class UCameraComponent;
class UCityDriveAssets;
class UCityDashboard;
class UCityCabin;
class UCityMirrors;
class UInputAction;
class UInputMappingContext;
class UMaterialInstanceDynamic;
class USpotLightComponent;
class UStaticMeshComponent;
struct FCityPart;
struct FInputActionValue;

UCLASS(Config = Game)
class CITYDRIVE_API ACityDrivePawn : public APawn
{
	GENERATED_BODY()

public:
	ACityDrivePawn();

	/** Acts on buttons pressed since the last frame. */
	void Serve(ACityDriveManager& Manager);
	citybridge::Inputs ReadControls() const;
	void Follow(const citybridge::DriveSession& Drive, bool bLights, float ScreenBrightness, float DeltaSeconds);

	virtual void BeginPlay() override;
	virtual void PawnClientRestart() override;
	virtual void SetupPlayerInputComponent(UInputComponent* Input) override;

	/** Width of the view in degrees. The right value for a monitor is the angle it fills at your eyes. */
	UPROPERTY(Config, EditAnywhere, Category = "View")
	float FieldOfView = 78.f;

	/** Pictures per second in each mirror that is in view. */
	UPROPERTY(Config, EditAnywhere, Category = "View")
	float MirrorRate = 20.f;

	// A steering wheel arrives as "generic controller" axes, numbered differently by every model.
	// Set these in Config/DefaultGame.ini; see SETUP.md. Empty names switch the wheel off.
	UPROPERTY(Config, EditAnywhere, Category = "Steering wheel")
	FName WheelSteerKey;

	UPROPERTY(Config, EditAnywhere, Category = "Steering wheel")
	FName WheelThrottleKey;

	UPROPERTY(Config, EditAnywhere, Category = "Steering wheel")
	FName WheelBrakeKey;

	/** Reading of the steering axis at rest and fully right, and of the pedals at rest and fully pressed. */
	UPROPERTY(Config, EditAnywhere, Category = "Steering wheel")
	FVector2D WheelSteerRange = FVector2D(0.5, 1.0);

	UPROPERTY(Config, EditAnywhere, Category = "Steering wheel")
	FVector2D WheelPedalRange = FVector2D(1.0, 0.0);

	/** Share of the wheel's travel that gives full lock. */
	UPROPERTY(Config, EditAnywhere, Category = "Steering wheel")
	float WheelTravel = 0.45f;

private:
	struct FPiece
	{
		UStaticMeshComponent* Mesh = nullptr;
		const FCityPart* Part = nullptr;
	};
	enum EButton { BtnLeft, BtnRight, BtnReverse, BtnHazard, BtnHorn, BtnPause, BtnRestart, BtnAgain, BtnPlaces, BtnUp, BtnDown, BtnFinish, BtnClear, BtnRain, BtnDusk, BtnNightFog, BtnCount };

	void MakeActions();
	void BuildCar();
	void Turn(const FPiece& Piece, const FQuat& By);
	UInputAction* MakeAction(const TCHAR* Name, bool bAxis);
	double Axis(const UInputAction* Action) const;

	template <EButton B>
	void Press(const FInputActionValue&) { bPressed[B] = true; }

	UPROPERTY(VisibleAnywhere, Category = "Car")
	TObjectPtr<UCameraComponent> Camera;

	UPROPERTY(VisibleAnywhere, Category = "Car")
	TObjectPtr<UCityMirrors> Mirrors;

	UPROPERTY(VisibleAnywhere, Category = "Car")
	TObjectPtr<UCityDashboard> Dashboard;

	UPROPERTY(VisibleAnywhere, Category = "Car")
	TObjectPtr<UCityCabin> Cabin;

	UPROPERTY(VisibleAnywhere, Category = "Car")
	TArray<TObjectPtr<USpotLightComponent>> Headlights;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> Meshes;

	UPROPERTY(Transient)
	TObjectPtr<UCityDriveAssets> Assets;

	UPROPERTY(Transient)
	TMap<FName, TObjectPtr<UMaterialInstanceDynamic>> Lamps;

	UPROPERTY(Transient)
	TObjectPtr<UInputMappingContext> Mapping;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInputAction>> ButtonActions;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> KeyDrive;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> KeySteer;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> PadDrive;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> PadSteer;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> DeviceSteer;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> DeviceThrottle;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> DeviceBrake;

	FPiece Wheels[4], Calipers[2], Rim, Accelerator, BrakePedal;
	bool bPressed[BtnCount] = {};
	FVector ScreenAt = FVector(70, 0, 95);  // the centre screen, seen from the car
	float Lean = 0;  // 0 eyes on the road .. 1 on the centre screen
	// A wheel that has not moved yet reads 0, which could mean full throttle: ignore each axis until it changes.
	mutable bool bAwake[3] = {};
};
