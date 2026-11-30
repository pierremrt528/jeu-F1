// Réglages détaillés de la voiture (écran de réglages du week-end) et leur effet sur la physique de AGPMCar.
#pragma once

#include "CoreMinimal.h"

/** Effet des réglages sur la physique (valeurs par défaut = voiture neutre ; les IA roulent avec ces valeurs). */
struct FGPMSetupFx
{
	float KdF = 1.f, KdR = 1.f;               // appui aéro à l'avant / à l'arrière
	float VTop = 1.f, Acc = 1.f;              // vitesse de pointe (traînée), accélération (couple aux roues selon les rapports)
	float Gear = 10.f;                        // rupteur du dernier rapport, en part de la vitesse de pointe de base (10 = jamais)
	float MuF = 1.f, MuR = 1.f;               // adhérence des pneus avant / arrière (carrossage, pression)
	float MechF = 1.f, MechR = 1.f;           // adhérence mécanique de l'essieu avant / arrière (suspension, barres antiroulis)
	float MuLong = 1.f;                       // adhérence au freinage et à l'accélération
	float Bias = 0.56f, BiasIdeal = 0.56f;    // part du freinage à l'avant, et la répartition idéale (selon l'appui)
	float BiasV = 0.f;                        // la répartition idéale avance quand on freine fort depuis haute vitesse
	float BrakeP = 1.f;                       // force de freinage (pression dans les étriers)
	float Diff = 0.5f;                        // blocage du différentiel : motricité contre sous-virage à la remise des gaz
	float Kerb = 1.f, Bump = 1.f;             // adhérence sur les vibreurs, effet des bosses
	float Stiff = 0.f;                        // raideur relative (−0,7 souple … 0,7 ferme) : une voiture ferme perd de l'adhérence sur les bosses
	float Ride = 99.f, Soft = 1.f;            // garde au sol (mm) et souplesse : la voiture talonne quand l'écrasement dépasse la garde
	float Wear = 1.f;                         // usure des pneus
	/** Talonnage : part d'adhérence gardée (1 = la voiture ne touche pas) à la vitesse Sp (m/s), avec la charge verticale Nz
	 * (compressions), la bosse du moment (|Bump| de 0 à 1) et l'état de la piste (Bumpy : 1 urbain bosselé … 0,35 lisse). */
	float Bottoming(float Sp, float Nz, float BumpAbs, float Bumpy) const
	{
		const float Sag = Soft * (5.f + 15.f * (Sp / 85.f) * (Sp / 85.f) * FMath::Max(0.6f, Nz) + 14.f * Bumpy * BumpAbs);
		return Sag > Ride ? 1.f - FMath::Min(0.3f, 0.025f * (Sag - Ride)) : 1.f;
	}
};

/** Réglages détaillés de la voiture du joueur (écran de réglages du week-end) : un cran de 0 à 10 par réglage. */
struct FGPMCarSetup
{
	enum EKey { FrontWing, RearWing, Gears, BrakeBias, BrakePress, Diff, Susp, Arb, Ride, Camber, Press, Num };
	int32 V[Num] = { 5, 5, 5, 4, 5, 5, 5, 5, 5, 5, 5 };
	FGPMSetupFx Fx() const;
	/** Nom, explication et valeur affichée (« 56 % avant », « −2,5° »…) du réglage K. */
	static const TCHAR* Name(int32 K);
	static const TCHAR* Help(int32 K);
	FString Value(int32 K) const;
	/** Libellés des deux bouts de la réglette (« Moins d'appui » / « Plus d'appui »). */
	static const TCHAR* LowLabel(int32 K);
	static const TCHAR* HighLabel(int32 K);
	uint32 Hash() const { uint32 H = 0; for (int32 k = 0; k < Num; ++k) H = H * 13u + uint32(V[k]); return H; }
	bool operator==(const FGPMCarSetup& O) const { for (int32 k = 0; k < Num; ++k) if (V[k] != O.V[k]) return false; return true; }
};
