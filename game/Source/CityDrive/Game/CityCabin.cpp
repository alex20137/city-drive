#include "Game/CityCabin.h"

#include "Components/StaticMeshComponent.h"
#include "Game/CityDriveAssets.h"
#include "Game/CityWeather.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
	constexpr float SweepSeconds = 1.25f, PeriodSeconds = 2.7f;  // there and back, then a pause
	// From ego_car.py, which prints them: how far each blade turns, and how far its sprung arm dips to follow the curved glass at eight even steps on the way.
	constexpr double WiperEnd[2] = {84.0, 88.0};
	constexpr double Dip[2][8] = {{-.25, -.5, -1.25, -1.75, -2.25, -2.5, -2.5, -1.5}, {-.25, -.75, -1.0, -1.25, -1.0, -.25, .75, 2.25}};
}

UMaterialInterface* UCityCabin::Material(const TCHAR* Name, UMaterialInterface* Otherwise)
{
	UMaterialInterface* Found = LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/CityDrive/Materials/%s.%s"), Name, Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
	return Found ? Found : Otherwise;
}

void UCityCabin::Add(UStaticMeshComponent* Mesh, const FCityPart& Part)
{
	const FString Name = Part.PartName.ToString();
	if (Name == TEXT("Wiper_L")) Wipers[0] = {Mesh, &Part};
	if (Name == TEXT("Wiper_R")) Wipers[1] = {Mesh, &Part};
	const TCHAR* Kind = Name == TEXT("Glass_Windscreen") ? TEXT("Windscreen") : Name.StartsWith(TEXT("Glass_")) ? TEXT("SideGlass") : nullptr;
	if (!Kind) return;
	UMaterialInterface* Dry = Material(*FString::Printf(TEXT("M_%s"), Kind));
	UMaterialInterface* Wet = Material(*FString::Printf(TEXT("M_%s_Rain"), Kind));
	if (!Dry || !Wet) return;
	UMaterialInstanceDynamic* Drops = UMaterialInstanceDynamic::Create(Wet, this);
	Drops->SetScalarParameterValue(TEXT("Sweep"), SweepSeconds);
	Drops->SetScalarParameterValue(TEXT("Period"), PeriodSeconds);
	Mesh->SetMaterial(0, Dry);
	Mesh->SetCastShadow(false);
	Panes.Add({Mesh, Dry, Drops});
	Held.Add(Dry);
	Held.Add(Drops);
}

void UCityCabin::Show(bool bWet)
{
	if (bWet == bShownWet) return;
	bShownWet = bWet;
	for (const FPane& Pane : Panes) Pane.Mesh->SetMaterial(0, bWet ? static_cast<UMaterialInterface*>(Pane.Wet) : Pane.Dry);
}

void UCityCabin::Update(float DeltaSeconds)
{
	if (!Weather.IsValid()) Weather = Cast<ACityWeather>(UGameplayStatics::GetActorOfClass(this, ACityWeather::StaticClass()));
	const bool bRain = Weather.IsValid() && Weather->Preset == ECityWeather::Rain;
	// The glass is wet after a few seconds and takes longer to dry. The wipers finish their stroke before they stop.
	Water = FMath::Clamp(Water + DeltaSeconds * (bRain ? 1.f / 6.f : -1.f / 15.f), 0.f, 1.f);
	Show(Water > 0.f);
	const bool bResting = Phase >= SweepSeconds;
	if (bRain || !bResting) Phase += DeltaSeconds;
	if (bRain && Phase >= PeriodSeconds) { Phase = FMath::Fmod(Phase, PeriodSeconds); Cycle = (Cycle + 1) % 512; }
	if (!bRain && Water <= 0.f) Phase = SweepSeconds;
	Clock = FMath::Fmod(Clock + DeltaSeconds, 4096.f);

	const double Along = Phase < SweepSeconds ? .5 - .5 * FMath::Cos(UE_DOUBLE_TWO_PI * Phase / SweepSeconds) : 0.0;
	for (int32 I = 0; I < 2; ++I)
	{
		if (!Wipers[I].Mesh) continue;
		const double Step = Along * 7.0;
		const int32 From = FMath::Min(6, FMath::FloorToInt32(Step));
		const double Tilt = FMath::Lerp(Dip[I][From], Dip[I][From + 1], Step - From) - Dip[I][0];
		const FQuat By = FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(WiperEnd[I] * Along)) * FQuat(FVector::YAxisVector, FMath::DegreesToRadians(Tilt));
		Wipers[I].Mesh->SetRelativeTransform(Wipers[I].Part->Place(By));
	}
	if (!bShownWet) return;
	for (const FPane& Pane : Panes)
	{
		Pane.Wet->SetScalarParameterValue(TEXT("Phase"), Phase);
		Pane.Wet->SetScalarParameterValue(TEXT("Cycle"), Cycle);
		Pane.Wet->SetScalarParameterValue(TEXT("Water"), Water);
		Pane.Wet->SetScalarParameterValue(TEXT("Clock"), Clock);
	}
}
