#include "Game/CityDrivePawn.h"

#include "Camera/CameraComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/LocalPlayer.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureLightProfile.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "Game/CityCabin.h"
#include "Game/CityDashboard.h"
#include "Game/CityDriveAssets.h"
#include "Game/CityDriveManager.h"
#include "Game/CityMirrors.h"
#include "Game/CityWeather.h"
#include "GameFramework/PlayerController.h"
#include "InputAction.h"
#include "InputActionValue.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"

using namespace citybridge;

namespace
{
	// From the DriverEye node of ego_car.glb (glTF metres).
	const Vec3 Eye = gltfToUnreal(-0.1, 1.2, -0.36);
	constexpr float LookDown = -4.9f;  // degrees, as in the prototype
	const TCHAR* const LampSlots[] = {TEXT("Light_Brake"), TEXT("Light_Tail"), TEXT("Light_Reverse"), TEXT("Light_Headlight"),
									  TEXT("Light_Daytime"), TEXT("Light_Indicator_L"), TEXT("Light_Indicator_R")};
}

ACityDrivePawn::ACityDrivePawn()
{
	PrimaryActorTick.bCanEverTick = false;  // the manager moves the car
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Car")));

	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("DriverEye"));
	Camera->SetupAttachment(GetRootComponent());
	Camera->bUsePawnControlRotation = false;
	Camera->SetRelativeLocationAndRotation(ToUnreal(Eye), FRotator(LookDown, 0.f, 0.f));

	Mirrors = CreateDefaultSubobject<UCityMirrors>(TEXT("Mirrors"));
	Mirrors->SetupAttachment(GetRootComponent());

	Dashboard = CreateDefaultSubobject<UCityDashboard>(TEXT("Dashboard"));
	Cabin = CreateDefaultSubobject<UCityCabin>(TEXT("Cabin"));

	for (int32 I = 0; I < 2; ++I)
	{
		USpotLightComponent* Light = CreateDefaultSubobject<USpotLightComponent>(I == 0 ? TEXT("HeadlightLeft") : TEXT("HeadlightRight"));
		Light->SetupAttachment(GetRootComponent());
		// The beam profile holds the shape: dark above a sharp edge, brightest just under it. The lamp itself points level.
		Light->SetRelativeLocationAndRotation(ToUnreal(simToUnreal(2.15, I == 0 ? .62 : -.62, .66)), FRotator::ZeroRotator);
		Light->SetIntensityUnits(ELightUnits::Candelas);
		Light->SetIntensity(300.f);  // 20,000 candela on the scale of the street lamps in CityWeather.cpp
		Light->SetLightColor(FLinearColor(1.f, .93f, .82f));
		Light->SetInnerConeAngle(60.f);
		Light->SetOuterConeAngle(70.f);
		Light->SetAttenuationRadius(12000.f);
		Light->SetVisibility(false);
		Headlights.Add(Light);
	}
}

// ---- controls

UInputAction* ACityDrivePawn::MakeAction(const TCHAR* Name, bool bAxis)
{
	UInputAction* Action = NewObject<UInputAction>(this, Name);
	Action->ValueType = bAxis ? EInputActionValueType::Axis1D : EInputActionValueType::Boolean;
	return Action;
}

void ACityDrivePawn::MakeActions()
{
	if (Mapping) return;
	Mapping = NewObject<UInputMappingContext>(this, TEXT("DriveKeys"));
	const auto Map = [this](UInputAction* Action, const FKey& Key, bool bNegative = false) {
		FEnhancedActionKeyMapping& M = Mapping->MapKey(Action, Key);
		if (bNegative) M.Modifiers.Add(NewObject<UInputModifierNegate>(this));
	};

	KeyDrive = MakeAction(TEXT("KeyDrive"), true);
	Map(KeyDrive, EKeys::W); Map(KeyDrive, EKeys::Up);
	Map(KeyDrive, EKeys::S, true); Map(KeyDrive, EKeys::Down, true);
	KeySteer = MakeAction(TEXT("KeySteer"), true);
	Map(KeySteer, EKeys::D); Map(KeySteer, EKeys::Right);
	Map(KeySteer, EKeys::A, true); Map(KeySteer, EKeys::Left, true);

	PadDrive = MakeAction(TEXT("PadDrive"), true);
	Map(PadDrive, EKeys::Gamepad_RightTriggerAxis);
	Map(PadDrive, EKeys::Gamepad_LeftTriggerAxis, true);
	PadSteer = MakeAction(TEXT("PadSteer"), true);
	Map(PadSteer, EKeys::Gamepad_LeftX);

	const auto Device = [&](const TCHAR* Name, const FName& KeyName) {
		UInputAction* Action = MakeAction(Name, true);
		const FKey Key(KeyName);
		if (Key.IsValid()) Map(Action, Key);
		else if (!KeyName.IsNone()) UE_LOG(LogTemp, Warning, TEXT("No input called %s. Is the RawInput plugin on, and is the wheel set up in Project Settings?"), *KeyName.ToString());
		return Action;
	};
	DeviceSteer = Device(TEXT("DeviceSteer"), WheelSteerKey);
	DeviceThrottle = Device(TEXT("DeviceThrottle"), WheelThrottleKey);
	DeviceBrake = Device(TEXT("DeviceBrake"), WheelBrakeKey);

	const struct { const TCHAR* Name; FKey Key, Pad; } Table[BtnCount] = {
		{TEXT("Left"), EKeys::Q, EKeys::Gamepad_LeftShoulder},
		{TEXT("Right"), EKeys::E, EKeys::Gamepad_RightShoulder},
		{TEXT("Reverse"), EKeys::R, EKeys::Gamepad_FaceButton_Left},
		{TEXT("Hazard"), EKeys::F, EKeys::Gamepad_FaceButton_Top},
		{TEXT("Horn"), EKeys::H, EKeys::Gamepad_LeftThumbstick},
		{TEXT("Pause"), EKeys::P, EKeys::Gamepad_Special_Right},
		{TEXT("Restart"), EKeys::Enter, EKeys::Gamepad_FaceButton_Bottom},
		{TEXT("Again"), EKeys::BackSpace, EKeys::Gamepad_FaceButton_Right},
		{TEXT("Places"), EKeys::M, EKeys::Gamepad_DPad_Right},
		{TEXT("Up"), EKeys::PageUp, EKeys::Gamepad_DPad_Up},
		{TEXT("Down"), EKeys::PageDown, EKeys::Gamepad_DPad_Down},
		{TEXT("Finish"), EKeys::Tab, EKeys::Gamepad_Special_Left},
		{TEXT("Clear"), EKeys::One, FKey()},
		{TEXT("Rain"), EKeys::Two, FKey()},
		{TEXT("Dusk"), EKeys::Three, FKey()},
		{TEXT("NightFog"), EKeys::Four, FKey()},
	};
	for (const auto& Row : Table)
	{
		UInputAction* Action = MakeAction(Row.Name, false);
		Map(Action, Row.Key);
		if (Row.Pad.IsValid()) Map(Action, Row.Pad);
		ButtonActions.Add(Action);
	}
}

void ACityDrivePawn::PawnClientRestart()
{
	Super::PawnClientRestart();
	MakeActions();
	const APlayerController* Player = Cast<APlayerController>(GetController());
	if (!Player) return;
	if (UEnhancedInputLocalPlayerSubsystem* Input = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(Player->GetLocalPlayer()))
	{
		Input->ClearAllMappings();
		Input->AddMappingContext(Mapping, 0);
	}
}

void ACityDrivePawn::SetupPlayerInputComponent(UInputComponent* InputBase)
{
	Super::SetupPlayerInputComponent(InputBase);
	MakeActions();
	UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(InputBase);
	if (!Input)
	{
		UE_LOG(LogTemp, Error, TEXT("Enhanced Input is not the input class. Check [/Script/Engine.InputSettings] in DefaultInput.ini."));
		return;
	}
	for (const UInputAction* Action : {KeyDrive.Get(), KeySteer.Get(), PadDrive.Get(), PadSteer.Get(), DeviceSteer.Get(), DeviceThrottle.Get(), DeviceBrake.Get()})
		Input->BindActionValue(Action);
	const auto Bind = [&](EButton B, void (ACityDrivePawn::*Method)(const FInputActionValue&)) {
		Input->BindAction(ButtonActions[B].Get(), ETriggerEvent::Started, this, Method);
	};
	Bind(BtnLeft, &ACityDrivePawn::Press<BtnLeft>);
	Bind(BtnRight, &ACityDrivePawn::Press<BtnRight>);
	Bind(BtnReverse, &ACityDrivePawn::Press<BtnReverse>);
	Bind(BtnHazard, &ACityDrivePawn::Press<BtnHazard>);
	Bind(BtnPause, &ACityDrivePawn::Press<BtnPause>);
	Bind(BtnRestart, &ACityDrivePawn::Press<BtnRestart>);
	Bind(BtnAgain, &ACityDrivePawn::Press<BtnAgain>);
	Bind(BtnPlaces, &ACityDrivePawn::Press<BtnPlaces>);
	Bind(BtnUp, &ACityDrivePawn::Press<BtnUp>);
	Bind(BtnDown, &ACityDrivePawn::Press<BtnDown>);
	Bind(BtnFinish, &ACityDrivePawn::Press<BtnFinish>);
	Bind(BtnClear, &ACityDrivePawn::Press<BtnClear>);
	Bind(BtnRain, &ACityDrivePawn::Press<BtnRain>);
	Bind(BtnDusk, &ACityDrivePawn::Press<BtnDusk>);
	Bind(BtnNightFog, &ACityDrivePawn::Press<BtnNightFog>);
	Input->BindActionValue(ButtonActions[BtnHorn].Get());  // held, so it is read every frame
}

double ACityDrivePawn::Axis(const UInputAction* Action) const
{
	const UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(InputComponent);
	return Input && Action ? Input->GetBoundActionValue(Action).Get<float>() : 0.0;
}

Inputs ACityDrivePawn::ReadControls() const
{
	Inputs In;
	const double Keys = Axis(KeyDrive), Pad = Axis(PadDrive);
	In.throttle = FMath::Max(Keys > 0 ? .62 * Keys : 0, Pad);
	In.brake = FMath::Max(Keys < 0 ? -.55 * Keys : 0, -Pad);
	In.steer = Axis(KeySteer);

	const double Stick = Axis(PadSteer), Pushed = FMath::Max(0.0, (FMath::Abs(Stick) - .12) / .88);
	if (Pushed > 0) In.steer = FMath::Sign(Stick) * Pushed * Pushed;

	const auto Read = [this](int32 I, const UInputAction* Action, const FName& Key, const FVector2D& Range, double& Out) {
		if (Key.IsNone()) return false;
		const double Raw = Axis(Action);
		if (Raw != 0) bAwake[I] = true;
		if (bAwake[I]) Out = (Raw - Range.X) / (Range.Y - Range.X);
		return bAwake[I];
	};
	double Turned = 0, Gas = 0, Stop = 0;
	if (Read(0, DeviceSteer, WheelSteerKey, WheelSteerRange, Turned) && FMath::Abs(In.steer) < .01) In.steer = Turned / FMath::Max(.05f, WheelTravel);
	if (Read(1, DeviceThrottle, WheelThrottleKey, WheelPedalRange, Gas)) In.throttle = FMath::Max(In.throttle, Gas);
	if (Read(2, DeviceBrake, WheelBrakeKey, WheelPedalRange, Stop)) In.brake = FMath::Max(In.brake, Stop);

	In.steer = FMath::Clamp(In.steer, -1.0, 1.0);
	In.throttle = FMath::Clamp(In.throttle, 0.0, 1.0);
	In.brake = FMath::Clamp(In.brake, 0.0, 1.0);
	if (const UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(InputComponent)) In.horn = Input->GetBoundActionValue(ButtonActions[BtnHorn].Get()).Get<bool>();
	return In;
}

void ACityDrivePawn::Serve(ACityDriveManager& Manager)
{
	DriveSession& Drive = Manager.Drive();
	if (Drive.choosing())
	{
		// While the list is open the letters write the name of a street, so only the arrow keys move through it.
		const APlayerController* Player = Cast<APlayerController>(GetController());
		const auto Hit = [Player](const FKey& Key) { return Player && Player->WasInputKeyJustPressed(Key); };
		if (bPressed[BtnUp] || Hit(EKeys::Up)) Drive.moveChoice(-1);
		if (bPressed[BtnDown] || Hit(EKeys::Down)) Drive.moveChoice(1);
		for (TCHAR C = 'A'; C <= 'Z'; ++C)
			if (Hit(FKey(*FString::Chr(C)))) Drive.type(static_cast<char>(C + 32));
		static const FKey Digits[] = {EKeys::Zero, EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine};
		for (int32 I = 0; I < 10; ++I)
			if (Hit(Digits[I])) Drive.type(static_cast<char>('0' + I));
		if (Hit(EKeys::SpaceBar)) Drive.type(' ');
		if (Hit(EKeys::BackSpace)) Drive.type('\b');
		if (bPressed[BtnRestart]) Manager.Go();
		else if (bPressed[BtnFinish] || (bPressed[BtnPlaces] && !Hit(EKeys::M))) Drive.closeChoices();
		for (bool& bButton : bPressed) bButton = false;
		return;
	}
	if (bPressed[BtnPlaces]) Manager.Choose();
	if (bPressed[BtnLeft]) Drive.indicate(-1);
	if (bPressed[BtnRight]) Drive.indicate(1);
	if (bPressed[BtnReverse]) Drive.toggleReverse();
	if (bPressed[BtnHazard]) Drive.toggleHazard();
	if (bPressed[BtnPause] && !Manager.IsOver()) Drive.setPaused(!Drive.paused());
	if (bPressed[BtnFinish]) Manager.EndDrive();
	else if (bPressed[BtnRestart] && Manager.IsOver()) Manager.Choose();
	else if (bPressed[BtnAgain] && Manager.IsOver()) Manager.Again();
	if (ACityWeather* Weather = Cast<ACityWeather>(UGameplayStatics::GetActorOfClass(this, ACityWeather::StaticClass())))
	{
		if (bPressed[BtnClear]) Weather->SetWeather(ECityWeather::Clear, Weather->FogVisibilityMetres);
		if (bPressed[BtnRain]) Weather->SetWeather(ECityWeather::Rain, Weather->FogVisibilityMetres);
		if (bPressed[BtnDusk]) Weather->SetWeather(ECityWeather::Dusk, Weather->FogVisibilityMetres);
		if (bPressed[BtnNightFog]) Weather->SetWeather(ECityWeather::NightFog, Weather->FogVisibilityMetres);
	}
	for (bool& bButton : bPressed) bButton = false;
}

// ---- the car

void ACityDrivePawn::BeginPlay()
{
	Super::BeginPlay();
	Camera->SetFieldOfView(FieldOfView);
	Assets = UCityDriveAssets::Load();
	for (USpotLightComponent* Light : Headlights)
	{
		if (Assets && Assets->HeadlightBeam) Light->SetIESTexture(Assets->HeadlightBeam);
		else Light->SetIntensity(0.f);  // without its shape the beam would light up whole houses
	}
	BuildCar();
}

void ACityDrivePawn::BuildCar()
{
	const FCityModel* Model = Assets ? Assets->Find(TEXT("ego_car")) : nullptr;
	if (!Model) return;
	UStaticMeshComponent *Glass[3] = {}, *Displays[2] = {};
	TArray<UStaticMeshComponent*> Side;  // seen in the door mirrors
	const TMap<FName, FPiece*> Moving = {
		{TEXT("Wheel_FL"), &Wheels[0]}, {TEXT("Wheel_FR"), &Wheels[1]}, {TEXT("Wheel_RL"), &Wheels[2]}, {TEXT("Wheel_RR"), &Wheels[3]},
		{TEXT("Caliper_FL"), &Calipers[0]}, {TEXT("Caliper_FR"), &Calipers[1]}, {TEXT("SteeringWheel"), &Rim},
		{TEXT("Pedal_Accelerator"), &Accelerator}, {TEXT("Pedal_Brake"), &BrakePedal}};

	for (const FCityPart& Part : Model->Parts)
	{
		if (!Part.Mesh) continue;
		UStaticMeshComponent* Mesh = NewObject<UStaticMeshComponent>(this);
		Mesh->SetupAttachment(GetRootComponent());
		Mesh->SetMobility(EComponentMobility::Movable);
		Mesh->SetStaticMesh(Part.Mesh);
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetRelativeTransform(Part.Place());
		Mesh->RegisterComponent();
		Meshes.Add(Mesh);

		if (FPiece* const* Piece = Moving.Find(Part.PartName)) **Piece = {Mesh, &Part};
		Cabin->Add(Mesh, Part);
		if (Part.PartName == TEXT("Body") || Part.PartName == TEXT("Body_Trim") || Part.PartName == TEXT("Wheel_RL") || Part.PartName == TEXT("Wheel_RR")) Side.Add(Mesh);
		if (Part.PartName == TEXT("Mirror_L")) Glass[0] = Mesh;
		if (Part.PartName == TEXT("Mirror_R")) Glass[1] = Mesh;
		if (Part.PartName == TEXT("Mirror_C")) Glass[2] = Mesh;
		if (Part.PartName == TEXT("InstrumentScreen")) Displays[0] = Mesh;
		if (Part.PartName == TEXT("CentreScreen"))
		{
			Displays[1] = Mesh;
			ScreenAt = Part.Place().TransformPosition(Part.Mesh->GetBounds().Origin);
		}

		// One adjustable copy of each lamp material, shared by every mesh that uses it.
		for (const TCHAR* Slot : LampSlots)
		{
			const int32 Index = Mesh->GetMaterialIndex(Slot);
			if (Index == INDEX_NONE) continue;
			TObjectPtr<UMaterialInstanceDynamic>& Lamp = Lamps.FindOrAdd(Slot);
			if (!Lamp) Lamp = UMaterialInstanceDynamic::Create(Mesh->GetMaterial(Index), this);
			Mesh->SetMaterial(Index, Lamp);
		}
	}
	Mirrors->Setup(Glass, ToUnreal(Eye), UCityCabin::Material(TEXT("M_MirrorGlass"), Assets->MirrorMaterial), Side);
	Dashboard->Setup(Displays[0], Displays[1], UCityCabin::Material(TEXT("M_CabinScreen"), Assets->ScreenMaterial));
}

void ACityDrivePawn::Turn(const FPiece& Piece, const FQuat& By)
{
	if (Piece.Mesh) Piece.Mesh->SetRelativeTransform(Piece.Part->Place(By));
}

void ACityDrivePawn::Follow(const DriveSession& Drive, bool bLights, float ScreenBrightness, float DeltaSeconds)
{
	const EgoView& Ego = Drive.ego();
	const FTransform At = ToUnreal(Ego.at);
	SetActorLocationAndRotation(At.GetLocation(), At.GetRotation());

	const auto About = [](const FVector& Axis, double Degrees) { return FQuat(Axis, FMath::DegreesToRadians(Degrees)); };
	const FQuat Steered = About(FVector::ZAxisVector, roadWheelYawDeg(Ego.roadWheelRad));
	for (int32 I = 0; I < 4; ++I)
	{
		if (!Wheels[I].Part) continue;
		const FQuat Rolled = About(FVector::YAxisVector, FMath::Fmod(wheelRollDeg(Ego.travelled, FMath::Max(.1, Wheels[I].Part->Pivot.Z / kCmPerMetre)), 360.0));
		Turn(Wheels[I], I < 2 ? Steered * Rolled : Rolled);
	}
	for (const FPiece& Caliper : Calipers) Turn(Caliper, Steered);
	Turn(Rim, About(FVector::XAxisVector, steeringWheelDeg(Ego.steeringWheelRad)));
	Turn(Accelerator, About(FVector::YAxisVector, 14.0 * Ego.throttle));
	Turn(BrakePedal, About(FVector::YAxisVector, 10.0 * Ego.brake));

	const auto Set = [this](const TCHAR* Slot, bool bOn) {
		if (const TObjectPtr<UMaterialInstanceDynamic>* Lamp = Lamps.Find(Slot)) (*Lamp)->SetScalarParameterValue(TEXT("Glow"), bOn ? 1.f : 0.f);
	};
	Set(TEXT("Light_Brake"), Ego.braking);
	Set(TEXT("Light_Reverse"), Ego.reverse);
	Set(TEXT("Light_Tail"), bLights);
	Set(TEXT("Light_Headlight"), bLights);
	Set(TEXT("Light_Daytime"), true);
	Set(TEXT("Light_Indicator_L"), Ego.left);
	Set(TEXT("Light_Indicator_R"), Ego.right);
	for (USpotLightComponent* Light : Headlights) Light->SetVisibility(bLights);

	// The head turns a little into the bend.
	const FRotator Road(LookDown, FMath::Clamp(FMath::RadiansToDegrees(Ego.steeringWheelRad / 2.4 * .16), -17.0, 17.0), 0.0);
	// To choose a place the driver looks across at the screen.
	Lean = FMath::FInterpTo(Lean, Drive.choosing() ? 1.f : 0.f, DeltaSeconds, 5.f);
	const FRotator Screen = (ScreenAt - Camera->GetRelativeLocation()).Rotation();
	const float Eased = FMath::SmoothStep(0.f, 1.f, Lean);
	Camera->SetRelativeRotation(FQuat::Slerp(Road.Quaternion(), FRotator(Screen.Pitch * .92, Screen.Yaw * .9, 0).Quaternion(), Eased));
	Camera->SetFieldOfView(FMath::Lerp(FieldOfView, 44.f, Eased));
	Cabin->Update(DeltaSeconds);
	Mirrors->Update(DeltaSeconds, MirrorRate, Camera->GetRelativeRotation().Yaw, Camera->FieldOfView, 2.5f * ScreenBrightness, Cabin->Wet());
	Dashboard->Update(Drive, bLights, ScreenBrightness, DeltaSeconds);
}
