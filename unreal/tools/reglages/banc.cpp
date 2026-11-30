// Banc d'essai des réglages hors Unreal : Fx, SetupLap et Advice de GPMSetup.cpp (mêmes formules, coefficients réglables),
// sur les 23 circuits. Utilisation : python3 extraire_circuits.py && g++ -O2 -o banc banc.cpp && ./banc [coef=valeur …]
// Affiche le conseil de l'ingénieur par circuit, le gain sur la voiture de base, la perte avec le réglage d'un autre circuit,
// les préréglages et le nombre de valeurs différentes prises par chaque réglage. SENS=1 : sensibilité du tour à l'appui,
// à la vitesse de pointe, à l'adhérence ; FXDUMP=1 : effets de 300 réglages au hasard (comparaison avec GPMSetup.cpp).
#include <cstdio>
#include <cmath>
#include <vector>
#include <string>
#include <algorithm>
#include <fstream>
#include <sstream>
using namespace std;
typedef int int32;
namespace FMath {
template <class T> T Clamp(T x, T a, T b) { return x < a ? a : x > b ? b : x; }
template <class T> T Max(T a, T b) { return a > b ? a : b; }
template <class T> T Min(T a, T b) { return a < b ? a : b; }
inline float Abs(float x) { return fabsf(x); }
inline float Sqrt(float x) { return sqrtf(x); }
inline float Pow(float a, float b) { return powf(a, b); }
inline float Sin(float a) { return sinf(a); }
}


// coefficients réglables depuis la ligne de commande (k=valeur)
#include <map>
static map<string, float> P = {
	{"wing", 0.12f}, {"dragF", 0.025f}, {"dragR", 0.05f}, {"plat_s", 0.06f}, {"plat_h", 0.08f},
	{"g0", 0.82f}, {"gk", 0.028f}, {"gexp", 0.5f}, {"head", 1.03f},
	{"mech_s", 0.03f}, {"arb", 0.04f}, {"mbal", 0.015f}, {"abal", 0.f},
	{"cam_l", 0.03f}, {"cam_b", 0.045f}, {"wearW", 0.04f}, {"kerbk", 0.3f}, {"kerb_s", 0.05f},
	{"diff_u", 0.04f}, {"diff_t", 0.24f}, {"lock", 0.4f}, {"over", 4.f}, {"soft", 0.3f}, {"wq", 0.43f}, {"ovk", 1.f}, {"bbv", 0.2f}, {"porp", 4.f}, {"plat_s2", 0.03f}, {"mech_s2", 0.015f}, {"bp0", 0.8f}, {"bpk", 0.04f}, {"dr0", 60.f}, {"dr1", 100.f}, {"bump", 0.04f}, {"bot", 0.025f},
};
static float p_wing, p_dragF, p_dragR, p_plat_s, p_plat_h, p_g0, p_gk, p_gexp, p_head, p_mech_s, p_arb, p_mbal, p_abal, p_cam_l, p_cam_b, p_wearW, p_kerbk, p_kerb_s, p_diff_u, p_diff_t, p_lock, p_over, p_soft, p_wq, p_ovk, p_bbv, p_porp, p_plat_s2, p_mech_s2, p_bp0, p_bpk, p_dr0, p_dr1, p_bump, p_bot;
static void LoadP() { p_wing = P["wing"]; p_dragF = P["dragF"]; p_dragR = P["dragR"]; p_plat_s = P["plat_s"]; p_plat_h = P["plat_h"]; p_g0 = P["g0"]; p_gk = P["gk"]; p_gexp = P["gexp"]; p_head = P["head"]; p_mech_s = P["mech_s"]; p_arb = P["arb"]; p_mbal = P["mbal"]; p_abal = P["abal"]; p_cam_l = P["cam_l"]; p_cam_b = P["cam_b"]; p_wearW = P["wearW"]; p_kerbk = P["kerbk"]; p_kerb_s = P["kerb_s"]; p_diff_u = P["diff_u"]; p_diff_t = P["diff_t"]; p_lock = P["lock"]; p_over = P["over"]; p_soft = P["soft"]; p_wq = P["wq"]; p_ovk = P["ovk"]; p_bbv = P["bbv"]; p_porp = P["porp"]; p_plat_s2 = P["plat_s2"]; p_mech_s2 = P["mech_s2"]; p_bp0 = P["bp0"]; p_bpk = P["bpk"]; p_dr0 = P["dr0"]; p_dr1 = P["dr1"]; p_bump = P["bump"]; p_bot = P["bot"]; }
struct FGPMSetupFx
{
	float KdF = 1.f, KdR = 1.f;
	float VTop = 1.f, Acc = 1.f, Gear = 10.f;
	float MuF = 1.f, MuR = 1.f, MechF = 1.f, MechR = 1.f;
	float MuLong = 1.f;
	float Bias = 0.56f, BiasIdeal = 0.56f;
	float BrakeP = 1.f;
	float Diff = 0.5f;
	float Kerb = 1.f, Bump = 1.f;
	float Ride = 99.f, Soft = 1.f;
	float Wear = 1.f;
	float Bottoming(float Sp, float Nz, float BumpAbs, float Bumpy) const
	{
		const float Sag = Soft * (5.f + 15.f * (Sp / 85.f) * (Sp / 85.f) * FMath::Max(0.6f, Nz) + 14.f * Bumpy * BumpAbs);
		const float Miss = Sag - Ride;
		return Miss > 0.f ? 1.f - FMath::Min(0.3f, p_bot * Miss) : 1.f;
	}
};

struct FGPMCarSetup
{
	enum EKey { FrontWing, RearWing, Gears, BrakeBias, BrakePress, Diff, Susp, Arb, Ride, Camber, Press, Num };
	int32 V[Num] = { 5, 5, 5, 4, 5, 5, 5, 5, 5, 5, 5 };
	FGPMSetupFx Fx() const;
	bool operator==(const FGPMCarSetup& O) const { for (int32 k = 0; k < Num; ++k) if (V[k] != O.V[k]) return false; return true; }
};

FGPMSetupFx FGPMCarSetup::Fx() const
{
	auto U = [this](int32 K) { return (FMath::Clamp(V[K], 0, 10) - 5) / 5.f; };
	const float Uf = U(FrontWing), Ur = U(RearWing), Ud = U(Diff), Us = U(Susp), Ua = U(Arb), Uh = U(Ride), Uc = U(Camber), Up = U(Press);
	FGPMSetupFx F;
	const float Platform = (1.f + p_plat_s * Us - p_plat_s2 * Us * Us) * (1.f - p_plat_h * Uh);
	// la voiture de base a plus d'appui à l'avant (survireuse à haute vitesse) et moins d'adhérence mécanique à l'avant
	// (sous-vireuse à basse vitesse) : ailerons et barres antiroulis rééquilibrent selon les virages du circuit
	F.KdF = (1.f + p_abal) * (1.f + p_wing * (Uf - p_wq * Uf * Uf)) * Platform;
	F.KdR = (1.f - p_abal) * (1.f + p_wing * (Ur - p_wq * Ur * Ur)) * Platform;
	F.VTop = (1.f - p_dragF * Uf - p_dragR * Ur) * (1.f + 0.004f * Up);
	F.Gear = p_g0 + p_gk * FMath::Clamp(V[Gears], 0, 10);
	F.Acc = FMath::Pow((p_g0 + 5 * p_gk) / F.Gear, p_gexp);
	const float Soft = 1.f - p_mech_s * Us - p_mech_s2 * Us * Us;
	F.MechF = Soft * (1.f - p_mbal - p_arb * Ua);
	F.MechR = Soft * (1.f + p_mbal + p_arb * Ua);
	const float Lat = (1.f + p_cam_l * Uc - 0.5f * p_cam_l * Uc * Uc) * (1.f - 0.015f * Up - 0.012f * Up * Up);
	F.MuF = F.MuR = Lat;
	F.MuLong = (1.f - p_cam_b * Uc) * (1.f - 0.012f * Up);
	F.Bias = 0.52f + 0.01f * FMath::Clamp(V[BrakeBias], 0, 10);
	F.BiasIdeal = 0.56f + 0.25f * (F.KdF - F.KdR) / (F.KdF + F.KdR) + 0.2f * (F.MechF - F.MechR) / (F.MechF + F.MechR);
	F.BrakeP = p_bp0 + p_bpk * FMath::Clamp(V[BrakePress], 0, 10);
	F.Diff = 0.5f + 0.45f * Ud;
	F.Kerb = 1.f - p_kerb_s * (Us + 1.f) - 0.04f * FMath::Max(0.f, -Uh);
	F.Bump = 1.f + 0.7f * Us;
	F.Ride = 20.f + 3.f * FMath::Clamp(V[Ride], 0, 10);
	F.Soft = 1.f - 0.3f * Us;
	F.Wear = (1.f + 0.15f * Uc) * (1.f - 0.18f * Up);
	return F;
}

struct Track { string id; int N; float Bumpy; vector<float> C, Y; vector<float> Cv, Bp, Vc; };
static const float VTOP = 93.f, ACC = 12.5f, BRAKE0 = 17.f, BRAKEK = 0.0032f, MU = 1.65f, KD = 0.0034f;
static float Perf = 0.975f;

static float BumpAt(int32 i) { return FMath::Sin(i * 0.73f + 1.3f) * FMath::Sin(i * 0.191f) * FMath::Sin(i * 0.047f + 0.5f); }

float SetupLapFx(const FGPMSetupFx& F, const Track& T, float* VMaxOut = nullptr)
{
	const int32 N = T.N;
	const float G = 9.81f, Mu = MU * 0.94f, Kd = KD;
	const float Vt = VTOP * Perf * F.VTop, Vg = VTOP * Perf * F.Gear / p_head;
	const float MuF0 = Mu * F.MuF, MuR = Mu * F.MuR;
	// répartition idéale : plus vers l'avant quand on freine fort depuis haute vitesse (transfert de masse, appui)
	auto BiasAt = [&F](float Sp) { return F.Bias - F.BiasIdeal - p_bbv * (Sp / 80.f - 0.5f); };
	float BiasSum = 0.f, BiasW = 0.f;
	vector<float> V(N);
	auto NzAt = [&](int32 i, float Sp) { return FMath::Clamp(1.f + Sp * Sp * T.Vc[i] / G, 0.45f, 1.6f); };
	auto Corner = [G](float Cv, float MuA, float Mech, float KdA) { const float Den = Cv - MuA * KdA; return Den > 0.f ? FMath::Sqrt(MuA * G * Mech / Den) : 1e9f; };
	for (int32 i = 0; i < N; ++i)
	{
		const float Cv = T.Cv[i], BumpAbs = T.Bp[i];
		// différentiel bloqué : la voiture pousse dans les virages pris en accélérant (moyens et rapides)
		const float MuF = MuF0 * (1.f - p_diff_u * (F.Diff - 0.5f) * FMath::Clamp((1.f / FMath::Max(Cv, 1e-4f) - p_dr0) / p_dr1, 0.f, 1.f));
		const float K = (Cv > 1.f / 220.f ? 1.f - p_kerbk * (1.f - F.Kerb) : 1.f) * (1.f - p_bump * 0.7f * (F.Bump - 1.f) / 0.7f * BumpAbs * T.Bumpy);
		float Sp = 0.f, B = 1.f;
		for (int32 It = 0; It < 2; ++It)
		{
			const float VF = Corner(Cv, MuF * K * B, F.MechF, Kd * F.KdF), VR = Corner(Cv, MuR * K * B, F.MechR, Kd * F.KdR);
			// l'essieu le plus faible limite, le pilote tire un peu parti de l'autre (sous-virage ou survirage dosé)
			// sous-virage : le pilote dose et tire un peu parti de l'arrière ; survirage : l'arrière décroche, l'essieu le plus faible limite
			Sp = FMath::Min(Vt, VR <= VF ? VR * (1.f - p_ovk * FMath::Min(0.1f, VF / VR - 1.f)) : (1.f - p_soft) * VF + p_soft * FMath::Min(VR, 1.2f * VF));
			B = F.Bottoming(Sp, NzAt(i, Sp), BumpAbs, T.Bumpy);
			if (B >= 1.f) break;
		}
		V[i] = Sp;
	}
	for (int32 Pass = 0; Pass < 2; ++Pass)
		for (int32 i = N - 1; i >= 0; --i)
		{
			const float Vn = V[(i + 1) % N];
			const float Force = 0.8f * (BRAKE0 + BRAKEK * Vn * Vn) * F.BrakeP;
			const float BotK = F.Bottoming(Vn, NzAt(i, Vn), T.Bp[i], T.Bumpy);
			const float BiasD = BiasAt(Vn), BiasK = 1.f - (BiasD > 0.f ? 1.6f * BiasD : -1.f * BiasD);
			const float Cap = 0.8f * 1.1f * MuF0 * F.MuLong * BiasK * (G * 0.5f * (F.MechF + F.MechR) + Kd * 0.5f * (F.KdF + F.KdR) * Vn * Vn) * BotK;
			const float Dec = Force <= Cap ? Force : Cap * (1.f - p_lock * FMath::Min(1.f, p_over * (Force - Cap) / Cap));
			const float Vb = FMath::Sqrt(Vn * Vn + 2.f * Dec * 2.f);
			if (Pass == 1 && Vb < V[i]) { BiasSum += FMath::Abs(BiasD); BiasW += 1.f; }
			V[i] = FMath::Min(V[i], Vb);
		}
	float Vcur = V[0], Tm = 0.f, VMax = 0.f;
	for (int32 Pass = 0; Pass < 2; ++Pass)
		for (int32 i = 0; i < N; ++i)
		{
			// rupteur ; voiture trop basse qui touche en ligne droite : elle rebondit, le pilote lève le pied
			const float Bot = F.Bottoming(Vcur, NzAt(i, Vcur), T.Bp[i], T.Bumpy);
			float A = ACC * Perf * F.Acc * FMath::Max(0.f, 1.f - FMath::Pow(Vcur / Vt, 2.2f)) * FMath::Clamp((Vg - Vcur) / 1.5f, 0.f, 1.f) * FMath::Max(0.f, 1.f - p_porp * (1.f - Bot));
			A = FMath::Min(A, MuR * (G * F.MechR + Kd * F.KdR * Vcur * Vcur) * 0.65f * F.MuLong * (1.f - 0.5f * p_diff_t + p_diff_t * F.Diff));
			Vcur = FMath::Min(V[(i + 1) % N], FMath::Sqrt(Vcur * Vcur + 2.f * A * 2.f));
			if (Pass == 1) { Tm += 2.f / FMath::Max(Vcur, 5.f); VMax = FMath::Max(VMax, Vcur); }
		}
	if (VMaxOut) *VMaxOut = VMax;
	return Tm * (1.f + 0.05f * BiasSum / FMath::Max(1.f, BiasW));
}

float SetupLap(const FGPMCarSetup& S, const Track& T, float* VMaxOut = nullptr) { return SetupLapFx(S.Fx(), T, VMaxOut); }
float Score(const FGPMCarSetup& S, const Track& T) { return SetupLap(S, T) * (1.f + p_wearW * (S.Fx().Wear - 1.f)); }

FGPMCarSetup Advice(const Track& T)
{
	FGPMCarSetup Best;
	float BestS = Score(Best, T);
	auto Pair = [&](int32 a, int32 b)
	{
		const FGPMCarSetup From = Best;
		for (int32 x = 0; x <= 10; ++x)
			for (int32 y = 0; y <= 10; ++y)
			{
				FGPMCarSetup Try = From;
				Try.V[a] = x; Try.V[b] = y;
				const float Sc = Score(Try, T);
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
				const float Sc = Score(Try, T);
				if (Sc < BestS - 1e-4f) { BestS = Sc; Best = Try; }
			}
		}
	}
	return Best;
}

int main(int argc, char** argv)
{
	for (int a = 1; a < argc; ++a) { string s = argv[a]; size_t e = s.find('='); if (e != string::npos) P[s.substr(0, e)] = atof(s.substr(e + 1).c_str()); }
	LoadP();
	ifstream in("tracks.txt");
	vector<Track> Ts;
	string line;
	while (getline(in, line))
	{
		Track T; istringstream h(line); h >> T.id >> T.N >> T.Bumpy;
		getline(in, line); { istringstream s(line); float x; while (s >> x) T.C.push_back(x); }
		getline(in, line); { istringstream s(line); float x; while (s >> x) T.Y.push_back(x); }
		const int N = T.N;
		T.Cv.resize(N); T.Bp.resize(N); T.Vc.resize(N);
		for (int i = 0; i < N; ++i)
		{
			float Cv = 0.f;
			for (int j = -3; j <= 3; ++j) Cv = max(Cv, fabsf(T.C[(i + j + N) % N]));
			T.Cv[i] = Cv; T.Bp[i] = fabsf(BumpAt(i));
			T.Vc[i] = (T.Y[(i - 6 + N) % N] - 2 * T.Y[i] + T.Y[(i + 6) % N]) / 144.f;
		}
		Ts.push_back(T);
	}
	if (getenv("FXDUMP"))
	{
		srand(7);
		for (int n = 0; n < 300; ++n) { FGPMCarSetup S; for (int k = 0; k < FGPMCarSetup::Num; ++k) S.V[k] = rand() % 11; FGPMSetupFx F = S.Fx();
			printf("%.5f %.5f %.5f %.5f %.5f %.5f %.5f %.5f %.5f %.5f %.5f %.5f %.5f %.5f %.5f %.5f %.5f %.5f %.4f\n", F.KdF, F.KdR, F.VTop, F.Acc, F.Gear, F.MuF, F.MechF, F.MechR, F.MuLong, F.BiasIdeal, F.BrakeP, F.Diff, F.Kerb, F.Bump, F.Ride, F.Soft, F.Wear, F.Bottoming(80.f, 1.2f, 0.5f, 1.f), F.Bias); }
		return 0;
	}
	if (getenv("SENS"))
	{
		for (auto& T : Ts)
		{
			FGPMSetupFx F; F.Ride = 99; const float L = SetupLapFx(F, T);
			FGPMSetupFx A = F; A.KdF *= 1.01f; A.KdR *= 1.01f; const float La = SetupLapFx(A, T);
			FGPMSetupFx B = F; B.VTop *= 1.01f; const float Lb = SetupLapFx(B, T);
			FGPMSetupFx M = F; M.MechF *= 1.01f; M.MechR *= 1.01f; const float Lm = SetupLapFx(M, T);
			FGPMSetupFx G = F; G.Acc *= 1.01f; const float Lg = SetupLapFx(G, T);
			printf("%-12s aero %.3f  vtop %.3f  ratio %.2f  mech %.3f  acc %.3f (%% du tour par %%)\n", T.id.c_str(), 100 * (L - La) / L, 100 * (L - Lb) / L, (L - Lb) / (L - La), 100 * (L - Lm) / L, 100 * (L - Lg) / L);
		}
		return 0;
	}
	const char* K = "FW RW Gb BB BP Df Su Ar Rh Cb Pr";
	printf("%-12s %s   neutre  conseil  gain%%  vmax  AI-neutre  pire-autre%%\n", "", K);
	vector<FGPMCarSetup> Adv;
	for (auto& T : Ts) Adv.push_back(Advice(T));
	for (size_t t = 0; t < Ts.size(); ++t)
	{
		const Track& T = Ts[t];
		FGPMSetupFx Neutral;   // IA
		FGPMCarSetup Def;
		float vm = 0;
		const float L0 = SetupLap(Def, T), L1 = SetupLap(Adv[t], T, &vm);
		float worst = 0, mean = 0;
		for (size_t u = 0; u < Ts.size(); ++u) { if (u == t) continue; const float L = SetupLap(Adv[u], T); worst = max(worst, L / L1 - 1); mean += (L / L1 - 1) / (Ts.size() - 1); }
		printf("%-12s", T.id.c_str());
		for (int k = 0; k < FGPMCarSetup::Num; ++k) printf(" %2d", Adv[t].V[k]);
		const float LA = SetupLapFx(Neutral, T);
		printf("   %6.2f  %6.2f  %5.2f  %3.0f  IA %+5.2f%%  moy %4.2f%% pire %4.2f%%\n", L0, L1, 100 * (1 - L1 / L0), vm * 3.6f, 100 * (L1 / LA - 1), 100 * mean, 100 * worst);
	}
	{
		const int Pre[5][3] = { { 10, 9, 0 }, { 8, 7, 2 }, { 6, 5, 5 }, { 4, 3, 6 }, { 2, 1, 8 } };
		printf("\npréréglages (écart au conseil, %%) : appui maxi / élevé / équilibré / vitesse élevée / maxi ; équilibre du conseil\n");
		for (size_t t = 0; t < Ts.size(); ++t)
		{
			const float L1 = SetupLap(Adv[t], Ts[t]);
			printf("%-12s", Ts[t].id.c_str());
			for (int p = 0; p < 5; ++p) { FGPMCarSetup X = Adv[t]; X.V[0] = Pre[p][0]; X.V[1] = Pre[p][1]; X.V[2] = Pre[p][2]; printf(" %5.2f", 100 * (SetupLap(X, Ts[t]) / L1 - 1)); }
			const FGPMSetupFx F = Adv[t].Fx(); float Sum = 0;
			for (float Sp : { 30.f, 65.f }) { const float Fr = F.MuF * (1.f - 0.04f * (F.Diff - 0.5f)) * (9.81f * F.MechF + KD * F.KdF * Sp * Sp), Rr = F.MuR * (9.81f * F.MechR + KD * F.KdR * Sp * Sp); Sum += 0.5f * (Fr - Rr) / (0.5f * (Fr + Rr)); }
			FGPMCarSetup Def; float lDef = SetupLap(Def, Ts[t]);
			printf("   équilibre %+.3f   base %+.2f%%\n", Sum, 100 * (lDef / L1 - 1));
		}
	}
	printf("%-12s", "distincts");
	float cross = 0, iamin = 1, iamax = -1;
	for (int k = 0; k < FGPMCarSetup::Num; ++k)
	{
		int seen[11] = { 0 }, n = 0;
		for (auto& A : Adv) if (!seen[A.V[k]]++) ++n;
		printf(" %2d", n);
	}
	for (size_t t = 0; t < Ts.size(); ++t)
	{
		const float L1 = SetupLap(Adv[t], Ts[t]);
		for (size_t u = 0; u < Ts.size(); ++u) if (u != t) cross += (SetupLap(Adv[u], Ts[t]) / L1 - 1) / (Ts.size() * (Ts.size() - 1));
		FGPMSetupFx Ne; const float ia = L1 / SetupLapFx(Ne, Ts[t]) - 1; iamin = min(iamin, ia); iamax = max(iamax, ia);
	}
	printf("\nperte moyenne avec le réglage d'un autre circuit : %.2f %%, conseil contre IA : %.2f .. %.2f %%\n", 100 * cross, 100 * iamin, 100 * iamax);
	return 0;
}
