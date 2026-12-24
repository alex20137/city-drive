#include "Game/CityNavigation.h"

#include "Engine/Canvas.h"

using namespace citydrive;

namespace
{
	FLinearColor Hex(uint32 Rgb, float Alpha = 1.f)
	{
		FLinearColor C(FColor((Rgb >> 16) & 255, (Rgb >> 8) & 255, Rgb & 255));
		C.A = Alpha;
		return C;
	}

	struct FTheme { FLinearColor Ground, Edge, Road, Main, Label, Halo, Card, CardText, CardQuiet, Dock; };
	const FTheme& Theme(bool bNight)
	{
		static const FTheme Day{Hex(0xE6EAEE), Hex(0xB9C2CC), Hex(0xFFFFFF), Hex(0xFFF3C9), Hex(0x3B4650), Hex(0xFFFFFF), Hex(0xFFFFFF), Hex(0x1C2126), Hex(0x66717C), Hex(0x15171A)};
		static const FTheme Night{Hex(0x1B2230), Hex(0x111722), Hex(0x3A465A), Hex(0x55627A), Hex(0xC4CEDB), Hex(0x111722), Hex(0x262E3D), Hex(0xF2F5F8), Hex(0x9AA7B8), Hex(0x0B0D10)};
		return bNight ? Night : Day;
	}
	const FLinearColor RouteColour = Hex(0x7A4DFF), RouteEdge = Hex(0x4B22C9), SlowColour = Hex(0xFF9F2E), StuckColour = Hex(0xE5322D), CarColour = Hex(0x18B4F1), Bright = Hex(0xFFFFFF);

	constexpr double DockWide = 136;

	void Disc(CityText::FStrokes& S, const FVector2D& C, double R, const FLinearColor& Colour, int32 Steps = 28)
	{
		FVector2D Last = C + FVector2D(R, 0);
		for (int32 I = 1; I <= Steps; ++I)
		{
			const double A = UE_TWO_PI * I / Steps;
			const FVector2D Next = C + FVector2D(FMath::Cos(A), FMath::Sin(A)) * R;
			S.Triangle(C, Last, Next, Colour);
			Last = Next;
		}
	}

	void PaintBox(CityText::FStrokes& S, double X, double Y, double W, double H, double R, const FLinearColor& Colour)
	{
		const FVector2D Middle(X + W / 2, Y + H / 2);
		const FVector2D Corners[4] = {{X + W - R, Y + H - R}, {X + R, Y + H - R}, {X + R, Y + R}, {X + W - R, Y + R}};
		TArray<FVector2D, TInlineAllocator<32>> Rim;
		for (int32 C = 0; C < 4; ++C)
			for (int32 I = 0; I <= 6; ++I)
			{
				const double A = UE_HALF_PI * (C + I / 6.0);
				Rim.Add(Corners[C] + FVector2D(FMath::Cos(A), FMath::Sin(A)) * R);
			}
		for (int32 I = 0; I < Rim.Num(); ++I) S.Triangle(Middle, Rim[I], Rim[(I + 1) % Rim.Num()], Colour);
	}

	/** A turn arrow in a square of this size around the middle. Angle: positive left, in radians. */
	void TurnArrow(CityText::FStrokes& S, const FVector2D& C, double Size, double Angle, const FLinearColor& Colour)
	{
		const double Thick = Size * .17, U = Size / 2;
		const auto Head = [&](const FVector2D& Tip, const FVector2D& Along) {
			const FVector2D Side(-Along.Y, Along.X), Foot = Tip - Along * Size * .34;
			S.Triangle(Tip, Foot + Side * Size * .27, Foot - Side * Size * .27, Colour);
		};
		if (FMath::Abs(Angle) < .35)
		{
			S.Line(C + FVector2D(0, U), C - FVector2D(0, U * .4), Thick, Colour);
			Head(C - FVector2D(0, U), {0, -1});
			return;
		}
		const double Side = Angle > 0 ? -1 : 1;
		if (FMath::Abs(Angle) > 2.4)
		{
			const FVector2D Top = C + FVector2D(0, -U * .25);
			const double R = U * .5;
			S.Line(Top + FVector2D(-Side * R, 0), C + FVector2D(-Side * R, U), Thick, Colour);
			for (int32 I = 0; I < 12; ++I)
			{
				const double A = UE_PI * I / 12, B = UE_PI * (I + 1) / 12;
				S.Line(Top + FVector2D(-Side * R * FMath::Cos(A), -R * FMath::Sin(A)), Top + FVector2D(-Side * R * FMath::Cos(B), -R * FMath::Sin(B)), Thick, Colour);
			}
			S.Line(Top + FVector2D(Side * R, 0), Top + FVector2D(Side * R, U * .3), Thick, Colour);
			Head(C + FVector2D(Side * R, U * .65), {0, 1});
			return;
		}
		// Up, round the corner, then out along the new road.
		const double Out = FMath::Clamp(FMath::Abs(Angle), .5, 2.2);
		const FVector2D Along(Side * FMath::Sin(Out), -FMath::Cos(Out)), Bend = C + FVector2D(-Side * U * .45, -U * .15);
		const FVector2D From = Bend + FVector2D(0, U * .42), To = Bend + Along * U * .42;
		S.Line(C + FVector2D(-Side * U * .45, U), From, Thick, Colour);
		FVector2D Last = From;
		for (int32 I = 1; I <= 8; ++I)
		{
			const double T = I / 8.0;
			const FVector2D P = From * FMath::Square(1 - T) + Bend * 2 * T * (1 - T) + To * T * T;
			S.Line(Last, P, Thick, Colour);
			Last = P;
		}
		const FVector2D Tip = Bend + Along * U * 1.3;
		S.Line(To, Tip - Along * Size * .3, Thick, Colour);
		Head(Tip, Along);
	}

	/** Looks down on the map at 45 degrees from behind the car. Ground points are x east, y north, in metres. */
	struct FEye
	{
		FVector2D Car, Fore, Left, Centre;
		double Focal, Far, Lead;
		static constexpr double Tilt = .70710678;

		FEye(const FVector2D& InCar, double Heading, double Scale, const FVector2D& Size)
			: Car(InCar), Fore(FMath::Cos(Heading), FMath::Sin(Heading)), Left(-Fore.Y, Fore.X), Centre(DockWide + (Size.X - DockWide) * .56, Size.Y / 2), Focal(950), Far(950 / Scale), Lead(Far * .235) {}

		FVector2D Local(const FVector2D& P) const { return {FVector2D::DotProduct(P - Car, Fore) - Lead, FVector2D::DotProduct(P - Car, Left)}; }
		double Nearest() const { return -Far * .75; }
		FVector2D Screen(const FVector2D& L) const
		{
			const double Depth = Far + L.X * Tilt;
			return Centre + FVector2D(-Focal * L.Y / Depth, -Focal * L.X * Tilt / Depth);
		}
		double PixelsPerMetre(const FVector2D& L) const { return Focal / (Far + L.X * Tilt); }
		bool Sees(const FVector2D& L, double Margin = 0) const { return L.X > Nearest() && L.X < Far * 3.2 && FMath::Abs(L.Y) < (Far + L.X * Tilt) * .95 + Margin; }

		/** A flat strip on the ground, with a round joint at each end. */
		void Strip(CityText::FStrokes& S, FVector2D A, FVector2D B, double Half, const FLinearColor& Colour, bool bJoint) const
		{
			A = Local(A);
			B = Local(B);
			if ((A.X < Nearest() && B.X < Nearest()) || (!Sees(A, 30) && !Sees(B, 30) && !Sees((A + B) / 2, 30))) return;
			if (bJoint && Sees(B, 30))
			{
				FVector2D Last = Screen(B + FVector2D(Half, 0));
				const FVector2D Middle = Screen(B);
				for (int32 I = 1; I <= 10; ++I)
				{
					const double T = UE_TWO_PI * I / 10;
					const FVector2D Next = Screen(B + FVector2D(FMath::Cos(T), FMath::Sin(T)) * Half);
					S.Triangle(Middle, Last, Next, Colour);
					Last = Next;
				}
			}
			if (A.X < Nearest()) A = FMath::Lerp(A, B, (Nearest() - A.X) / (B.X - A.X));
			if (B.X < Nearest()) B = FMath::Lerp(B, A, (Nearest() - B.X) / (A.X - B.X));
			const FVector2D Along = (B - A).GetSafeNormal(), Side = FVector2D(-Along.Y, Along.X) * Half;
			const FVector2D P = Screen(A + Side), Q = Screen(B + Side), R = Screen(B - Side), T = Screen(A - Side);
			S.Triangle(P, Q, R, Colour);
			S.Triangle(P, R, T, Colour);
		}
	};

	/** Text to write after the shapes it stands on. */
	struct FWords { FString Text; double X, Y; float Tall; FLinearColor Colour; float Align; bool bBold; };

	/** The phone's own bar at the driver's side: time, reception and the open apps. */
	void PhoneBar(CityText::FStrokes& Strokes, TArray<FWords>& Words, const FVector2D& Size)
	{
		PaintBox(Strokes, 0, 0, DockWide, Size.Y, 1, Hex(0x15171A));
		const double C = DockWide / 2;
		Words.Add({FDateTime::Now().ToString(TEXT("%H:%M")), C, 24, 46, Bright, .5f, true});
		for (int32 I = 0; I < 4; ++I) PaintBox(Strokes, C - 44 + I * 13, 106 - I * 7, 9, 10 + I * 7, 2, Bright);
		Words.Add({TEXT("5G"), C + 32, 82, 36, Bright, .5f, true});
		const auto Icon = [&](double Y, const FLinearColor& Colour) { PaintBox(Strokes, C - 46, Y, 92, 92, 22, Colour); return FVector2D(C, Y + 46); };
		FVector2D M = Icon(190, CarColour);  // map
		Strokes.Triangle(M + FVector2D(24, -26), M + FVector2D(-28, -2), M + FVector2D(-2, 4), Bright);
		Strokes.Triangle(M + FVector2D(24, -26), M + FVector2D(-2, 4), M + FVector2D(4, 30), Bright);
		M = Icon(314, Hex(0x35C759));  // telephone
		Strokes.Line(M + FVector2D(-18, -18), M + FVector2D(18, 18), 11, Bright);
		Strokes.Line(M + FVector2D(-24, -12), M + FVector2D(-12, -24), 15, Bright);
		Strokes.Line(M + FVector2D(12, 24), M + FVector2D(24, 12), 15, Bright);
		M = Icon(438, Hex(0xFA3C55));  // music
		Disc(Strokes, M + FVector2D(-14, 20), 10, Bright, 16);
		Disc(Strokes, M + FVector2D(18, 14), 10, Bright, 16);
		Strokes.Line(M + FVector2D(-7, 20), M + FVector2D(-7, -22), 6, Bright);
		Strokes.Line(M + FVector2D(25, 14), M + FVector2D(25, -28), 6, Bright);
		Strokes.Line(M + FVector2D(-8, -20), M + FVector2D(26, -26), 11, Bright);
		for (int32 I = 0; I < 9; ++I) PaintBox(Strokes, C - 34 + I % 3 * 25, Size.Y - 104 + I / 3 * 25, 18, 18, 5, Hex(0xD5DBE1));
	}

	FString Plain(const std::string& Text) { return FString(UTF8_TO_TCHAR(citybridge::plainText(Text).c_str())); }
	FVector2D To2D(const Pose& P) { return {P.x, P.y}; }
	double Half(const Edge& E) { return FMath::Max(3.0, E.width / 2); }
	/** Where a car on this road drives: the middle of a one-way road, the middle of the right half of any other. */
	double Track(const Edge& E) { return E.oneWay ? 0 : E.width / 4; }
	FString Fit(FString Text, float Height, float Most, bool bBold)
	{
		if (CityText::Width(Text, Height, bBold) <= Most) return Text;
		while (Text.Len() > 3 && CityText::Width(Text + TEXT("..."), Height, bBold) > Most) Text.LeftChopInline(1);
		return Text.TrimEnd() + TEXT("...");
	}
}

void FCityNavigation::Learn(const citybridge::DriveSession& Drive)
{
	const City& Map = Drive.sim()->city();
	const int32 Count = static_cast<int32>(Map.edges().size());
	if (Known != &Map || Slowness.Num() != Count) Slowness.Init(0.f, Count);
	Known = &Map;
	Roads.Reset();
	Lights.Reset();
	// Of a whole city only what the screen can show, and a little more.
	const Player& Learner = Drive.sim()->player();
	LearntAt = {Learner.x, Learner.y};
	City::Around Near;
	if (Map.whole()) Map.everything(Near);
	else Map.around(Learner.x, Learner.y, 950, Near);
	for (const int I : Near.edges)
	{
		const Edge& E = Map.edges()[static_cast<std::size_t>(I)];
		if (E.dir < 0) continue;
		FRoad& Road = Roads.AddDefaulted_GetRef();
		for (const Vec2& P : E.pts) Road.Points.Add({P.x, P.y});
		Road.Half = static_cast<float>(Half(E));
		Road.Class = E.way->cls;
		Road.Name = Plain(E.way->name);
	}
	Roads.StableSort([](const FRoad& A, const FRoad& B) { return A.Class < B.Class; });
	for (const Signal& Q : Map.signals())
	{
		const FVector2D At(Q.x, Q.y);
		if (Q.tram || (!Map.whole() && FVector2D::Distance(At, LearntAt) > 950)) continue;
		if (!Lights.ContainsByPredicate([&](const FPin& P) { return FVector2D::Distance(P.At, At) < 26; })) Lights.Add({At, 0});
	}
}

void FCityNavigation::ReadTraffic(const citybridge::DriveSession& Drive, float Passed)
{
	TArray<FVector2f> Seen;  // sum of speeds, number of cars
	Seen.SetNumZeroed(Slowness.Num());
	for (const ActorPtr& C : Drive.sim()->cars())
		if (C->edge && !C->edge->tram && Seen.IsValidIndex(C->edge->index)) Seen[C->edge->index] += FVector2f(static_cast<float>(FMath::Max(0.0, C->v)), 1.f);
	for (int32 I = 0; I < Slowness.Num(); ++I)
	{
		// Two or more vehicles make traffic. Below 1.5 m/s it stands, above 6 m/s it flows.
		const float Now = Seen[I].Y < 2 ? 0.f : 1.f - FMath::Clamp((Seen[I].X / Seen[I].Y - 1.5f) / 4.5f, 0.f, 1.f);
		Slowness[I] = FMath::FInterpTo(Slowness[I], Now, Passed, .35f);
	}
	Vans.Reset();
	for (const ActorPtr& O : Drive.sim()->obstacles()) Vans.Add({{O->x, O->y}, 1});
}

void FCityNavigation::ReadRoute(const citybridge::DriveSession& Drive)
{
	const Sim& S = *Drive.sim();
	const Player& P = S.player();
	Ahead.Reset();
	bTurn = bFinish = false;
	Remaining = Seconds = 0;
	if (!S.route() || !P.edge) return;
	const City::Route& R = *S.route();
	const FVector2D Goal(Drive.goal().x, Drive.goal().y);
	const Guide G = S.guide();
	Ahead.Add({Car, 0});
	for (std::size_t I = static_cast<std::size_t>(FMath::Max(0, S.routeIndex())); I < R.size(); ++I)
	{
		const Edge& E = *R[I];
		const double From = &E == P.edge ? FMath::Min(P.s + 4, E.len) : 0;
		const bool bLast = I + 1 == R.size();
		if (!S.city().whole() && !bLast && Remaining > 1500)  // too far off to be drawn
		{
			Remaining += E.len;
			Seconds += E.len / FMath::Min(E.limitKmh / 3.6, 9.0) + (E.signals.empty() ? 0 : 9);
			continue;
		}
		const double To = bLast ? FMath::Clamp(E.project(Goal.X, Goal.Y).s, From, E.len) : E.len;
		const float Slow = Slowness.IsValidIndex(E.index) ? Slowness[E.index] : 0.f;
		const int32 Steps = FMath::Max(1, FMath::CeilToInt32((To - From) / 9));
		for (int32 K = I == 0 || From > 0 ? 0 : 1; K <= Steps; ++K) Ahead.Add({To2D(E.at(FMath::Lerp(From, To, double(K) / Steps), Track(E))), Slow});
		Remaining += To - From;
		Seconds += (To - From) / FMath::Lerp(FMath::Min(E.limitKmh / 3.6, 9.0), 1.6, double(Slow)) + (E.signals.empty() ? 0 : 9);
		if (G.valid && !G.end && static_cast<int32>(I) == G.routeIndex) { TurnAt = Ahead.Last().At; bTurn = true; }
		if (bLast) { Finish = Ahead.Last().At; bFinish = true; }
	}
}

void FCityNavigation::ReadLanes(const citybridge::DriveSession& Drive)
{
	// The lanes of the road that ends at the next turn: which of them the route can use.
	Lanes.Reset();
	const Sim& S = *Drive.sim();
	const Guide G = S.guide();
	if (!G.valid || G.end || G.dist > 170 || !S.route()) return;
	const City::Route& R = *S.route();
	const std::size_t At = static_cast<std::size_t>(G.routeIndex);
	if (At + 1 >= R.size()) return;
	const Edge& E = *R[At];
	if (E.lanes < 2) return;
	const int32 Way = G.angle > 0 ? -1 : 1;
	const auto& Paint = *E.turns;
	const bool bPainted = static_cast<int32>(Paint.size()) == E.lanes && (S.city().whole() ? E.dir > 0 || E.oneWay : E.sureTurns);
	for (int32 L = E.lanes - 1; L >= 0; --L)
	{
		FLane Lane;
		// Follow the lane through the turn. It is no use if it ends on the way or runs into the half for oncoming traffic.
		int32 Now = L;
		double Run = 0;
		Lane.bGood = true;
		for (std::size_t I = At; I + 1 < R.size() && Run < 40; ++I)
		{
			const Edge& Next = *R[I + 1];
			if (!City::laneFits(*R[I], Now, Next)) { Lane.bGood = false; break; }
			Now = City::laneMap(*R[I], Now, Next);
			if (Next.oncomingLeft && Next.lanes > 1 && Now == Next.lanes - 1) { Lane.bGood = false; break; }
			Run += Next.len;
		}
		if (bPainted)
		{
			const std::string& Arrow = Paint[static_cast<std::size_t>(E.lanes - 1 - L)];
			const bool bLeft = Arrow.find("left") != std::string::npos, bRight = Arrow.find("right") != std::string::npos, bOn = Arrow.empty() || Arrow.find("through") != std::string::npos;
			Lane.bGood &= Way < 0 ? bLeft : bRight;
			Lane.Arrow = Way < 0 && bLeft ? -1 : Way > 0 && bRight ? 1 : bOn ? 0 : bLeft ? -1 : 1;
		}
		else Lane.Arrow = Lane.bGood ? Way : 0;
		Lanes.Add(Lane);
	}
	if (!Lanes.ContainsByPredicate([](const FLane& L) { return L.bGood; })) Lanes.Reset();  // better silent than wrong
}

void FCityNavigation::ReadWarning(const citybridge::DriveSession& Drive)
{
	Warning.Reset();
	double Best = 160;
	const auto Along = [&](const FVector2D& P, double Near) {
		double Run = 0;
		for (int32 I = 1; I < Ahead.Num() && Run < Best; ++I)
		{
			Run += FVector2D::Distance(Ahead[I - 1].At, Ahead[I].At);
			if (FVector2D::Distance(Ahead[I].At, P) < Near) return Run;
		}
		return 1e9;
	};
	const auto Offer = [&](double Metres, const TCHAR* Text) {
		if (Metres >= Best) return;
		Best = Metres;
		Warning = Text;
		WarningMetres = FMath::RoundToInt32(Metres / 10) * 10;
	};
	for (const FPin& Van : Vans) Offer(Along(Van.At, 7), TEXT("Vehicle stopped in the lane"));
	for (const Note& N : Drive.sim()->city().notes())
		if (N.top) Offer(Along({N.x, N.y}, N.radius), TEXT("Confusing lane markings"));
}

void FCityNavigation::Follow(const citybridge::DriveSession& Drive, float DeltaSeconds)
{
	if (!Drive.sim()) return;
	const Player& P = Drive.sim()->player();
	if (Known != &Drive.sim()->city()) { Learn(Drive); bStarted = false; }
	else if (!Known->whole() && FVector2D::Distance(LearntAt, {P.x, P.y}) > 200) Learn(Drive);
	Car = {P.x, P.y};
	Heading = P.h;
	const Guide G = Drive.sim()->guide();
	// Closer when slow or near a turn, wider when fast.
	const double Want = FMath::Clamp(8.2 - P.v * .22, 4.6, 8.2) + (G.valid && !G.end && G.dist < 70 ? 1.6 : 0);
	if (!bStarted) { View = Heading; Scale = Want; }
	View += FMath::UnwindRadians(Heading - View) * (1 - FMath::Exp(-DeltaSeconds * 3.2));
	Scale = FMath::FInterpTo(Scale, Want, double(DeltaSeconds), .9);
	SinceTraffic += DeltaSeconds;
	if (!bStarted || SinceTraffic > .5f)
	{
		ReadTraffic(Drive, bStarted ? SinceTraffic : 0.f);
		SinceTraffic = 0.f;
	}
	Choosing = Drive.choosing() ? FString::Printf(TEXT("choose '%s' %d of %d"), UTF8_TO_TCHAR(Drive.typed().c_str()), Drive.choice(), static_cast<int32>(Drive.choices().size())) : FString();
	ReadRoute(Drive);
	ReadLanes(Drive);
	ReadWarning(Drive);
	bStarted = true;
}

FString FCityNavigation::Fingerprint() const
{
	float Slow = 0;
	for (const FAhead& A : Ahead) Slow += FMath::RoundToFloat(A.Slow * 4);
	return FString::Printf(TEXT("%s %.1f %.1f %.2f %.2f %.1f %.0f %s %d"), *Choosing, Car.X, Car.Y, Heading, View, Scale, Slow, *Warning, WarningMetres);
}

void FCityNavigation::Draw(UCanvas& Canvas, CityText::FStrokes& Strokes, const FVector2D& Size, const citybridge::DriveSession& Drive, bool bNight) const
{
	const FTheme& T = Theme(bNight);
	const FEye Eye(Car, View, Scale, Size);
	PaintBox(Strokes, 0, 0, Size.X, Size.Y, 1, T.Ground);

	// ---- the map: the edges of all roads first, then their surfaces, so that junctions stay open
	for (const bool bEdge : {true, false})
		for (const FRoad& Road : Roads)
			for (int32 I = 1; I < Road.Points.Num(); ++I)
			{
				if (I == 1 && bEdge) Eye.Strip(Strokes, Road.Points[1], Road.Points[0], Road.Half + .9, T.Edge, true);
				else if (I == 1) Eye.Strip(Strokes, Road.Points[1], Road.Points[0], Road.Half, Road.Class >= 2 ? T.Main : T.Road, true);
				Eye.Strip(Strokes, Road.Points[I - 1], Road.Points[I], bEdge ? Road.Half + .9 : Road.Half, bEdge ? T.Edge : Road.Class >= 2 ? T.Main : T.Road, true);
			}
	for (const bool bEdge : {true, false})
		for (int32 I = 1; I < Ahead.Num(); ++I)
		{
			const float Slow = FMath::Max(Ahead[I].Slow, Ahead[I - 1].Slow * .999f);
			Eye.Strip(Strokes, Ahead[I - 1].At, Ahead[I].At, bEdge ? 3.3 : 2.5, bEdge ? RouteEdge : Slow > .75f ? StuckColour : Slow > .4f ? SlowColour : RouteColour, true);
		}

	// ---- street names, the largest roads first, never on top of one another
	Strokes.Draw(Canvas);
	TArray<FBox2D> Taken;
	TSet<FString> Named;
	const auto Free = [&](const FBox2D& B) {
		if (B.Min.X < DockWide + 10 || B.Max.X > Size.X - 10 || B.Min.Y < 24 || B.Max.Y > Size.Y - 170 || (B.Min.X < DockWide + 640 && B.Min.Y < 330)) return false;
		return !Taken.ContainsByPredicate([&](const FBox2D& O) { return O.Intersect(B); });
	};
	Taken.Add(FBox2D(Eye.Screen(Eye.Local(Car)) - FVector2D(90, 90), Eye.Screen(Eye.Local(Car)) + FVector2D(90, 90)));
	for (int32 I = Roads.Num() - 1; I >= 0 && Named.Num() < 7; --I)
	{
		const FRoad& Road = Roads[I];
		if (Road.Name.IsEmpty() || Named.Contains(Road.Name)) continue;
		const FVector2D L = Eye.Local((Road.Points[(Road.Points.Num() - 1) / 2] + Road.Points[Road.Points.Num() / 2]) / 2);
		if (!Eye.Sees(L)) continue;
		constexpr float Tall = 38;
		const float Wide = CityText::Width(Road.Name, Tall);
		const FVector2D At = Eye.Screen(L);
		const FBox2D Room(At - FVector2D(Wide / 2 + 8, Tall / 2 + 4), At + FVector2D(Wide / 2 + 8, Tall / 2 + 4));
		if (!Free(Room)) continue;
		Taken.Add(Room);
		Named.Add(Road.Name);
		for (const FVector2D& Off : {FVector2D(-2, 0), FVector2D(2, 0), FVector2D(0, -2), FVector2D(0, 2)})
			CityText::Draw(Canvas, Road.Name, At.X + Off.X, At.Y - Tall / 2 + Off.Y, Tall, T.Halo, .5f);
		CityText::Draw(Canvas, Road.Name, At.X, At.Y - Tall / 2, Tall, T.Label, .5f);
	}

	// ---- signs that stand upright on the map
	const auto Stand = [&](const FVector2D& Ground, double Margin) { const FVector2D L = Eye.Local(Ground); return Eye.Sees(L, Margin) ? TOptional<FVector2D>(Eye.Screen(L)) : TOptional<FVector2D>(); };
	for (const FPin& Light : Lights)
	{
		if (!Ahead.ContainsByPredicate([&](const FAhead& A) { return FVector2D::Distance(A.At, Light.At) < 16; })) continue;
		if (const TOptional<FVector2D> At = Stand(Light.At, 0))
		{
			PaintBox(Strokes, At->X - 14, At->Y - 62, 28, 62, 9, Hex(0x2A3038));
			Disc(Strokes, *At + FVector2D(0, -49), 7, Hex(0xF0483E), 14);
			Disc(Strokes, *At + FVector2D(0, -31), 7, Hex(0xFFC533), 14);
			Disc(Strokes, *At + FVector2D(0, -13), 7, Hex(0x3CCB6C), 14);
		}
	}
	for (const FPin& Van : Vans)
		if (const TOptional<FVector2D> At = Stand(Van.At, 0))
		{
			const FVector2D C = *At + FVector2D(0, -52);
			Strokes.Triangle(*At, C + FVector2D(-20, 22), C + FVector2D(20, 22), Bright);
			Disc(Strokes, C, 35, Bright);
			Disc(Strokes, C, 29, SlowColour);
			PaintBox(Strokes, C.X - 4, C.Y - 17, 8, 22, 3, Bright);
			Disc(Strokes, C + FVector2D(0, 13), 5, Bright, 12);
		}
	if (bFinish)
		if (const TOptional<FVector2D> At = Stand(Finish, 0))
		{
			Strokes.Line(*At, *At + FVector2D(0, -92), 7, Hex(0x2A3038));
			for (int32 I = 0; I < 12; ++I)
				PaintBox(Strokes, At->X + 3 + I % 4 * 16, At->Y - 92 + I / 4 * 15, 16, 15, 1, (I % 4 + I / 4) % 2 ? Hex(0x2A3038) : Bright);
		}

	// ---- the car: an arrowhead lying on the road
	{
		const FVector2D Fore(FMath::Cos(Heading), FMath::Sin(Heading)), Side(-Fore.Y, Fore.X);
		const double Unit = 62 / Eye.PixelsPerMetre(Eye.Local(Car));
		const auto Point = [&](double F, double L) { return Eye.Screen(Eye.Local(Car + Fore * F * Unit + Side * L * Unit)); };
		Disc(Strokes, Point(0, 0), 66, FLinearColor(CarColour.R, CarColour.G, CarColour.B, .22f), 36);
		Strokes.Triangle(Point(1.05, 0), Point(-.85, .82), Point(-.45, 0), Bright);
		Strokes.Triangle(Point(1.05, 0), Point(-.45, 0), Point(-.85, -.82), Bright);
		Strokes.Triangle(Point(.82, 0), Point(-.65, .62), Point(-.33, 0), CarColour);
		Strokes.Triangle(Point(.82, 0), Point(-.33, 0), Point(-.65, -.62), Hex(0x0D8FC6));
	}

	if (Drive.choosing()) { DrawChoices(Canvas, Strokes, Size, Drive, bNight); return; }

	// ---- the next turn, upper left
	const Guide G = Drive.sim()->guide();
	const double X = DockWide + 24;
	const bool bLanes = Lanes.Num() > 0;
	const auto Metres = [](double D) { return FString::Printf(TEXT("%d m"), FMath::RoundToInt32(D > 95 ? FMath::RoundToDouble(D / 50) * 50 : FMath::Max(0.0, FMath::RoundToDouble(D / 10) * 10))); };
	TArray<FWords> Words;  // written after the shapes they stand on
	if (G.valid)
	{
		const double Tall = bLanes ? 300 : 196;
		PaintBox(Strokes, X - 3, 21, 606, Tall + 6, 30, FLinearColor(0, 0, 0, .25f));
		PaintBox(Strokes, X, 24, 600, Tall, 28, Hex(0x20262E));
		if (G.end) { Disc(Strokes, {X + 92, 122}, 46, RouteColour, 36); Disc(Strokes, {X + 92, 122}, 17, Bright); }
		else TurnArrow(Strokes, {X + 92, 122}, 126, G.angle, Bright);
		Words.Add({G.end && G.dist < 25 ? FString(TEXT("Arriving")) : Metres(G.dist), X + 184, 40, 92, Bright, 0, true});
		const FString Onto = G.end ? FString(TEXT("Your destination")) : G.onto && !G.onto->name.empty() ? Plain(G.onto->name) : FString(TEXT("Keep going"));
		Words.Add({Fit(Onto, 50, 395, false), X + 186, 136, 50, Hex(0xC9D2DC), 0, false});
		if (bLanes)
		{
			Strokes.Line({X + 24, 222}, {X + 576, 222}, 3, Hex(0x3C4550));
			const double Step = FMath::Min(104.0, 552.0 / Lanes.Num());
			for (int32 I = 0; I < Lanes.Num(); ++I)
			{
				const FVector2D C(X + 300 + (I - (Lanes.Num() - 1) / 2.0) * Step, 274);
				if (Lanes[I].bGood) PaintBox(Strokes, C.X - Step / 2 + 7, 233, Step - 14, 82, 16, RouteColour);
				TurnArrow(Strokes, C, 60, Lanes[I].Arrow * -1.5, Lanes[I].bGood ? Bright : Hex(0x77828E));
			}
		}
	}

	// ---- a warning, upper right
	if (!Warning.IsEmpty())
	{
		const FString Far = FString::Printf(TEXT("%d m"), WarningMetres);
		const double W = 118 + FMath::Max(CityText::Width(Warning, 40, true), CityText::Width(Far, 40)) + 30, Y = Size.Y - 282, Start = Size.X - W - 24;
		PaintBox(Strokes, Start - 3, Y - 3, W + 6, 122, 26, FLinearColor(0, 0, 0, .22f));
		PaintBox(Strokes, Start, Y, W, 116, 24, T.Card);
		const FVector2D C(Start + 60, Y + 58);
		Disc(Strokes, C, 38, SlowColour);
		PaintBox(Strokes, C.X - 5, C.Y - 22, 10, 28, 4, Bright);
		Disc(Strokes, C + FVector2D(0, 17), 6, Bright, 12);
		Words.Add({Warning, Start + 116, Y + 12, 40, T.CardText, 0, true});
		Words.Add({Far, Start + 116, Y + 58, 40, T.CardQuiet, 0, false});
	}

	// ---- speed and limit, lower left
	{
		const double Speed = Drive.ego().speedKmh, Limit = Drive.limitKmh();
		const bool bOver = Speed > Limit + .5;
		const FVector2D C(X + 74, Size.Y - 216), Sign = C + FVector2D(70, -66);
		Disc(Strokes, C, 77, FLinearColor(0, 0, 0, .22f), 44);
		Disc(Strokes, C, 73, bOver ? StuckColour : T.Card, 44);
		Disc(Strokes, Sign, 42, Bright, 36);
		Disc(Strokes, Sign, 39, StuckColour, 36);
		Disc(Strokes, Sign, 30, Bright, 36);
		Words.Add({FString::FromInt(FMath::RoundToInt32(Speed)), C.X, C.Y - 48, 76, bOver ? Bright : T.CardText, .5f, true});
		Words.Add({TEXT("km/h"), C.X, C.Y + 18, 32, bOver ? Bright : T.CardQuiet, .5f, false});
		Words.Add({FString::FromInt(FMath::RoundToInt32(Limit)), Sign.X, Sign.Y - 23, 42, Hex(0x1C2126), .5f, true});
	}

	// ---- arrival, along the bottom, and the street we are on
	{
		const double Y = Size.Y - 116;
		PaintBox(Strokes, DockWide, Y, Size.X - DockWide, 116, 1, T.Card);
		const int32 Minutes = FMath::Max(1, FMath::CeilToInt32(Seconds / 60));
		const FDateTime There = FDateTime::Now() + FTimespan::FromSeconds(Seconds);
		const double Middle = DockWide + (Size.X - DockWide) / 2;
		if (bFinish)
		{
			Words.Add({There.ToString(TEXT("%H:%M")), Middle, Y + 6, 62, T.CardText, .5f, true});
			Words.Add({FString::Printf(TEXT("%d min   %.1f km"), Minutes, FMath::Max(.1, Remaining / 1000)), Middle, Y + 66, 38, T.CardQuiet, .5f, false});
		}
		const Player& P = Drive.sim()->player();
		if (P.edge && !P.edge->way->name.empty())
		{
			const FString Street = Fit(Plain(P.edge->way->name), 38, 560, true);
			const double W = CityText::Width(Street, 38, true) + 48, C = Eye.Centre.X;
			PaintBox(Strokes, C - W / 2, Y - 74, W, 56, 28, RouteColour);
			Words.Add({Street, C, Y - 68, 38, Bright, .5f, true});
		}
	}

	PhoneBar(Strokes, Words, Size);
	Strokes.Draw(Canvas);
	for (const FWords& W : Words) CityText::Draw(Canvas, W.Text, W.X, W.Y, W.Tall, W.Colour, W.Align, W.bBold);
}

void FCityNavigation::DrawChoices(UCanvas& Canvas, CityText::FStrokes& Strokes, const FVector2D& Size, const citybridge::DriveSession& Drive, bool bNight) const
{
	const FTheme& T = Theme(bNight);
	TArray<FWords> Words;
	const auto& All = Drive.choices();
	const int32 Count = static_cast<int32>(All.size());
	const double X = DockWide + 28, W = Size.X - X - 28, Top = 150, Bottom = Size.Y - 24;
	constexpr int32 Rows = 5;
	const double Row = (Bottom - Top) / Rows;
	PaintBox(Strokes, DockWide, 0, Size.X - DockWide, Size.Y, 1, T.Card);

	// the search field
	PaintBox(Strokes, X, 26, W, 96, 48, T.Ground);
	Strokes.Line({X + 78, 86}, {X + 94, 102}, 8, T.CardQuiet);
	Disc(Strokes, {X + 62, 70}, 25, T.CardQuiet);
	Disc(Strokes, {X + 62, 70}, 17, T.Ground);
	Words.Add({Drive.typed().empty() ? FString(TEXT("Where to?")) : Plain(Drive.typed()) + TEXT("_"), X + 122, 44, 56, T.CardText, 0, true});
	if (Count == 0) Words.Add({TEXT("No street with that name"), X + 128, Top + 40, 44, T.CardQuiet, 0, false});

	const int32 First = FMath::Clamp(Drive.choice() - 2, 0, FMath::Max(0, Count - Rows));
	for (int32 I = 0; I < Rows && First + I < Count; ++I)
	{
		const citybridge::Choice& C = All[static_cast<std::size_t>(First + I)];
		const bool bOn = First + I == Drive.choice();
		const double Y = Top + I * Row;
		if (bOn) PaintBox(Strokes, X, Y + 4, W, Row - 8, 26, RouteColour);
		else if (I > 0 && First + I - 1 != Drive.choice()) Strokes.Line({X + 128, Y}, {X + W - 20, Y}, 2, T.Ground);
		const FVector2D Mark(X + 66, Y + Row / 2);
		const FLinearColor Quiet = bOn ? Hex(0xDCD2FF) : T.CardQuiet, Loud = bOn ? Bright : T.CardText;
		Disc(Strokes, Mark, 38, bOn ? Bright : C.practice ? SlowColour : CarColour);
		const FLinearColor Sign = bOn ? RouteColour : Bright;
		if (C.practice) TurnArrow(Strokes, Mark, 42, -1.5, Sign);
		else
		{
			Disc(Strokes, Mark + FVector2D(0, -7), 14, Sign, 20);
			Strokes.Triangle(Mark + FVector2D(-13, -1), Mark + FVector2D(13, -1), Mark + FVector2D(0, 24), Sign);
			Disc(Strokes, Mark + FVector2D(0, -7), 6, bOn ? Bright : CarColour, 14);
		}
		const double Room = W - 128 - 210;
		Words.Add({Fit(Plain(C.name), 50, Room, true), X + 128, Y + Row / 2 - 54, 50, Loud, 0, true});
		Words.Add({Fit(Plain(C.detail), 36, Room, false), X + 128, Y + Row / 2 + 6, 36, Quiet, 0, false});
		if (C.metres > 0)
		{
			Words.Add({FString::Printf(TEXT("%d min"), FMath::Max(1, FMath::RoundToInt32(C.metres / 330))), X + W - 28, Y + Row / 2 - 48, 44, Loud, 1, true});
			Words.Add({FString::Printf(TEXT("%.1f km"), C.metres / 1000), X + W - 28, Y + Row / 2 + 6, 36, Quiet, 1, false});
		}
	}
	PhoneBar(Strokes, Words, Size);
	Strokes.Draw(Canvas);
	for (const FWords& Q : Words) CityText::Draw(Canvas, Q.Text, Q.X, Q.Y, Q.Tall, Q.Colour, Q.Align, Q.bBold);
}
