// Sharp text on a canvas, at any size, for the screen and for the car's own displays.
#pragma once

#include "CoreMinimal.h"
#include "CanvasTypes.h"

class UCanvas;

namespace CityText
{
	/** Height is the height of a line in canvas pixels. Align: 0 left, 0.5 centred, 1 right. */
	void Draw(UCanvas& Canvas, const FString& Text, float X, float Y, float Height, const FLinearColor& Colour, float Align = 0.f, bool bBold = false);
	float Width(const FString& Text, float Height, bool bBold = false);
	TArray<FString> Wrap(const FString& Text, float Height, float MostWidth);

	/** Lines and triangles, sent to the canvas together: one by one, each would cost a drawing pass of its own. */
	class FStrokes
	{
	public:
		void Line(const FVector2D& From, const FVector2D& To, float Thickness, const FLinearColor& Colour);
		void Triangle(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FLinearColor& Colour);
		void Draw(UCanvas& Canvas);

	private:
		TArray<FCanvasUVTri> Triangles;
	};
}
