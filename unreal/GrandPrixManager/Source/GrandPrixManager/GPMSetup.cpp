// Réglages détaillés de la voiture (ailerons, boîte, freins, différentiel, suspension, antiroulis, hauteur, carrossage,
// pression des pneus) : effet sur la physique de AGPMCar, tour simulé, conseil de l'ingénieur, réglages de base.
// Aussi les options des pilotes IA (agressivité, erreurs), gardées dans GameUserSettings.ini.
#include "GPMSetup.h"
#include "GPMGameMode.h"
#include "GPMCar.h"
#include "Misc/ConfigCacheIni.h"

// ---------- réglages → physique ----------

FGPMSetupFx FGPMCarSetup::Fx() const
{
	auto U = [this](int32 K) { return (FMath::Clamp(V[K], 0, 10) - 5) / 5.f; };   // −1 … 0 (neutre) … 1
	const float Uf = U(FrontWing), Ur = U(RearWing), Ud = U(Diff), Us = U(Susp), Ua = U(Arb), Uh = U(Ride), Uc = U(Camber), Up = U(Press);
	FGPMSetupFx F;
	// ailerons : l'appui gagné s'essouffle vers les grands angles, pas la traînée (l'aileron arrière freine deux fois plus) ;
	// suspension ferme et voiture basse : le fond plat travaille mieux
	const float Platform = (1.f + 0.06f * Us - 0.03f * Us * Us) * (1.f - 0.08f * Uh);
	F.KdF = (1.f + 0.12f * (Uf - 0.43f * Uf * Uf)) * Platform;
	F.KdR = (1.f + 0.12f * (Ur - 0.43f * Ur * Ur)) * Platform;
	F.VTop = (1.f - 0.025f * Uf - 0.05f * Ur) * (1.f + 0.004f * Up);
	// boîte : le rupteur du dernier rapport arrive à 82 % (rapports courts) … 110 % (longs) de la vitesse de pointe de base ;
	// des rapports courts mettent plus de couple aux roues
	F.Gear = 0.82f + 0.028f * FMath::Clamp(V[Gears], 0, 10);
	F.Acc = FMath::Sqrt(0.96f / F.Gear);
	// adhérence mécanique : meilleure avec une suspension souple ; la voiture de base manque un peu d'avant à basse vitesse,
	// les barres antiroulis déplacent l'adhérence d'un essieu à l'autre
	const float Soft = 1.f - 0.03f * Us - 0.015f * Us * Us;
	F.MechF = Soft * (0.985f - 0.04f * Ua);
	F.MechR = Soft * (1.015f + 0.04f * Ua);
	// pneus : carrossage (meilleur vers les 3/4 du réglage) et pression basse (meilleure un peu sous la moyenne) en virage
	const float Lat = (1.f + 0.03f * Uc - 0.015f * Uc * Uc) * (1.f - 0.015f * Up - 0.012f * Up * Up);
	F.MuF = F.MuR = Lat;
	F.MuLong = (1.f - 0.045f * Uc) * (1.f - 0.012f * Up);
	F.Bias = 0.52f + 0.01f * FMath::Clamp(V[BrakeBias], 0, 10);
	F.BiasIdeal = 0.56f + 0.25f * (F.KdF - F.KdR) / (F.KdF + F.KdR) + 0.2f * (F.MechF - F.MechR) / (F.MechF + F.MechR);
	F.BiasV = 0.2f;
	F.BrakeP = 0.8f + 0.04f * FMath::Clamp(V[BrakePress], 0, 10);
	F.Diff = 0.5f + 0.45f * Ud;
	F.Kerb = 1.f - 0.05f * (Us + 1.f) - 0.04f * FMath::Max(0.f, -Uh);
	F.Bump = 1.f + 0.7f * Us;
	F.Stiff = 0.7f * Us;
	F.Ride = 20.f + 3.f * FMath::Clamp(V[Ride], 0, 10);
	F.Soft = 1.f - 0.3f * Us;
	F.Wear = (1.f + 0.15f * Uc) * (1.f - 0.18f * Up);
	return F;
}

const TCHAR* FGPMCarSetup::Name(int32 K)
{
	static const TCHAR* const Nm[Num] = { TEXT("Aileron avant"), TEXT("Aileron arrière"), TEXT("Rapports de boîte"), TEXT("Répartition de freinage"),
		TEXT("Pression de freinage"), TEXT("Différentiel"), TEXT("Suspension"), TEXT("Barres antiroulis"), TEXT("Hauteur de caisse"),
		TEXT("Carrossage"), TEXT("Pression des pneus") };
	return Nm[FMath::Clamp(K, 0, Num - 1)];
}

const TCHAR* FGPMCarSetup::Help(int32 K)
{
	static const TCHAR* const Hl[Num] = {
		TEXT("Plus d'appui à l'avant : la voiture tourne et freine mieux. Trop d'avant par rapport à l'arrière : elle survire et devient piégeuse."),
		TEXT("Plus d'appui à l'arrière : voiture stable et meilleure motricité, mais nettement plus lente en ligne droite. Vers les grands angles, l'appui gagné diminue."),
		TEXT("Courts : plus d'accélération, mais le moteur bute sur le rupteur en bout de ligne droite. Longs : plus de vitesse de pointe, relances plus molles. L'idéal : le rupteur juste au bout de la plus longue ligne droite."),
		TEXT("Vers l'avant : freinage stable, mais la voiture tourne moins bien. Vers l'arrière : elle pivote mieux, mais l'arrière peut se dérober. Les gros freinages depuis haute vitesse demandent plus d'avant."),
		TEXT("Plus de pression : on freine plus fort depuis haute vitesse, mais les roues bloquent dans les freinages lents (surtout sans ABS)."),
		TEXT("Bloqué : meilleure motricité en sortie des virages lents, mais la voiture pousse tout droit dans les virages rapides pris en accélérant."),
		TEXT("Ferme : l'aéro travaille mieux dans les virages rapides et la voiture peut rouler plus bas. Souple : plus d'adhérence dans les virages lents, sur les bosses et les vibreurs."),
		TEXT("Avant plus ferme : moins d'adhérence à l'avant (sous-virage), plus à l'arrière (motricité). Arrière plus ferme : l'inverse. La voiture de base manque un peu d'avant dans les virages lents."),
		TEXT("Basse : plus d'appui, mais la voiture talonne (adhérence perdue, rebonds en ligne droite) à haute vitesse, dans les compressions et sur les bosses des circuits urbains, surtout avec une suspension souple."),
		TEXT("Plus de carrossage : plus d'adhérence en virage, moins au freinage et à l'accélération, et les pneus s'usent plus vite."),
		TEXT("Basse : plus d'adhérence, mais les pneus s'usent plus vite. Haute : moins d'usure et un peu plus de vitesse de pointe.") };
	return Hl[FMath::Clamp(K, 0, Num - 1)];
}

const TCHAR* FGPMCarSetup::LowLabel(int32 K)
{
	static const TCHAR* const L[Num] = { TEXT("Moins d'appui"), TEXT("Moins d'appui"), TEXT("Courts"), TEXT("Arrière"), TEXT("Douce"), TEXT("Ouvert"),
		TEXT("Souple"), TEXT("Arrière ferme"), TEXT("Basse"), TEXT("Faible"), TEXT("Basse") };
	return L[FMath::Clamp(K, 0, Num - 1)];
}

const TCHAR* FGPMCarSetup::HighLabel(int32 K)
{
	static const TCHAR* const H[Num] = { TEXT("Plus d'appui"), TEXT("Plus d'appui"), TEXT("Longs"), TEXT("Avant"), TEXT("Forte"), TEXT("Bloqué"),
		TEXT("Ferme"), TEXT("Avant ferme"), TEXT("Haute"), TEXT("Fort"), TEXT("Haute") };
	return H[FMath::Clamp(K, 0, Num - 1)];
}

FString FGPMCarSetup::Value(int32 K) const
{
	const int32 X = FMath::Clamp(V[FMath::Clamp(K, 0, Num - 1)], 0, 10);
	switch (K)
	{
	case FrontWing: case RearWing: return FString::Printf(TEXT("%d°"), 4 + 2 * X);
	case BrakeBias: return FString::Printf(TEXT("%d %% av."), 52 + X);
	case BrakePress: return FString::Printf(TEXT("%d %%"), 80 + 4 * X);
	case Diff: return FString::Printf(TEXT("%d %%"), 10 + 8 * X);
	case Ride: return FString::Printf(TEXT("%d mm"), 20 + 3 * X);
	case Camber: return FString::Printf(TEXT("-%.1f°"), 1.5f + 0.2f * X).Replace(TEXT("."), TEXT(","));
	case Press: return FString::Printf(TEXT("%.1f psi"), 20.5f + 0.4f * X).Replace(TEXT("."), TEXT(","));
	default: return FString::Printf(TEXT("%d / 10"), X);
	}
}

// ---------- réglages du week-end ----------

const AGPMGameMode::FSetup AGPMGameMode::Setups[5] = {
	{ TEXT("Appui maxi"), TEXT("Rapide dans les virages, lent en ligne droite, rapports courts."), 10, 9, 0 },
	{ TEXT("Appui élevé"), TEXT("Plus d'adhérence en courbe, un peu moins de vitesse de pointe."), 8, 7, 2 },
	{ TEXT("Équilibré"), TEXT("Le compromis de base."), 6, 5, 5 },
	{ TEXT("Vitesse élevée"), TEXT("Moins d'appui, plus rapide en ligne droite, rapports plus longs."), 4, 3, 6 },
	{ TEXT("Vitesse maxi"), TEXT("Très rapide en ligne droite, délicat dans les virages, rapports longs."), 2, 1, 8 },
};

// données du circuit pour le tour simulé, calculées une fois : courbure maxi à ±6 m, bosses, courbure verticale
void AGPMGameMode::PrepSetupTrack(const FGPMTrackData* T) const
{
	const int32 N = T->Curvature.Num();
	if (SetupPrep == T && SetupCv.Num() == N) return;
	SetupPrep = T;
	SetupCv.SetNumUninitialized(N); SetupBp.SetNumUninitialized(N); SetupVc.SetNumUninitialized(N);
	for (int32 i = 0; i < N; ++i)
	{
		float Cv = 0.f;
		for (int32 j = -3; j <= 3; ++j) Cv = FMath::Max(Cv, FMath::Abs(T->Curvature[(i + j + N) % N]));
		SetupCv[i] = Cv;
		SetupBp[i] = FMath::Abs(AGPMCar::BumpAt(i));
		SetupVc[i] = (T->WY[(i - 6 + N) % N] - 2.f * T->WY[i] + T->WY[(i + 6) % N]) / 144.f;
	}
}

// tour simulé : vitesse en virage de l'essieu le plus faible (un peu de sous-virage se dose, le survirage coûte), talonnage,
// freinages limités par la force des freins et l'adhérence, accélérations limitées par la motricité et le rupteur (avec une
// marge pour l'aspiration). Même modèle que la physique de AGPMCar ; réglé sur les 23 circuits (unreal/tools/reglages).
float AGPMGameMode::SetupLap(const FGPMCarSetup& S) const
{
	const FGPMTrackData* T = CurTrack();
	if (!T || !Car) return 90.f;
	const int32 N = T->Curvature.Num();
	if (N < 10 || T->WY.Num() != N) return 90.f;
	PrepSetupTrack(T);
	const FGPMSetupFx F = S.Fx();
	const float G = 9.81f, Mu = AGPMCar::Mu * 0.94f * Car->UpMu, Kd = AGPMCar::Kd * Car->UpKd, Bumpy = T->Bumpy;
	const float VBase = AGPMCar::VTop * Car->Perf * Car->UpVTop;
	const float Vt = VBase * F.VTop, Vg = VBase * F.Gear / 1.03f;
	const float MuF0 = Mu * F.MuF, MuR = Mu * F.MuR;
	auto NzAt = [this, G](int32 i, float Sp) { return FMath::Clamp(1.f + Sp * Sp * SetupVc[i] / G, 0.45f, 1.6f); };
	auto Corner = [G](float Cv, float MuA, float Mech, float KdA) { const float Den = Cv - MuA * KdA; return Den > 0.f ? FMath::Sqrt(MuA * G * Mech / Den) : 1e9f; };
	TArray<float> V;
	V.SetNumUninitialized(N);
	for (int32 i = 0; i < N; ++i)
	{
		const float Cv = SetupCv[i], BumpAbs = SetupBp[i];
		// différentiel bloqué : la voiture pousse dans les virages moyens et rapides pris en accélérant
		const float MuF = MuF0 * (1.f - 0.04f * (F.Diff - 0.5f) * FMath::Clamp((1.f / FMath::Max(Cv, 1e-4f) - 60.f) / 100.f, 0.f, 1.f));
		const float KerbBump = (Cv > 1.f / 220.f ? 1.f - 0.3f * (1.f - F.Kerb) : 1.f) * (1.f - 0.04f * F.Stiff * BumpAbs * Bumpy);
		float Sp = 0.f, Bt = 1.f;
		for (int32 It = 0; It < 2; ++It)
		{
			const float VF = Corner(Cv, MuF * KerbBump * Bt, F.MechF, Kd * F.KdF), VR = Corner(Cv, MuR * KerbBump * Bt, F.MechR, Kd * F.KdR);
			Sp = FMath::Min(Vt, VR <= VF ? VR * (1.f - FMath::Min(0.1f, VF / VR - 1.f)) : 0.7f * VF + 0.3f * FMath::Min(VR, 1.2f * VF));
			Bt = F.Bottoming(Sp, NzAt(i, Sp), BumpAbs, Bumpy);
			if (Bt >= 1.f) break;
		}
		V[i] = Sp;
	}
	// répartition de freinage : l'idéale avance quand on freine depuis haute vitesse
	float BiasSum = 0.f, BiasW = 0.f;
	for (int32 Pass = 0; Pass < 2; ++Pass)
		for (int32 i = N - 1; i >= 0; --i)
		{
			const float Vn = V[(i + 1) % N];
			const float Force = 0.8f * (AGPMCar::Brake0 + AGPMCar::BrakeK * Vn * Vn) * Car->UpBrake * F.BrakeP;
			const float BiasD = F.Bias - F.BiasIdeal - F.BiasV * (Vn / 80.f - 0.5f), BiasK = 1.f - (BiasD > 0.f ? 1.6f * BiasD : -1.f * BiasD);
			const float Cap = 0.8f * 1.1f * MuF0 * F.MuLong * BiasK * (G * 0.5f * (F.MechF + F.MechR) + Kd * 0.5f * (F.KdF + F.KdR) * Vn * Vn)
				* F.Bottoming(Vn, NzAt(i, Vn), SetupBp[i], Bumpy);
			const float Dec = Force <= Cap ? Force : Cap * (1.f - 0.4f * FMath::Min(1.f, 4.f * (Force - Cap) / Cap));
			const float Vb = FMath::Sqrt(Vn * Vn + 4.f * Dec);
			if (Pass == 1 && Vb < V[i]) { BiasSum += FMath::Abs(BiasD); BiasW += 1.f; }
			V[i] = FMath::Min(V[i], Vb);
		}
	float Vc = V[0], Tm = 0.f;
	for (int32 Pass = 0; Pass < 2; ++Pass)
		for (int32 i = 0; i < N; ++i)
		{
			// voiture trop basse qui touche en ligne droite : elle rebondit, le pilote lève le pied
			const float Bot = F.Bottoming(Vc, NzAt(i, Vc), SetupBp[i], Bumpy);
			float A = AGPMCar::Acc * Car->Perf * Car->UpAcc * F.Acc * FMath::Max(0.f, 1.f - FMath::Pow(Vc / Vt, 2.2f))
				* FMath::Clamp((Vg - Vc) / 1.5f, 0.f, 1.f) * FMath::Max(0.f, 1.f - 4.f * (1.f - Bot));
			A = FMath::Min(A, MuR * (G * F.MechR + Kd * F.KdR * Vc * Vc) * 0.65f * F.MuLong * (0.88f + 0.24f * F.Diff));
			Vc = FMath::Min(V[(i + 1) % N], FMath::Sqrt(Vc * Vc + 4.f * A));
			if (Pass == 1) Tm += 2.f / FMath::Max(Vc, 5.f);
		}
	return Tm * (1.f + 0.05f * BiasSum / FMath::Max(1.f, BiasW));
}

// écart de rythme dû au réglage (qualifications et courses simulées) : le conseil de l'ingénieur vaut 1,4 % sur la voiture de base
float AGPMGameMode::SetupRatio() const
{
	return 0.986f * SetupLap(Setup) / FMath::Max(1.f, SetupLap(Advice()));
}

float AGPMGameMode::SetupBalance(const FGPMCarSetup& S) const
{
	const FGPMSetupFx F = S.Fx();
	const float Kd = AGPMCar::Kd * (Car ? Car->UpKd : 1.f);
	float Sum = 0.f;
	for (const float Sp : { 30.f, 65.f })   // virage lent et virage rapide
	{
		const float Fr = F.MuF * (1.f - 0.04f * (F.Diff - 0.5f)) * (9.81f * F.MechF + Kd * F.KdF * Sp * Sp);
		const float Rr = F.MuR * (9.81f * F.MechR + Kd * F.KdR * Sp * Sp);
		Sum += 0.5f * (Fr - Rr) / (0.5f * (Fr + Rr));
	}
	return Sum;
}

// conseil de l'ingénieur : on part de la voiture de base, on cherche le niveau d'appui (les deux ailerons ensemble) et le
// couple suspension / hauteur, puis on règle chaque cran tour à tour (trois passes) pour le meilleur tour simulé, en
// comptant l'usure des pneus pour la course. Deux résultats gardés (voiture de base et voiture des essais libres).
const FGPMCarSetup& AGPMGameMode::Advice() const
{
	const FGPMTrackData* T = CurTrack();
	uint32 Key = T ? GetTypeHash(T->Id) : 0u;
	if (Car)
		for (const float X : { Car->Perf, Car->UpMu, Car->UpKd, Car->UpVTop, Car->UpAcc, Car->UpBrake })
			Key = HashCombine(Key, GetTypeHash(FMath::RoundToInt(X * 10000.f)));
	Key |= 1u;
	for (int32 k = 0; k < 2; ++k)
		if (AdviceKey[k] == Key) return AdviceCache[k];
	auto Score = [this](const FGPMCarSetup& S) { return SetupLap(S) * (1.f + 0.04f * (S.Fx().Wear - 1.f)); };
	FGPMCarSetup Best;
	float BestS = Score(Best);
	auto Pair = [&Best, &BestS, &Score](int32 Ka, int32 Kb)
	{
		const FGPMCarSetup From = Best;
		for (int32 x = 0; x <= 10; ++x)
			for (int32 y = 0; y <= 10; ++y)
			{
				FGPMCarSetup Try = From;
				Try.V[Ka] = x; Try.V[Kb] = y;
				const float Sc = Score(Try);
				if (Sc < BestS - 1e-4f) { BestS = Sc; Best = Try; }
			}
	};
	for (int32 Pass = 0; Pass < 3; ++Pass)
	{
		Pair(FGPMCarSetup::FrontWing, FGPMCarSetup::RearWing);
		Pair(FGPMCarSetup::Susp, FGPMCarSetup::Ride);
		for (int32 k = 0; k < FGPMCarSetup::Num; ++k)
		{
			const int32 Was = Best.V[k];
			for (int32 x = 0; x <= 10; ++x)
			{
				if (x == Was) continue;
				FGPMCarSetup Try = Best;
				Try.V[k] = x;
				const float Sc = Score(Try);
				if (Sc < BestS - 1e-4f) { BestS = Sc; Best = Try; }
			}
		}
	}
	AdviceSlot = 1 - AdviceSlot;
	AdviceCache[AdviceSlot] = Best;
	AdviceKey[AdviceSlot] = Key;
	return AdviceCache[AdviceSlot];
}

void AGPMGameMode::EnsureSetup()
{
	if (SetupK >= 0) return;
	Setup = Advice();
	SetupK = 0;
	SetupRow = FMath::Clamp(SetupRow, 0, FGPMCarSetup::Num - 1);
}

int32 AGPMGameMode::PresetOf(const FGPMCarSetup& S) const
{
	for (int32 k = 0; k < 5; ++k)
		if (S.V[FGPMCarSetup::FrontWing] == Setups[k].FW && S.V[FGPMCarSetup::RearWing] == Setups[k].RW && S.V[FGPMCarSetup::Gears] == Setups[k].Gears) return k;
	return -1;
}

void AGPMGameMode::ApplyPreset(int32 K)
{
	const FSetup& P = Setups[FMath::Clamp(K, 0, 4)];
	Setup.V[FGPMCarSetup::FrontWing] = P.FW;
	Setup.V[FGPMCarSetup::RearWing] = P.RW;
	Setup.V[FGPMCarSetup::Gears] = P.Gears;
	SetupK = 0;
}

// réglages du week-end (parc fermé) appliqués à la physique de la voiture du joueur
void AGPMGameMode::ApplySetup()
{
	if (!Car) return;
	EnsureSetup();
	Car->SetupFx = Setup.Fx();
	// essais libres faits ce week-end : voiture mieux réglée, pneus et carburant mieux connus
	if (PracKey == WeekendKey()) { Car->UpMu *= PracMu; Car->UpTyre *= PracTyre; Car->UpFuel *= PracFuel; }
}

// ---------- options des pilotes IA ----------

int32 AGPMCar::AIAggro = 1;
bool AGPMCar::bAIErrors = true;

void AGPMCar::LoadAIOptions()
{
	if (!GConfig) return;
	GConfig->GetInt(TEXT("GPM"), TEXT("AIAggro"), AIAggro, GGameUserSettingsIni);
	GConfig->GetBool(TEXT("GPM"), TEXT("AIErrors"), bAIErrors, GGameUserSettingsIni);
	AIAggro = FMath::Clamp(AIAggro, 0, 2);
}

void AGPMCar::SetAIOptions(int32 InAggro, bool bInErrors)
{
	AIAggro = FMath::Clamp(InAggro, 0, 2);
	bAIErrors = bInErrors;
	if (!GConfig) return;
	GConfig->SetInt(TEXT("GPM"), TEXT("AIAggro"), AIAggro, GGameUserSettingsIni);
	GConfig->SetBool(TEXT("GPM"), TEXT("AIErrors"), bAIErrors, GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
}
