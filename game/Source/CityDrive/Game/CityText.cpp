#include "Game/CityText.h"

#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/Font.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/SlateRenderer.h"
#include "UObject/StrongObjectPtr.h"

namespace
{
	/** A canvas only draws fonts that are assets; the engine's style fonts are silently skipped. */
	FSlateFontInfo Font(float Height, bool bBold)
	{
		static const TStrongObjectPtr<UFont> Roboto(LoadObject<UFont>(nullptr, TEXT("/Engine/EngineFonts/Roboto.Roboto")));
		return FSlateFontInfo(Roboto.Get(), FMath::Max(1.f, Height * .64f), bBold ? TEXT("Bold") : TEXT("Regular"));
	}
}

float CityText::Width(const FString& Text, float Height, bool bBold)
{
	if (!FSlateApplication::IsInitialized()) return 0.f;
	return FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(Text, Font(Height, bBold)).X;
}

void CityText::Draw(UCanvas& Canvas, const FString& Text, float X, float Y, float Height, const FLinearColor& Colour, float Align, bool bBold)
{
	const float Shift = Align > 0.f ? Width(Text, Height, bBold) * Align : 0.f;
	FCanvasTextItem Item(FVector2D(X - Shift, Y), FText::FromString(Text), Font(Height, bBold), Colour);
	Item.BlendMode = SE_BLEND_Translucent;
	Canvas.DrawItem(Item);
}

TArray<FString> CityText::Wrap(const FString& Text, float Height, float MostWidth)
{
	TArray<FString> Words, Lines;
	Text.ParseIntoArray(Words, TEXT(" "));
	FString Row;
	for (const FString& Word : Words)
	{
		const FString Longer = Row.IsEmpty() ? Word : Row + TEXT(" ") + Word;
		if (!Row.IsEmpty() && Width(Longer, Height) > MostWidth)
		{
			Lines.Add(Row);
			Row = Word;
		}
		else Row = Longer;
	}
	if (!Row.IsEmpty()) Lines.Add(Row);
	return Lines;
}

void CityText::FStrokes::Triangle(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FLinearColor& Colour)
{
	FCanvasUVTri T;
	T.V0_Pos = A;
	T.V1_Pos = B;
	T.V2_Pos = C;
	T.V0_UV = T.V1_UV = T.V2_UV = FVector2D::ZeroVector;
	T.V0_Color = T.V1_Color = T.V2_Color = Colour;
	Triangles.Add(T);
}

void CityText::FStrokes::Line(const FVector2D& From, const FVector2D& To, float Thickness, const FLinearColor& Colour)
{
	// Two triangles, slightly longer than the line so that the pieces of an arc close up.
	const FVector2D Along = (To - From).GetSafeNormal() * (Thickness * .12), Side(-Along.Y / .24, Along.X / .24);
	const FVector2D A = From - Along, B = To + Along;
	Triangle(A + Side, B + Side, B - Side, Colour);
	Triangle(A + Side, B - Side, A - Side, Colour);
}

void CityText::FStrokes::Draw(UCanvas& Canvas)
{
	if (Triangles.IsEmpty()) return;
	FCanvasTriangleItem Item(Triangles, GWhiteTexture);
	Canvas.DrawItem(Item);
	Triangles.Reset();
}
