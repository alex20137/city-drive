#include "Game/CityDriveHUD.h"

#include "Engine/Canvas.h"
#include "Game/CityDriveManager.h"
#include "Game/CityText.h"
#include "Kismet/GameplayStatics.h"

namespace
{
	const FLinearColor White(.95f, .95f, .93f), Quiet(.78f, .8f, .82f), Amber(1.f, .62f, .12f), Red(1.f, .26f, .2f), Green(.35f, .85f, .5f), Shade(0.f, 0.f, 0.f, .55f);
	FString Show(const std::string& S) { return FString(UTF8_TO_TCHAR(citybridge::plainText(S).c_str())); }
	FString Clock(double Seconds) { return FString::Printf(TEXT("%d:%02d"), static_cast<int32>(Seconds) / 60, static_cast<int32>(Seconds) % 60); }
}

void ACityDriveHUD::Write(const FString& Text, float X, float Y, float Size, const FLinearColor& Colour, float Align)
{
	CityText::Draw(*Canvas, Text, X * Unit, Y * Unit, Size * Unit, Colour, Align);
}

void ACityDriveHUD::DrawHUD()
{
	Super::DrawHUD();
	if (!Canvas) return;
	Unit = Canvas->ClipY / 1080.f;
	Wide = Canvas->ClipX / Unit;
	const ACityDriveManager* Manager = Cast<ACityDriveManager>(UGameplayStatics::GetActorOfClass(this, ACityDriveManager::StaticClass()));
	if (!Manager) return;
	if (!Manager->Problem().IsEmpty())
	{
		DrawRect(Shade, 0.f, 0.f, Canvas->ClipX, 70.f * Unit);
		Write(Manager->Problem(), 40.f, 20.f, 28.f, Amber);
	}
	if (!Manager->Drive().running()) return;
	Write(TEXT("Map data (c) OpenStreetMap contributors, ODbL"), 24.f, 1052.f, 17.f, Quiet);  // the licence of the map asks for this
	if (Manager->IsOver()) DrawDebrief(*Manager);
	else DrawDrive(*Manager);
}

void ACityDriveHUD::DrawDrive(const ACityDriveManager& Manager)
{
	const citybridge::DriveSession& Drive = Manager.Drive();
	// Speed, limit and route are on the car's own displays. Advice stands at the lower left, clear of the road and the mirrors.
	float Bottom = 1050.f;
	const TArray<citybridge::Message>& Messages = Manager.Messages();
	for (int32 I = Messages.Num() - 1; I >= FMath::Max(0, Messages.Num() - 1); --I)
	{
		const citybridge::Message& M = Messages[I];
		const TArray<FString> Rows = CityText::Wrap(Show(M.advice), 23.f * Unit, 620.f * Unit);
		const float Tall = 58.f + 29.f * Rows.Num(), Y = Bottom - Tall;
		DrawRect(Shade, 160.f * Unit, Y * Unit, 660.f * Unit, Tall * Unit);
		Write(Show(M.title), 180.f, Y + 8.f, 31.f, M.law ? Red : M.slip ? Amber : M.good ? Green : White);
		for (int32 R = 0; R < Rows.Num(); ++R) Write(Rows[R], 180.f, Y + 46.f + 29.f * R, 23.f, Quiet);
		Bottom = Y - 10.f;
	}
	if (Drive.choosing()) Write(TEXT("Type a street or choose with Up and Down. Enter sets off, Tab closes the list"), Wide / 2.f, 1000.f, 30.f, White, .5f);
	if (Manager.ShowsCard())
	{
		const citydrive::Card& Card = Drive.card();
		TArray<FString> Rows;
		for (const char* Line : Card.lines)
			for (const FString& Row : CityText::Wrap(Show(Line), 22.f * Unit, 620.f * Unit)) Rows.Add(Row);
		if (!Rows.IsEmpty())
		{
			const float Tall = 58.f + 28.f * Rows.Num(), Y = Bottom - Tall;
			DrawRect(Shade, 160.f * Unit, Y * Unit, 660.f * Unit, Tall * Unit);
			Write(Show(Card.title), 180.f, Y + 8.f, 29.f, White);
			for (int32 R = 0; R < Rows.Num(); ++R) Write(Rows[R], 180.f, Y + 46.f + 28.f * R, 22.f, Quiet);
		}
	}
	if (Manager.IsRide()) Write(TEXT("Watching: the car drives itself"), Wide - 40.f, 40.f, 26.f, Quiet, 1.f);
	if (Drive.paused()) Write(TEXT("Paused. Press P to go on."), Wide / 2.f, 480.f, 44.f, White, .5f);
}

void ACityDriveHUD::DrawDebrief(const ACityDriveManager& Manager)
{
	const citybridge::DriveSession& Drive = Manager.Drive();
	const float Left = Wide / 2.f - 620.f;
	DrawRect(FLinearColor(0.f, 0.f, 0.f, .8f), 0.f, 0.f, Canvas->ClipX, Canvas->ClipY);
	Write(Drive.done() ? TEXT("You have arrived") : TEXT("Drive ended"), Left, 70.f, 54.f, White);
	Write(Show(Drive.debriefSummary()), Left, 142.f, 30.f, Quiet);

	const std::vector<citybridge::Message> All = Drive.debrief();
	constexpr int32 Most = 10;
	const int32 Count = static_cast<int32>(All.size()), Shown = FMath::Min(Count, Most);
	// Offences first, then the rest, each in the order it happened.
	float Y = 210.f;
	int32 Written = 0;
	for (const int32 Rank : {0, 1, 2})
		for (const citybridge::Message& M : All)
		{
			if ((M.law ? 0 : M.slip ? 1 : 2) != Rank || Written >= Shown) continue;
			++Written;
			Write(Clock(M.t), Left, Y, 26.f, Quiet);
			Write(Show(M.title), Left + 100.f, Y, 28.f, M.law ? Red : M.slip ? Amber : M.good ? Green : White);
			Write(FString::Printf(TEXT("%d km/h"), M.speedKmh), Left + 1240.f, Y, 24.f, Quiet, 1.f);
			Write(Show(M.advice), Left + 100.f, Y + 34.f, 22.f, Quiet);
			Y += 74.f;
		}
	if (Count > Shown) Write(FString::Printf(TEXT("and %d more"), Count - Shown), Left + 100.f, Y, 24.f, Quiet);
	Write(TEXT("Enter: next destination      Backspace: the same drive again"), Left, 1010.f, 28.f, White);
}
