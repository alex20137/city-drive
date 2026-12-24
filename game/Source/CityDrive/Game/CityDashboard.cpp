#include "Game/CityDashboard.h"

#include "CanvasItem.h"
#include "CanvasTypes.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Game/CityText.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
	constexpr float Interval = 1.f / 20.f;
	// Pixels in the proportions of the two displays: 25.2 x 9.3 cm and 23.9 x 13.8 cm.
	constexpr int32 Sizes[2][2] = {{2048, 756}, {1536, 884}};
	constexpr float Shrink = .5f;  // drawn at these sizes, stored at half: about as many pixels as the displays cover on screen
	const FLinearColor Back(.0015f, .002f, .003f), White(.85f, .87f, .9f), Quiet(.16f, .18f, .21f), Blue(.05f, .32f, .9f), Red(.9f, .05f, .02f), Green(.03f, .8f, .16f), Amber(.9f, .36f, .02f);

	FVector2D OnCircle(const FVector2D& Centre, double Radius, double Degrees)
	{
		const double A = FMath::DegreesToRadians(Degrees);
		return Centre + FVector2D(FMath::Cos(A), FMath::Sin(A)) * Radius;
	}

	void Arc(CityText::FStrokes& Strokes, const FVector2D& Centre, double Radius, double From, double To, float Thickness, const FLinearColor& Colour)
	{
		const int32 Steps = FMath::Max(1, FMath::CeilToInt32(FMath::Abs(To - From) / 4.0));
		for (int32 I = 0; I < Steps; ++I)
			Strokes.Line(OnCircle(Centre, Radius, FMath::Lerp(From, To, double(I) / Steps)), OnCircle(Centre, Radius, FMath::Lerp(From, To, double(I + 1) / Steps)), Thickness, Colour);
	}

	/** A dial runs clockwise from 0 at the lower left to Most at the lower right. */
	struct FDial { FVector2D Centre; int32 Most, Small, Large; const TCHAR* Unit; };
	constexpr double DialRadius = 320;
	const FDial Dials[2] = {
		{FVector2D(400, Sizes[0][1] / 2 + 20), 200, 10, 40, TEXT("km/h")},
		{FVector2D(Sizes[0][0] - 400, Sizes[0][1] / 2 + 20), 100, 5, 20, TEXT("% power")},
	};
	double DialAngle(const FDial& D, double Value) { return 140.0 + 260.0 * FMath::Clamp(Value / D.Most, 0.0, 1.0); }

	void DialFace(UCanvas& Canvas, CityText::FStrokes& Strokes, const FDial& D)
	{
		// The dial lies a little deeper than the glass: a bright rim, its shadow, and a plate that gets lighter towards the middle.
		const struct { float Radius; FLinearColor Colour; } Plate[] = {{1.10f, {.030f, .034f, .040f}}, {1.085f, {.0008f, .001f, .0015f}}, {1.03f, {.0035f, .0042f, .0055f}}, {.80f, {.0046f, .0056f, .0072f}}, {.55f, {.0060f, .0072f, .0092f}}};
		for (const auto& Ring : Plate)
		{
			FCanvasNGonItem Disc(D.Centre, FVector2D(DialRadius * Ring.Radius), 96, Ring.Colour);
			Canvas.DrawItem(Disc);
		}
		Arc(Strokes, D.Centre, DialRadius, 140, 400, 5.f, Quiet);
		for (int32 V = 0; V <= D.Most; V += D.Small)
		{
			const bool bLarge = V % D.Large == 0;
			const double A = DialAngle(D, V);
			Strokes.Line(OnCircle(D.Centre, DialRadius - 14, A), OnCircle(D.Centre, DialRadius - (bLarge ? 46 : 30), A), bLarge ? 7.f : 4.f, bLarge ? White : Quiet);
			if (!bLarge) continue;
			const FVector2D At = OnCircle(D.Centre, DialRadius - 86, A);
			CityText::Draw(Canvas, FString::FromInt(V), At.X, At.Y - 25, 50, White, .5f);
		}
		CityText::Draw(Canvas, D.Unit, D.Centre.X, D.Centre.Y + DialRadius * .62, 42, Quiet * 2.f, .5f);
	}

	void DialHand(CityText::FStrokes& Strokes, const FDial& D, double Value)
	{
		const double A = DialAngle(D, Value);
		if (A > 140.5) Arc(Strokes, D.Centre, DialRadius, 140, A, 12.f, Blue);
		Strokes.Line(OnCircle(D.Centre, 70, A), OnCircle(D.Centre, DialRadius - 24, A), 12.f, Red);
	}

	void Arrow(CityText::FStrokes& Strokes, const FVector2D& Tip, float Size, int32 Side, const FLinearColor& Colour)
	{
		Strokes.Triangle(Tip, Tip + FVector2D(-Side * Size, -Size * .8), Tip + FVector2D(-Side * Size, Size * .8), Colour);
		Strokes.Line(Tip + FVector2D(-Side * Size, 0), Tip + FVector2D(-Side * Size * 1.8, 0), Size * .7f, Colour);
	}

	void LimitSign(UCanvas& Canvas, CityText::FStrokes& Strokes, const FVector2D& Centre, float Radius, double Limit, bool bOver)
	{
		Arc(Strokes, Centre, Radius, 0, 360, Radius * .22f, Red);
		CityText::Draw(Canvas, FString::FromInt(FMath::RoundToInt32(Limit)), Centre.X, Centre.Y - Radius * .56f, Radius * 1.12f, bOver ? Red : White, .5f, true);
	}
}

void UCityDashboard::Setup(UStaticMeshComponent* Instruments, UStaticMeshComponent* Centre, UMaterialInterface* Material)
{
	if (!Material || Targets.Num() > 0) return;
	const auto NewTarget = [this](int32 I) {
		return UKismetRenderingLibrary::CreateRenderTarget2D(this, FMath::RoundToInt32(Sizes[I][0] * Shrink), FMath::RoundToInt32(Sizes[I][1] * Shrink), RTF_RGBA16f);
	};
	Face = NewTarget(0);
	UStaticMeshComponent* const Displays[2] = {Instruments, Centre};
	for (int32 I = 0; I < 2; ++I)
	{
		UTextureRenderTarget2D* Target = NewTarget(I);
		UMaterialInstanceDynamic* Picture = UMaterialInstanceDynamic::Create(Material, this);
		Picture->SetTextureParameterValue(TEXT("Picture"), Target);
		if (Displays[I]) Displays[I]->SetMaterial(0, Picture);
		Targets.Add(Target);
		Pictures.Add(Picture);
	}
}

void UCityDashboard::Paint(UTextureRenderTarget2D* Target, int32 Display, const UTextureRenderTarget2D* Under, TFunctionRef<void(UCanvas&, CityText::FStrokes&)> Draw)
{
	UCanvas* Canvas = nullptr;
	FVector2D Stored;
	FDrawToRenderTargetContext Context;
	UKismetRenderingLibrary::BeginDrawCanvasToRenderTarget(this, Target, Canvas, Stored, Context);
	if (Canvas)
	{
		Canvas->Canvas->PushRelativeTransform(FScaleMatrix(FVector(Shrink, Shrink, 1.f)));
		const FVector2D Size(Sizes[Display][0], Sizes[Display][1]);
		FCanvasTileItem Ground(FVector2D::ZeroVector, Under ? Under->GetResource() : GWhiteTexture, Size, Under ? FLinearColor::White : Back);
		Ground.BlendMode = SE_BLEND_Opaque;
		Canvas->DrawItem(Ground);
		CityText::FStrokes Strokes;
		Draw(*Canvas, Strokes);
		Strokes.Draw(*Canvas);
		Canvas->Canvas->PopTransform();
	}
	UKismetRenderingLibrary::EndDrawCanvasToRenderTarget(this, Context);
}

void UCityDashboard::Update(const citybridge::DriveSession& Drive, bool bLights, float Brightness, float DeltaSeconds)
{
	const citybridge::EgoView& Ego = Drive.ego();
	const double LimitKmh = Drive.limitKmh();
	Power = FMath::FInterpTo(Power, Ego.throttle * 100.0, DeltaSeconds, 5.0);
	Waited += DeltaSeconds;
	if (Targets.IsEmpty() || Waited < Interval) return;
	Navigation.Follow(Drive, Waited);
	Waited = 0.f;
	for (UMaterialInstanceDynamic* Picture : Pictures) Picture->SetScalarParameterValue(TEXT("Brightness"), Brightness);

	// The dials never change. They are drawn a few times because the first letters may not have reached the graphics card yet.
	const bool bFirst = FaceDraws < 10;
	if (bFirst)
	{
		++FaceDraws;
		Paint(Face, 0, nullptr, [](UCanvas& Canvas, CityText::FStrokes& Strokes) {
			for (const FDial& D : Dials) DialFace(Canvas, Strokes, D);
			CityText::Draw(Canvas, TEXT("km/h"), Sizes[0][0] / 2, 420, 54, Quiet * 2.f, .5f);
		});
	}

	// A display is drawn again only when something on it has changed. Hands move in steps of about a quarter of a degree.
	const bool bOver = Ego.speedKmh > LimitKmh + .5;
	const FString Shown[2] = {
		FString::Printf(TEXT("%d %d %d %.0f %d%d%d%d%d"), FMath::RoundToInt32(Ego.speedKmh), FMath::RoundToInt32(Ego.speedKmh * 5), FMath::RoundToInt32(Power * 10), LimitKmh, bOver, Ego.reverse, Ego.left, Ego.right, bLights),
		FString::Printf(TEXT("%s %d %.0f %d %s"), *FDateTime::Now().ToString(TEXT("%H:%M")), FMath::RoundToInt32(Ego.speedKmh), LimitKmh, bLights, *Navigation.Fingerprint()),
	};
	for (int32 I = 0; I < 2; ++I)
	{
		if (!bFirst && Shown[I] == Last[I]) continue;
		Last[I] = Shown[I];
		Paint(Targets[I], I, I == 0 ? Face : nullptr, [&](UCanvas& Canvas, CityText::FStrokes& Strokes) {
			if (I == 0) DrawInstruments(Canvas, Strokes, Ego, LimitKmh, bLights);
			else Navigation.Draw(Canvas, Strokes, FVector2D(Sizes[1][0], Sizes[1][1]), Drive, bLights);
		});
	}
}

void UCityDashboard::DrawInstruments(UCanvas& Canvas, CityText::FStrokes& Strokes, const citybridge::EgoView& Ego, double LimitKmh, bool bLights) const
{
	const double Middle = Sizes[0][0] / 2;
	const bool bOver = Ego.speedKmh > LimitKmh + .5;
	DialHand(Strokes, Dials[0], Ego.speedKmh);
	DialHand(Strokes, Dials[1], Power);
	CityText::Draw(Canvas, FString::FromInt(FMath::RoundToInt32(Ego.speedKmh)), Middle, 190, 230, bOver ? Red : White, .5f, true);
	LimitSign(Canvas, Strokes, {Middle - 110, 600}, 62, LimitKmh, bOver);
	CityText::Draw(Canvas, Ego.reverse ? TEXT("R") : TEXT("D"), Middle + 110, 545, 110, Ego.reverse ? Amber : White, .5f, true);
	if (Ego.left) Arrow(Strokes, {Middle - 230, 100}, 58, -1, Green);
	if (Ego.right) Arrow(Strokes, {Middle + 230, 100}, 58, 1, Green);
	if (bLights) CityText::Draw(Canvas, TEXT("LIGHTS"), Middle, 78, 44, Green, .5f, true);
}
