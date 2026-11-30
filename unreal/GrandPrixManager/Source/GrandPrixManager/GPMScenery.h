#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GPMScenery.generated.h"

class UProceduralMeshComponent;
class UHierarchicalInstancedStaticMeshComponent;
class UMaterialInterface;
class UPointLightComponent;
class FJsonValue;
struct FGPMTrackData;

/**
 * Décor du circuit (scenery.js), sans asset : relief du terrain qui épouse l'altitude de la piste (prolongé jusqu'à
 * l'horizon), arbres (sapins à étages, feuillus bosselés, palmiers à palmes), immeubles, tribunes, stands, mer et plage.
 * Ciel et montagnes : AGPMSky.
 * Tout est instancié (un appel de rendu par type d'objet), sans ombres, pour tenir 60 i/s sur mobile.
 */
UCLASS()
class GRANDPRIXMANAGER_API AGPMScenery : public AActor
{
	GENERATED_BODY()

public:
	AGPMScenery();
	void Build(const FGPMTrackData* InTrack);

	/** Altitude du terrain (cm) au point (X, Y) du monde Unreal. */
	float GroundZ(float X, float Y) const;
	/** Portique des feux de départ : nombre de colonnes rouges allumées (0 à 5). */
	void SetStartLights(int32 On);
	/** Mécaniciens du carré du joueur (GPMPitCrew.cpp) : 0 devant le garage, 1 prêts (voiture qui arrive, ou stop-and-go :
	 *  personne ne touche la voiture), 2 au travail autour de la voiture arrêtée. */
	void SetCrew(int32 State, const FVector& CarPos, const FVector& CarFwd, const FLinearColor& Team, float Dt);
	/** Ombres portées des immeubles, du casino, du palais et des yachts (qualité Ultra et Maximale). */
	void SetBigShadows(bool bOn);

private:
	void BuildTerrain();
	void BuildFarLand(const FVector2D& G0, const FVector2D& G1, const FLinearColor& Base, UMaterialInterface* RingMat);
	void BuildLandWater(const FVector2D& G0, const FVector2D& G1);
	void BuildTrees();
	void BuildCity();
	void BuildStands();

public:
	/** Décor modélisé dans Blender (decor.js du jeu web, Content/Data/decor.json), repère du jeu web (m). */
	/** Modèle : sommets, normales, couleur de palette, triangles ; T = texture de chaque sommet (immeubles texturés :
	 *  1 atlas ancien, 2 atlas moderne, 3-4 murs-rideaux, 5 tuiles), Lo/Hi = boîte englobante (travées entières par façade). */
	struct FDecorModel { TArray<FVector3f> P, N; TArray<uint8> K, T; TArray<int32> I; int32 Ad = -1; FVector3f Lo = FVector3f::ZeroVector, Hi = FVector3f::ZeroVector; };
	/** Une instance : position (repère web, m), angle autour de la verticale, échelle, teinte, panneau publicitaire. */
	struct FDecorItem { float X = 0, Y = 0, Z = 0, Ry = 0, Sx = 1, Sy = 1, Sz = 1; FLinearColor Col = FLinearColor::White; int32 Ad = 0; bool bShops = true; };
private:
	TMap<FString, FDecorModel> DecorModels;
	TMap<FString, TArray<FDecorItem>> DecorItems;   // instances à fusionner, par modèle
	bool HasDecor(const TCHAR* Name) const { return DecorModels.Contains(Name); }
	void LoadDecor();
	/** Stands des écuries, motorhomes, panneaux, commissaires, murs de pneus, tours TV, mâts d'éclairage, passerelle. */
	void PlaceDecor();
	/** Fusionne les instances de chaque modèle en un maillage (couleurs par sommet). */
	void BuildDecorMeshes();
	UPROPERTY() TArray<TObjectPtr<UProceduralMeshComponent>> DecorMeshes;
	/**
	 * Calque de formes instanciées. Avec les matériaux de Tools/gpm_assets.py, chaque instance a sa propre teinte
	 * (entre Color et Color2, plus ou moins claire) ; Windows : bandeaux vitrés des immeubles.
	 */
	UHierarchicalInstancedStaticMeshComponent* AddLayer(const TCHAR* Shape, FLinearColor Color, FLinearColor Color2 = FLinearColor::Transparent, float Rough = 0.9f, bool bWindows = false);
	/** Teinte de chaque instance (données d'instance), une fois tout le décor posé. */
	void TintInstances();
	/** Distance (m) au point de piste le plus proche, et son altitude (m). */
	float NearTrack(float X, float Y, float* OutAlt = nullptr, int32* OutIdx = nullptr) const;

	const FGPMTrackData* Track = nullptr;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Terrain;
	UPROPERTY() TArray<TObjectPtr<UHierarchicalInstancedStaticMeshComponent>> Instances;
	/** Arbres fusionnés par carrés de 600 m (un appel de rendu par carré, coupé hors du champ). */
	UPROPERTY() TArray<TObjectPtr<UProceduralMeshComponent>> Foliage;
	UPROPERTY() TObjectPtr<UMaterialInterface> ShapeMat;
	UPROPERTY() TObjectPtr<UMaterialInterface> VertexMat;
	UPROPERTY() TObjectPtr<UHierarchicalInstancedStaticMeshComponent> Lamps;   // feux rouges allumés du portique
	FTransform LampAt[5];
	int32 LampsLit = -1;
	void BuildCrew();
	UPROPERTY() TObjectPtr<UHierarchicalInstancedStaticMeshComponent> CrewDark;
	UPROPERTY() TObjectPtr<UHierarchicalInstancedStaticMeshComponent> CrewSuit;
	FVector CrewPos[10];
	float CrewDown[10] = {};
	FLinearColor CrewCol = FLinearColor::Black;
	int32 CrewState = -1;

	// grille du terrain (cm) et grille de recherche des points de piste (cellules de 50 m)
	FVector2D Origin = FVector2D::ZeroVector;
	float Cell = 2000.f;
	int32 GX = 0, GY = 0;
	TArray<float> Heights;
	TMap<int64, TArray<int32>> Hash;
	float BaseZ = 0.f;
	// mer au sud du circuit (comme le jeu web) : rivage à SeaY (cm), rien de construit à moins de 45 m
	bool bSeaSide = false;
	float SeaY = 0.f;
	bool InSea(float Y) const { return bSeaSide && Y < SeaY + 4500.f; }

	// Terrain réel des vrais circuits (GPMCity.cpp LoadLand, tracks/<id>_land.json écrit par unreal/tools/circuits/land.py) :
	// altitude du sol (cm, même repère que la piste) et classe du sol par sommet (t arbres, s arbustes, g herbe, f cultures,
	// b bâti, n sol nu, w eau, m marais) ; grille fine (30 m, piste + 1,1 km) et grille lointaine (250 m, ±10 km : horizon)
	struct FLandGrid
	{
		FVector2D O = FVector2D::ZeroVector;
		float Step = 0.f;
		int32 NX = 0, NY = 0;
		TArray<float> H;
		FString C;
		bool Inside(float X, float Y) const { return NX > 1 && X >= O.X && Y >= O.Y && X <= O.X + (NX - 1) * Step && Y <= O.Y + (NY - 1) * Step; }
		float Z(float X, float Y) const
		{
			const float LX = FMath::Clamp((X - float(O.X)) / Step, 0.f, NX - 1.001f), LY = FMath::Clamp((Y - float(O.Y)) / Step, 0.f, NY - 1.001f);
			const int32 IX = FMath::FloorToInt(LX), IY = FMath::FloorToInt(LY);
			const float AX = LX - IX, AY = LY - IY;
			return FMath::Lerp(FMath::Lerp(H[IY * NX + IX], H[IY * NX + IX + 1], AX), FMath::Lerp(H[(IY + 1) * NX + IX], H[(IY + 1) * NX + IX + 1], AX), AY);
		}
		TCHAR Cls(float X, float Y) const
		{
			if (!Inside(X, Y) || C.Len() != NX * NY) return TEXT('g');
			return C[FMath::RoundToInt((Y - float(O.Y)) / Step) * NX + FMath::RoundToInt((X - float(O.X)) / Step)];
		}
	};
	FLandGrid Land, FarLand;
	bool bLand = false;
	float LandTrees = 0.f, LandBuilt = 0.f;   // part des arbres et du bâti à moins de ~400 m de la piste
	void LoadLand();
	bool InLandWater(float X, float Y) const { return bLand && Land.Cls(X, Y) == TEXT('w'); }

	// Décor sur mesure (GPMCity.cpp, tracks/<id>_deco.json) : port et mer, coteau, rocher, immeubles le long des rues,
	// yachts, monuments, tribunes, piscine, palmiers, lampadaires et tunnel couvert éclairé
	void LoadDeco();
	void BuildDeco();
	void BuildTunnel();
	TArray<TSharedPtr<FJsonValue>> DecoArr(const TCHAR* Key) const;
	/** Relief ajouté (cm) : coteau qui monte vers l'intérieur des terres, plateaux (rocher). */
	float DecoLift(float X, float Y) const;
	/** Dans l'eau (port ou mer) ? (cm) */
	bool InWater(float X, float Y) const;
	bool bDeco = false;
	FString DecoFile;
	TArray<FVector2D> WaterPoly;     // cm
	FBox2D WaterBox = FBox2D(ForceInit);
	float WaterZ = 0.f;              // cm
	FVector2D HillP0 = FVector2D::ZeroVector, HillN = FVector2D::ZeroVector;
	float HillStart = 0.f, HillGrad = 0.f, HillMax = 0.f;   // m, m/m, m
	TArray<FVector4f> Plateaus;      // centre x, y, demi-axes (cm)
	TArray<float> PlateauH;          // hauteur (cm)
	TArray<FVector4f> DecoTrees;     // x, y (cm), espèce (0 palmier, 1 feuillu, 2 pin), taille
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> DecoMesh;
	UPROPERTY() TArray<TObjectPtr<UPointLightComponent>> TunnelLights;
	TArray<FVector> TunnelV, TunnelN;   // coque du tunnel (BuildTunnel), fusionnée avec la pierre des quais
	TArray<FLinearColor> TunnelC;
	TArray<int32> TunnelI;
	TArray<FString> DecoMeshNames;   // modèle de chaque maillage fusionné (DecorMeshes)
	bool bBigShadows = false;
};
