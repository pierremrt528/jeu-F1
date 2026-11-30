// Fiche du circuit avant la course, façon retransmission télévisée : premier plan de l'intro (vue d'avion du circuit
// en fond), le tracé se dessine depuis la ligne de départ en trois couleurs de secteurs, les virages se numérotent au
// passage, les deux zones de dépassement (plus longues lignes droites) s'allument en vert ; à gauche, le nom du circuit
// et ses chiffres (longueur, tours, distance, virages, record de l'écurie). Numéros seulement, aucun nom de virage.
#include "GPMGameMode.h"
#include "GPMHUD.h"
#include "GrandPrixManager.h"
#include "GPMCar.h"
#include "GPMTypes.h"
#include "GPMSeason.h"
#include "Engine/GameInstance.h"

namespace GPMCard
{
	constexpr float CornerK = 1.f / 220.f;   // virage : rayon moyen < 220 m sur ±12 m
	constexpr float StraightK = 1.f / 500.f;  // ligne droite : rayon > 500 m
	const FLinearColor SecCol[3] = { FLinearColor(0.93f, 0.1f, 0.16f), FLinearColor(0.12f, 0.5f, 1.f), FLinearColor(1.f, 0.8f, 0.08f) };
	const FLinearColor ZoneCol(0.25f, 1.f, 0.45f);
}

void AGPMGameMode::BuildTrackCard(const FGPMTrackData* T)
{
	CardCorners.Reset();
	CardZones.Reset();
	CardRecord = 0.f;
	if (!T || T->Curvature.Num() < 50) return;
	const TArray<float>& C = T->Curvature;
	const int32 N = C.Num();
	const float Ds = T->Length / FMath::Max(1, N);
	auto Wrap = [N](int32 i) { return ((i % N) + N) % N; };
	// courbure lissée sur ±6 points
	TArray<float> Sm; Sm.SetNumZeroed(N);
	for (int32 i = 0; i < N; ++i) { float S = 0.f; for (int32 k = -6; k <= 6; ++k) S += C[Wrap(i + k)]; Sm[i] = S / 13.f; }
	// tronçons tournants d'un même côté ; deux tronçons du même côté à moins de 30 m = un seul virage (double corde)
	struct FSeg { int32 B, E, Sg; float Ang; };
	TArray<FSeg> Segs;
	int32 Start = 0;
	while (Start < N && FMath::Abs(Sm[Start]) > GPMCard::CornerK) ++Start;
	if (Start >= N) return;
	for (int32 k = 0; k <= N; ++k)
	{
		const int32 i = (Start + k) % N;
		const bool bOn = k < N && FMath::Abs(Sm[i]) > GPMCard::CornerK;
		const int32 Sg = Sm[i] > 0.f ? 1 : -1;
		if (bOn && Segs.Num() && Segs.Last().Sg == Sg && Segs.Last().E == Wrap(i - 1)) { Segs.Last().E = i; Segs.Last().Ang += C[i] * Ds; }
		else if (bOn) Segs.Add({ i, i, Sg, C[i] * Ds });
	}
	TArray<FSeg> Merged;
	for (const FSeg& S : Segs)
	{
		if (Merged.Num() && Merged.Last().Sg == S.Sg && Wrap(S.B - Merged.Last().E) * Ds < 30.f) { Merged.Last().E = S.E; Merged.Last().Ang += S.Ang; }
		else Merged.Add(S);
	}
	if (Merged.Num() > 1 && Merged[0].Sg == Merged.Last().Sg && Wrap(Merged[0].B - Merged.Last().E) * Ds < 30.f)
	{
		Merged.Last().E = Merged[0].E; Merged.Last().Ang += Merged[0].Ang; Merged.RemoveAt(0);
	}
	for (const FSeg& S : Merged)
	{
		if (FMath::Abs(FMath::RadiansToDegrees(S.Ang)) < 18.f) continue;   // simple courbe rapide : pas un virage
		int32 Apex = S.B;
		for (int32 k = 0, Len = Wrap(S.E - S.B); k <= Len; ++k) if (FMath::Abs(Sm[Wrap(S.B + k)]) > FMath::Abs(Sm[Apex])) Apex = Wrap(S.B + k);
		CardCorners.Add(Apex);
	}
	CardCorners.Sort();
	// zones de dépassement : les deux plus longues lignes droites (au moins 150 m)
	TArray<FIntPoint> Runs;
	Start = 0;
	while (Start < N && FMath::Abs(C[Start]) < GPMCard::StraightK) ++Start;
	int32 B = -1;
	for (int32 k = 0; k <= N && Start < N; ++k)
	{
		const int32 i = (Start + k) % N;
		if (k < N && FMath::Abs(C[i]) < GPMCard::StraightK) { if (B < 0) B = i; }
		else if (B >= 0) { Runs.Add(FIntPoint(B, Wrap(i - 1))); B = -1; }
	}
	auto RunLen = [&](const FIntPoint& R) { return (Wrap(R.Y - R.X) + 1) * Ds; };
	Runs.Sort([&](const FIntPoint& A, const FIntPoint& Bb) { return RunLen(A) > RunLen(Bb); });
	for (int32 k = 0; k < FMath::Min(2, Runs.Num()); ++k) if (RunLen(Runs[k]) >= 150.f) CardZones.Add(Runs[k]);
	// record de l'écurie sur ce circuit (tours joués en course)
	if (UGPMSeasonSubsystem* Season = GetGameInstance()->GetSubsystem<UGPMSeasonSubsystem>())
		if (const UGPMSaveGame* G = Season->State())
			if (const float* Rec = G->LapRec.Find(T->Name)) CardRecord = *Rec;
	UE_LOG(LogGPM, Log, TEXT("Fiche du circuit : %d virages, %d zones de dépassement"), CardCorners.Num(), CardZones.Num());
}

void AGPMHUD::DrawTrackCard(AGPMGameMode* GM, float W, float H)
{
	const AGPMCar* PCar = GM ? GM->PlayerCar() : nullptr;
	const FGPMTrackData* T = PCar ? PCar->GetTrack() : nullptr;
	if (!T || T->WX.Num() < 50) return;
	const float S = Scale, Tm = GM->CineT, Len = AGPMGameMode::IntroCardLen;
	const float A = FMath::Clamp(Tm * 3.f, 0.f, 1.f) * (1.f - FMath::Clamp((Tm - (Len - 0.45f)) / 0.45f, 0.f, 1.f));
	if (A <= 0.f) return;
	const int32 N = T->WX.Num();
	// voile sombre sur la vue d'avion, plus dense à gauche sous les textes
	DrawRect(FLinearColor(0.01f, 0.015f, 0.03f, 0.62f * A), 0, 0, W, H);
	Paint(2, 0, 0, W * 0.5f, H, FLinearColor(0.f, 0.f, 0.f, 0.45f * A));

	// ---------- carte : orientation qui remplit le mieux la zone, tracé qui se dessine depuis la ligne de départ ----------
	const float MX0 = W * 0.4f, MX1 = W - 40.f * S, MY0 = 70.f * S, MY1 = H - 70.f * S;
	const float BoxW = MX1 - MX0, BoxH = MY1 - MY0;
	float BestK = 0.f, BestA = 0.f, BMinX = 0.f, BMinY = 0.f, BW = 1.f, BH = 1.f;
	for (int32 a = 0; a < 18; ++a)
	{
		const float Ang = PI * a / 18.f, Ca = FMath::Cos(Ang), Sa = FMath::Sin(Ang);
		float X0 = 1e9f, X1 = -1e9f, Y0 = 1e9f, Y1 = -1e9f;
		for (int32 i = 0; i < N; i += 6)
		{
			const float X = T->WX[i] * Ca - T->WZ[i] * Sa, Y = T->WX[i] * Sa + T->WZ[i] * Ca;
			X0 = FMath::Min(X0, X); X1 = FMath::Max(X1, X); Y0 = FMath::Min(Y0, Y); Y1 = FMath::Max(Y1, Y);
		}
		const float K = FMath::Min(BoxW / FMath::Max(1.f, X1 - X0), BoxH / FMath::Max(1.f, Y1 - Y0));
		if (K > BestK * 1.04f) { BestK = K; BestA = Ang; BMinX = X0; BMinY = Y0; BW = X1 - X0; BH = Y1 - Y0; }
	}
	const float Ca = FMath::Cos(BestA), Sa = FMath::Sin(BestA);
	const float OffX = MX0 + (BoxW - BW * BestK) * 0.5f, OffY = MY0 + (BoxH - BH * BestK) * 0.5f;
	auto P = [&](int32 i) { const int32 j = ((i % N) + N) % N; return FVector2D(OffX + (T->WX[j] * Ca - T->WZ[j] * Sa - BMinX) * BestK, OffY + (T->WX[j] * Sa + T->WZ[j] * Ca - BMinY) * BestK); };
	const float Prog = FMath::Clamp((Tm - 0.35f) / 2.6f, 0.f, 1.f);
	const int32 Drawn = FMath::FloorToInt(Prog * N), Step = 3;
	auto Sec = [N](int32 i) { return FMath::Clamp(i * 3 / N, 0, 2); };
	for (int32 i = 0; i < Drawn; i += Step)
	{
		const FVector2D P0 = P(i), P1 = P(FMath::Min(i + Step, Drawn));
		DrawLine(P0.X, P0.Y, P1.X, P1.Y, FLinearColor(0.f, 0.f, 0.f, 0.85f * A), 11.f * S);
	}
	for (int32 i = 0; i < Drawn; i += Step)
	{
		const FVector2D P0 = P(i), P1 = P(FMath::Min(i + Step, Drawn));
		const FLinearColor Cc = GPMCard::SecCol[Sec(i)];
		DrawLine(P0.X, P0.Y, P1.X, P1.Y, FLinearColor(Cc.R, Cc.G, Cc.B, A), 5.f * S);
	}
	// zones de dépassement : trait vert clair par-dessus, une fois le tour dessiné
	const float ZA = A * FMath::Clamp((Tm - 3.1f) / 0.4f, 0.f, 1.f);
	if (ZA > 0.f)
		for (int32 z = 0; z < GM->CardZones.Num(); ++z)
		{
			const FIntPoint R = GM->CardZones[z];
			const int32 L = ((R.Y - R.X) % N + N) % N;
			for (int32 k = 0; k < L; k += Step)
			{
				const FVector2D P0 = P(R.X + k), P1 = P(R.X + FMath::Min(k + Step, L));
				DrawLine(P0.X, P0.Y, P1.X, P1.Y, FLinearColor(GPMCard::ZoneCol.R, GPMCard::ZoneCol.G, GPMCard::ZoneCol.B, ZA), 2.5f * S);
			}
			const FVector2D Mz = P(R.X + L / 2);
			Paint(6, Mz.X + 8.f * S, Mz.Y - 9.f * S, 30.f * S, 17.f * S, FLinearColor(0.02f, 0.12f, 0.05f, 0.9f * ZA));
			Ink(FString::Printf(TEXT("Z%d"), z + 1), Mz.X + 23.f * S, Mz.Y - 7.5f * S, 1, 7.f, FLinearColor(GPMCard::ZoneCol.R, GPMCard::ZoneCol.G, GPMCard::ZoneCol.B, ZA), 0.5f);
		}
	// tête du tracé : point blanc qui avance
	if (Prog < 1.f && Drawn > 0)
	{
		const FVector2D Hd = P(Drawn);
		Paint(3, Hd.X - 14.f * S, Hd.Y - 14.f * S, 28.f * S, 28.f * S, FLinearColor(1.f, 1.f, 1.f, 0.5f * A));
		Paint(4, Hd.X - 5.f * S, Hd.Y - 5.f * S, 10.f * S, 10.f * S, FLinearColor(1.f, 1.f, 1.f, A));
	}
	// ligne de départ : damier en travers de la piste, flèche du sens de la course
	{
		const FVector2D P0 = P(0), Dir = (P(6) - P(0)).GetSafeNormal(), Nn(-Dir.Y, Dir.X);
		for (int32 r = 0; r < 2; ++r)
			for (int32 c = -2; c < 2; ++c)
			{
				const FVector2D Q = P0 + Nn * ((c + 0.5f) * 4.f * S) + Dir * ((r - 0.5f) * 4.f * S);
				DrawRect((r + c) % 2 ? FLinearColor(0.f, 0.f, 0.f, A) : FLinearColor(1.f, 1.f, 1.f, A), Q.X - 2.f * S, Q.Y - 2.f * S, 4.f * S, 4.f * S);
			}
		const FVector2D Tip = P0 + Nn * 22.f * S + Dir * 16.f * S, Tail = P0 + Nn * 22.f * S - Dir * 4.f * S;
		DrawLine(Tail.X, Tail.Y, Tip.X, Tip.Y, FLinearColor(1.f, 1.f, 1.f, 0.9f * A), 2.f * S);
		const FVector2D W1 = Tip - Dir * 6.f * S + Nn * 4.f * S, W2 = Tip - Dir * 6.f * S - Nn * 4.f * S;
		DrawLine(W1.X, W1.Y, Tip.X, Tip.Y, FLinearColor(1.f, 1.f, 1.f, 0.9f * A), 2.f * S);
		DrawLine(W2.X, W2.Y, Tip.X, Tip.Y, FLinearColor(1.f, 1.f, 1.f, 0.9f * A), 2.f * S);
	}
	// numéros des virages, à l'extérieur de la courbe, au passage du tracé
	for (int32 c = 0; c < GM->CardCorners.Num(); ++c)
	{
		const int32 Ix = GM->CardCorners[c];
		if (Ix > Drawn && Prog < 1.f) continue;
		const float CA = A * FMath::Clamp((Prog * N - Ix) / (N * 0.04f) + (Prog >= 1.f ? 1.f : 0.f), 0.f, 1.f);
		const FVector2D Ap = P(Ix), Mid = (P(Ix - 10) + P(Ix + 10)) * 0.5f;
		FVector2D Out = Ap - Mid;
		if (Out.SizeSquared() < 1.f) Out = FVector2D(0.f, -1.f);
		const FVector2D Lb = Ap + Out.GetSafeNormal() * 17.f * S;
		const float R = 8.5f * S;
		Paint(4, Lb.X - R - 1.5f * S, Lb.Y - R - 1.5f * S, 2.f * R + 3.f * S, 2.f * R + 3.f * S, FLinearColor(1.f, 1.f, 1.f, 0.85f * CA));
		Paint(4, Lb.X - R, Lb.Y - R, 2.f * R, 2.f * R, FLinearColor(0.03f, 0.04f, 0.07f, CA));
		const FString TurnTxt = FString::FromInt(c + 1);
		const FVector2D Sz = InkSize(TurnTxt, 4, 7.5f);
		Ink(TurnTxt, Lb.X - Sz.X * 0.5f, Lb.Y - Sz.Y * 0.5f, 4, 7.5f, FLinearColor(1.f, 1.f, 1.f, CA));
	}

	// ---------- textes : manche, nom, type, chiffres du circuit, légende ----------
	const float X = 44.f * S;
	float Y = 64.f * S;
	auto Row = [&](float At) { return A * FMath::Clamp((Tm - At) * 4.f, 0.f, 1.f); };
	const float A0 = Row(0.15f);
	Ink(GPMUp(GM->CineSub), X, Y, 2, 7.5f, FLinearColor(HudAcc.R, HudAcc.G, HudAcc.B, A0));
	Y += 18.f * S;
	Ink(GPMUp(GM->CineTitle), X - (1.f - A0) * 30.f * S, Y, 0, 19.f, FLinearColor(1.f, 1.f, 1.f, A0));
	Y += 40.f * S;
	if (!T->Type.IsEmpty()) { Ink(T->Type, X, Y, 3, 8.f, FLinearColor(0.75f, 0.8f, 0.88f, A0)); Y += 22.f * S; }
	DrawRect(FLinearColor(HudAcc.R, HudAcc.G, HudAcc.B, A0), X, Y, 56.f * S, 3.f * S);
	Y += 18.f * S;
	const float Km = T->Length / 1000.f;
	auto Num = [](float V, int32 Dec) { return FString::Printf(Dec == 3 ? TEXT("%.3f") : TEXT("%.1f"), V).Replace(TEXT("."), TEXT(",")); };
	const FString Rec = GM->CardRecord > 1.f ? FString::Printf(TEXT("%d:%06.3f"), int32(GM->CardRecord) / 60, FMath::Fmod(GM->CardRecord, 60.f)) : FString(TEXT("—"));
	const TCHAR* StatLabel[5] = { TEXT("LONGUEUR DU CIRCUIT"), TEXT("NOMBRE DE TOURS"), TEXT("DISTANCE DE COURSE"), TEXT("VIRAGES"), TEXT("RECORD DE L'ÉCURIE") };
	const FString StatValue[5] = { Num(Km, 3) + TEXT(" km"), FString::FromInt(GM->TotalLaps), Num(Km * GM->TotalLaps, 1) + TEXT(" km"),
		FString::FromInt(GM->CardCorners.Num()), Rec };
	for (int32 k = 0; k < 5; ++k)
	{
		const float Ra = Row(0.45f + k * 0.16f);
		const float Dx = (1.f - Ra) * 24.f * S;
		DrawRect(FLinearColor(1.f, 1.f, 1.f, 0.07f * Ra), X + Dx, Y, W * 0.3f, 1.f * S);
		Ink(StatLabel[k], X + Dx, Y + 7.f * S, 2, 6.5f, FLinearColor(0.62f, 0.67f, 0.76f, Ra));
		Ink(StatValue[k], X + Dx, Y + 19.f * S, 4, 13.f, FLinearColor(1.f, 1.f, 1.f, Ra));
		Y += 50.f * S;
	}
	// légende : secteurs et zones de dépassement
	Y += 6.f * S;
	const float La = Row(1.4f);
	const TCHAR* Leg[4] = { TEXT("SECTEUR 1"), TEXT("SECTEUR 2"), TEXT("SECTEUR 3"), TEXT("DÉPASSEMENT") };
	float Lx = X;
	for (int32 k = 0; k < 4; ++k)
	{
		const FLinearColor Lc = k < 3 ? GPMCard::SecCol[k] : GPMCard::ZoneCol;
		DrawRect(FLinearColor(Lc.R, Lc.G, Lc.B, La), Lx, Y + 4.f * S, 14.f * S, 4.f * S);
		Ink(Leg[k], Lx + 19.f * S, Y, 2, 5.5f, FLinearColor(0.8f, 0.84f, 0.9f, La));
		Lx += 19.f * S + InkSize(Leg[k], 2, 5.5f).X + 16.f * S;
	}
}
