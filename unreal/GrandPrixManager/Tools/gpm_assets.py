# Grand Prix Manager : crée les textures et les matériaux du jeu dans Content/GPM.
# Lancé une fois par « POUR JOUER.command » (commandlet Python d'Unreal), puis à chaque nouvelle version du script.
# Le jeu charge ces matériaux par leur nom (GPMArt dans GrandPrixManager.cpp) ; s'ils manquent, il garde les couleurs simples.
import os
import traceback
import unreal

VERSION = 6
TOOLS = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(TOOLS)
TEX_SRC = os.path.join(TOOLS, "Textures")
TEX_DIR = "/Game/GPM/Textures"
MAT_DIR = "/Game/GPM/Materials"

tools = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
MP = unreal.MaterialProperty
ALWAYS = getattr(getattr(unreal, "PropertyAccessChangeNotifyMode", None), "ALWAYS", None)
errors = []


def setp(obj, name, value):
    """Change une propriété en prévenant l'objet (comme dans l'éditeur), pour que la texture soit recalculée."""
    try:
        obj.set_editor_property(name, value, ALWAYS)
    except TypeError:
        obj.set_editor_property(name, value)


def log(msg):
    unreal.log("GPMAssets: " + msg)


def fail(msg):
    errors.append(msg)
    unreal.log_error("GPMAssets: ERREUR " + msg)


# ---------- textures ----------

def import_texture(file_name, asset_name, normal=False, linear=False, sky=False):
    path = os.path.join(TEX_SRC, file_name)
    if not os.path.exists(path):
        fail("texture manquante " + path)
        return None
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", path)
    task.set_editor_property("destination_path", TEX_DIR)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)
    tools.import_asset_tasks([task])
    tex = unreal.load_asset(TEX_DIR + "/" + asset_name)
    if tex is None:
        fail("import raté " + file_name)
        return None
    if normal:
        setp(tex, "compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        setp(tex, "srgb", False)
        setp(tex, "flip_green_channel", True)   # photo au format OpenGL (three.js)
    else:
        # photos en niveaux de gris (nuages) : format couleur ordinaire, pour que le matériau sache les lire
        setp(tex, "compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
        if linear:
            setp(tex, "srgb", False)
    if sky:
        setp(tex, "address_y", unreal.TextureAddress.TA_CLAMP)   # bande de ciel : pas de répétition en hauteur
        setp(tex, "lod_group", unreal.TextureGroup.TEXTUREGROUP_SKYBOX)
    else:
        setp(tex, "lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    eal.save_loaded_asset(tex, False)
    log("texture " + asset_name)
    return tex


# ---------- petites briques de graphe ----------

def material(name):
    path = MAT_DIR + "/" + name
    if eal.does_asset_exist(path):
        mat = unreal.load_asset(path)
        mel.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    return mat


def node(mat, cls, x, y, **props):
    e = mel.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def scalar(mat, name, value, x, y):
    return node(mat, unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=value)


def vector(mat, name, rgb, x, y):
    return node(mat, unreal.MaterialExpressionVectorParameter, x, y, parameter_name=name,
                default_value=unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))


def const(mat, value, x, y):
    return node(mat, unreal.MaterialExpressionConstant, x, y, r=value)


def link(a, out, b, inp):
    if not mel.connect_material_expressions(a, out, b, inp):
        fail("lien %s.%s -> %s.%s" % (a.get_name(), out, b.get_name(), inp))


def output(a, out, prop):
    if not mel.connect_material_property(a, out, prop):
        fail("sortie %s.%s -> %s" % (a.get_name(), out, prop))


def mul(mat, a, aout, b, bout, x, y):
    m = node(mat, unreal.MaterialExpressionMultiply, x, y)
    link(a, aout, m, "A")
    link(b, bout, m, "B")
    return m


def lerp(mat, a, aout, b, bout, alpha, alpha_out, x, y, const_a=None, const_b=None):
    e = node(mat, unreal.MaterialExpressionLinearInterpolate, x, y)
    if a is not None:
        link(a, aout, e, "A")
    elif const_a is not None:
        e.set_editor_property("const_a", const_a)
    if b is not None:
        link(b, bout, e, "B")
    elif const_b is not None:
        e.set_editor_property("const_b", const_b)
    link(alpha, alpha_out, e, "Alpha")
    return e


def finish(mat, instanced=False):
    if instanced:
        mat.set_editor_property("used_with_instanced_static_meshes", True)
    try:
        mel.layout_material_expressions(mat)
    except Exception:
        pass
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    log("matériau " + mat.get_name())


# ---------- matériaux ----------

def make_lit():
    """Couleurs par sommet (voiture, vibreurs, murs, formes simples).
    Rugosité = Rough × alpha du sommet (la voiture code sa peinture brillante, son carbone, ses pneus mats dans l'alpha),
    métal = Metal × (1 − alpha)."""
    mat = material("M_GPM_Lit")
    vc = node(mat, unreal.MaterialExpressionVertexColor, -900, 0)
    col = vector(mat, "Color", (1, 1, 1), -900, -200)
    output(mul(mat, vc, "", col, "", -550, -100), "", MP.MP_BASE_COLOR)
    rough = scalar(mat, "Rough", 0.6, -900, 220)
    output(mul(mat, rough, "", vc, "A", -550, 200), "", MP.MP_ROUGHNESS)
    inv = node(mat, unreal.MaterialExpressionOneMinus, -700, 360)
    link(vc, "A", inv, "")
    metal = scalar(mat, "Metal", 0.0, -900, 420)
    output(mul(mat, metal, "", inv, "", -550, 380), "", MP.MP_METALLIC)
    output(scalar(mat, "Spec", 0.5, -550, 520), "", MP.MP_SPECULAR)
    output(vector(mat, "Glow", (0, 0, 0), -550, 640), "", MP.MP_EMISSIVE_COLOR)
    finish(mat, instanced=True)


def make_ground(tex_default, normal_default):
    """Sol photo projeté à plat (asphalte, herbe, sable, gravier) : pas besoin d'UV, grande variation pour casser
    la répétition, couleur désaturée puis teintée, relief, et piste mouillée (Wet)."""
    mat = material("M_GPM_Ground")
    wp = node(mat, unreal.MaterialExpressionWorldPosition, -1700, 0)
    xy = node(mat, unreal.MaterialExpressionComponentMask, -1500, 0, r=True, g=True, b=False, a=False)
    link(wp, "", xy, "")
    uv = mul(mat, xy, "", scalar(mat, "TexScale", 0.001, -1500, 140), "", -1300, 0)
    tex = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -1050, -200, parameter_name="Tex", texture=tex_default)
    link(uv, "", tex, "UVs")
    uv2 = mul(mat, uv, "", const(mat, 0.117, -1300, 160), "", -1150, 160)
    tex2 = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -1050, 160, parameter_name="Tex", texture=tex_default)
    link(uv2, "", tex2, "UVs")
    # couleur : photo désaturée (Desat), variation à grande échelle, teinte (Color), couleur du sommet
    desat = node(mat, unreal.MaterialExpressionDesaturation, -800, -200)
    link(tex, "RGB", desat, "")
    link(scalar(mat, "Desat", 0.0, -1000, -330), "", desat, "Fraction")
    var = lerp(mat, None, "", None, "", tex2, "G", -800, 120, const_a=0.72, const_b=1.3)
    c1 = mul(mat, desat, "", var, "", -600, -120)
    c2 = mul(mat, c1, "", vector(mat, "Color", (1, 1, 1), -800, -400), "", -450, -200)
    vc = node(mat, unreal.MaterialExpressionVertexColor, -800, 300)
    c3 = mul(mat, c2, "", vc, "", -300, -100)
    wet = scalar(mat, "Wet", 0.0, -600, 520)
    # flaques : taches à très grande échelle de la photo, qui s'étendent avec l'eau (seuil 1,05 sec → 0,5 détrempé)
    uv3 = mul(mat, uv, "", const(mat, 0.023, -1300, 300), "", -1150, 300)
    tex3 = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -1050, 320, parameter_name="Tex", texture=tex_default)
    link(uv3, "", tex3, "UVs")
    # la photo est sombre et peu contrastée (vert linéaire 0,055 à 0,13) : on la recentre avant le seuil
    gv = node(mat, unreal.MaterialExpressionAdd, -850, 320)
    link(tex3, "G", gv, "A")
    gv.set_editor_property("const_b", -0.09)
    gn = mul(mat, gv, "", const(mat, 28.0, -850, 460), "", -720, 320)
    thr = lerp(mat, None, "", None, "", wet, "", -850, 560, const_a=2.0, const_b=0.3)
    diff = node(mat, unreal.MaterialExpressionSubtract, -600, 380)
    link(gn, "", diff, "A")
    link(thr, "", diff, "B")
    puddle = node(mat, unreal.MaterialExpressionSaturate, -450, 380)
    link(mul(mat, diff, "", const(mat, 2.0, -600, 500), "", -520, 420), "", puddle, "")
    dark0 = mul(mat, c3, "", lerp(mat, None, "", None, "", wet, "", -300, 40, const_a=1.0, const_b=0.55), "", -120, -60)
    dark = mul(mat, dark0, "", lerp(mat, None, "", None, "", puddle, "", -300, 140, const_a=1.0, const_b=0.75), "", 0, -40)
    output(dark, "", MP.MP_BASE_COLOR)
    # rugosité, reflets : les flaques sont des miroirs
    rough0 = lerp(mat, scalar(mat, "Rough", 0.85, -450, 380), "", None, "", wet, "", -120, 360, const_b=0.12)
    rough = lerp(mat, rough0, "", None, "", puddle, "", 0, 360, const_b=0.03)
    output(rough, "", MP.MP_ROUGHNESS)
    output(scalar(mat, "Spec", 0.35, -120, 480), "", MP.MP_SPECULAR)
    # relief (Bump = 0 : plat), lisse dans les flaques
    ntex = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -1050, 600, parameter_name="NTex",
                texture=normal_default, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    link(uv, "", ntex, "UVs")
    flat = node(mat, unreal.MaterialExpressionConstant3Vector, -800, 760, constant=unreal.LinearColor(0.0, 0.0, 1.0, 0.0))
    nrm0 = lerp(mat, flat, "", ntex, "RGB", scalar(mat, "Bump", 1.0, -800, 860), "", -450, 700)
    nrm = lerp(mat, nrm0, "", flat, "", puddle, "", -250, 760)
    output(nrm, "", MP.MP_NORMAL)
    finish(mat)


def make_inst():
    """Formes instanciées du décor (arbres, immeubles, tribunes, montagnes) : chaque instance a sa teinte
    (données d'instance 0 = luminosité, 1 = mélange Color → Color2) ; Windows = 1 : bandeaux vitrés des immeubles."""
    mat = material("M_GPM_Inst")
    cd0 = node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1300, 0, data_index=0)
    cd1 = node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1300, 140, data_index=1)
    hue = lerp(mat, vector(mat, "Color", (0.5, 0.5, 0.5), -1100, -240), "", vector(mat, "Color2", (0.5, 0.5, 0.5), -1100, -100), "", cd1, "", -850, -150)
    bright = lerp(mat, None, "", None, "", cd0, "", -850, 40, const_a=0.72, const_b=1.28)
    base = mul(mat, hue, "", bright, "", -650, -80)
    # bandeaux vitrés : un étage sur deux (3,3 m), seulement sur les faces verticales
    wp = node(mat, unreal.MaterialExpressionWorldPosition, -1500, 360)
    z = node(mat, unreal.MaterialExpressionComponentMask, -1300, 360, r=False, g=False, b=True, a=False)
    link(wp, "", z, "")
    floors = mul(mat, z, "", const(mat, 1.0 / 330.0, -1300, 480), "", -1150, 380)
    frac = node(mat, unreal.MaterialExpressionFrac, -1000, 380)
    link(floors, "", frac, "")
    shift = node(mat, unreal.MaterialExpressionAdd, -880, 380)
    link(frac, "", shift, "A")
    shift.set_editor_property("const_b", -0.08)
    band = node(mat, unreal.MaterialExpressionRound, -760, 380)
    link(shift, "", band, "")
    nws = node(mat, unreal.MaterialExpressionVertexNormalWS, -1300, 600)
    nz = node(mat, unreal.MaterialExpressionComponentMask, -1150, 600, r=False, g=False, b=True, a=False)
    link(nws, "", nz, "")
    nabs = node(mat, unreal.MaterialExpressionAbs, -1000, 600)
    link(nz, "", nabs, "")
    side = node(mat, unreal.MaterialExpressionOneMinus, -880, 600)
    link(nabs, "", side, "")
    w1 = mul(mat, band, "", side, "", -650, 460)
    win = mul(mat, w1, "", scalar(mat, "Windows", 0.0, -800, 720), "", -500, 520)
    color = lerp(mat, base, "", vector(mat, "Glass", (0.05, 0.08, 0.12), -650, 220), "", win, "", -300, 0)
    output(color, "", MP.MP_BASE_COLOR)
    rough = lerp(mat, scalar(mat, "Rough", 0.85, -500, 300), "", None, "", win, "", -300, 300, const_b=0.06)
    output(rough, "", MP.MP_ROUGHNESS)
    output(scalar(mat, "Spec", 0.4, -300, 450), "", MP.MP_SPECULAR)
    output(vector(mat, "Glow", (0, 0, 0), -300, 560), "", MP.MP_EMISSIVE_COLOR)
    finish(mat, instanced=True)


def make_sky():
    """Ciel en dégradé, soleil et chaînes de montagnes à l'horizon (couleurs par sommet, sans éclairage, comme le jeu web).
    Bright = intensité (le soleil brille fort pour le halo), Gloom = grisaille de la pluie (vers Grey)."""
    mat = material("M_GPM_Sky")
    setp(mat, "shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    setp(mat, "two_sided", True)
    vc = node(mat, unreal.MaterialExpressionVertexColor, -900, 0)
    grey = vector(mat, "Grey", (0.33, 0.35, 0.38), -900, 160)
    mix = lerp(mat, vc, "", grey, "", scalar(mat, "Gloom", 0.0, -900, 300), "", -600, 60)
    output(mul(mat, mix, "", scalar(mat, "Bright", 1.0, -600, 260), "", -350, 100), "", MP.MP_EMISSIVE_COLOR)
    finish(mat)


def make_clouds(tex, alpha):
    """Couche de nuages photographiques par-dessus le dégradé (comme le jeu web) : Drift = dérive lente,
    Gloom = ciel couvert sous la pluie (nuages plus denses et plus gris)."""
    mat = material("M_GPM_Clouds")
    setp(mat, "shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    setp(mat, "blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    setp(mat, "two_sided", True)
    uv0 = node(mat, unreal.MaterialExpressionTextureCoordinate, -1500, 0)
    t = node(mat, unreal.MaterialExpressionTime, -1500, 160)
    drift = mul(mat, t, "", scalar(mat, "Drift", 0.0012, -1500, 260), "", -1300, 180)
    shift = node(mat, unreal.MaterialExpressionAppendVector, -1150, 180)
    link(drift, "", shift, "A")
    link(const(mat, 0.0, -1300, 320), "", shift, "B")
    uv = node(mat, unreal.MaterialExpressionAdd, -1000, 60)
    link(uv0, "", uv, "A")
    link(shift, "", uv, "B")
    col = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -800, -120, parameter_name="Tex", texture=tex)
    link(uv, "", col, "UVs")
    msk = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -800, 200, parameter_name="Mask", texture=alpha,
               sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    link(uv, "", msk, "UVs")
    gloom = scalar(mat, "Gloom", 0.0, -800, 420)
    tint = lerp(mat, vector(mat, "Tint", (1, 1, 1), -600, -300), "", vector(mat, "Grey", (0.42, 0.44, 0.47), -600, -180), "",
                gloom, "", -400, -240)
    c1 = mul(mat, col, "RGB", tint, "", -250, -150)
    output(mul(mat, c1, "", scalar(mat, "Bright", 1.0, -400, -40), "", -100, -100), "", MP.MP_EMISSIVE_COLOR)
    dens = node(mat, unreal.MaterialExpressionAdd, -500, 380)
    link(scalar(mat, "Opacity", 1.0, -700, 340), "", dens, "A")
    link(mul(mat, gloom, "", const(mat, 1.5, -700, 520), "", -600, 460), "", dens, "B")
    a = mul(mat, msk, "R", dens, "", -300, 300)
    sat = node(mat, unreal.MaterialExpressionSaturate, -150, 300)
    link(a, "", sat, "")
    output(sat, "", MP.MP_OPACITY)
    finish(mat)


def make_sky_photo(tex, rain):
    """Ciel photo (HDRI Poly Haven CC0 ramené en image 4096 × 1024, de +90° à −6°) sur le dôme du circuit : UV
    équirectangulaires calculées par le jeu (le soleil de la photo est aligné sur celui du thème). Gloom = pluie (vers
    la photo du ciel couvert), bas du ciel fondu dans la couleur du brouillard (Fog) pour un horizon sans raccord."""
    mat = material("M_GPM_SkyPhoto")
    setp(mat, "shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    setp(mat, "two_sided", True)
    uv = node(mat, unreal.MaterialExpressionTextureCoordinate, -1500, 0)
    sky = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -1200, -200, parameter_name="Tex", texture=tex)
    link(uv, "", sky, "UVs")
    wet = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -1200, 100, parameter_name="Rain", texture=rain)
    link(uv, "", wet, "UVs")
    gloom = scalar(mat, "Gloom", 0.0, -1200, 380)
    wet2 = mul(mat, wet, "RGB", scalar(mat, "RainBright", 1.2, -1200, 260), "", -950, 120)
    c = lerp(mat, sky, "RGB", wet2, "", gloom, "", -750, -60)
    g85 = mul(mat, gloom, "", const(mat, 0.85, -1100, 520), "", -950, 540)
    fogc = lerp(mat, vector(mat, "Fog", (0.7, 0.75, 0.8), -950, 300), "", vector(mat, "Grey", (0.33, 0.35, 0.38), -950, 420), "",
                g85, "", -750, 360)
    # v = 0,88 (≈ 5° au-dessus de l'horizon) → 0,96 (horizon) : le ciel se fond dans le brouillard
    v = node(mat, unreal.MaterialExpressionComponentMask, -1300, 650, r=False, g=True, b=False, a=False)
    link(uv, "", v, "")
    vs = node(mat, unreal.MaterialExpressionAdd, -1150, 650)
    link(v, "", vs, "A")
    vs.set_editor_property("const_b", -0.88)
    vm = mul(mat, vs, "", const(mat, 12.5, -1150, 780), "", -1000, 650)
    fade0 = node(mat, unreal.MaterialExpressionSaturate, -850, 650)
    link(vm, "", fade0, "")
    fade = mul(mat, fade0, "", scalar(mat, "Haze", 0.85, -850, 780), "", -700, 650)
    col = lerp(mat, c, "", fogc, "", fade, "", -500, 100)
    output(mul(mat, col, "", scalar(mat, "Bright", 1.0, -500, 300), "", -300, 100), "", MP.MP_EMISSIVE_COLOR)
    finish(mat)


DECOR_HLSL = r"""
float t = floor(UV1.x + 0.5);
float3 vc = VC.rgb;
float3 col = vc;
float rough = VA;
float2 dX = ddx(UV0);
float2 dY = ddy(UV0);
if (t > 0.5)
{
    float4 s;
    if (t < 2.5 || t > 5.5)
    {
        // atlas 4 x 4 : une case = une travee x un etage ; rangee 0 = rez-de-chaussee (boutiques), 1-3 = etages (en boucle),
        // decalage d'une travee par etage pour casser les colonnes identiques ; 6-7 = memes atlas sans boutiques
        bool shops = t < 2.5;
        float fl = floor(UV0.y);
        float fy = UV0.y - fl;
        float r = (shops && fl < 0.5) ? 0.0 : 1.0 + fmod(shops ? fl - 1.0 : fl, 3.0);
        float bx = floor(UV0.x);
        float c = fmod(bx + fl * 3.0, 4.0);
        float2 uvA = float2((c + UV0.x - bx) * 0.25, (4.0 - r - fy) * 0.25);
        float4 sa = Texture2DSampleGrad(Ancien, AncienSampler, uvA, dX * 0.25, dY * 0.25);
        float4 sm = Texture2DSampleGrad(Moderne, ModerneSampler, uvA, dX * 0.25, dY * 0.25);
        s = (t < 1.5 || (t > 5.5 && t < 6.5)) ? sa : sm;
        float tint = saturate((s.a - 0.6) * 5.0);
        col = lerp(s.rgb, s.rgb * vc * 2.0, tint);
        rough = lerp(0.08, 0.85, saturate(s.a * 2.0));
    }
    else if (t < 4.5)
    {
        // murs-rideaux photographies : 7 travees x 8 etages (clair), 8 x 10 (sombre)
        float2 k = t < 3.5 ? float2(1.0 / 7.0, -1.0 / 8.0) : float2(1.0 / 8.0, -1.0 / 10.0);
        float4 g1 = Texture2DSampleGrad(VerreA, VerreASampler, UV0 * k, dX * k, dY * k);
        float4 g2 = Texture2DSampleGrad(VerreB, VerreBSampler, UV0 * k, dX * k, dY * k);
        s = t < 3.5 ? g1 : g2;
        col = s.rgb * lerp(float3(1.0, 1.0, 1.0), vc * 1.25, 0.35);
        rough = 0.12;
    }
    else
    {
        s = Texture2DSampleGrad(Tuiles, TuilesSampler, UV0, dX, dY);
        col = s.rgb * (0.8 + 0.4 * dot(vc, float3(0.333, 0.333, 0.333)));
        rough = 0.8;
    }
}
return float4(col, rough);
"""


def make_decor(ancien, moderne, verre_a, verre_b, tuiles):
    """Décors modélisés (immeubles du Circuit de Principauté…) : couleur par sommet comme M_GPM_Lit (alpha = rugosité),
    et pour les faces marquées (UV1.x = 1 atlas ancien, 2 atlas moderne, 3-4 murs-rideaux photo, 5 tuiles, 6-7 atlas
    sans boutiques) des
    textures en coordonnées travées × étages (UV0, calculées par le jeu) ; l'enduit des atlas prend la couleur de l'immeuble."""
    mat = material("M_GPM_Decor")
    uv0 = node(mat, unreal.MaterialExpressionTextureCoordinate, -1400, -200, coordinate_index=0)
    uv1 = node(mat, unreal.MaterialExpressionTextureCoordinate, -1400, -80, coordinate_index=1)
    vc = node(mat, unreal.MaterialExpressionVertexColor, -1400, 40)
    texs = []
    for i, (name, tex) in enumerate([("Ancien", ancien), ("Moderne", moderne), ("VerreA", verre_a), ("VerreB", verre_b), ("Tuiles", tuiles)]):
        texs.append((name, node(mat, unreal.MaterialExpressionTextureObjectParameter, -1400, 200 + i * 130, parameter_name=name, texture=tex)))
    cust = node(mat, unreal.MaterialExpressionCustom, -900, 0)
    cust.set_editor_property("code", DECOR_HLSL)
    cust.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    cust.set_editor_property("description", "GPMDecor")
    names = ["UV0", "UV1", "VC", "VA"] + [n for n, _ in texs]
    ins = []
    for n in names:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        ins.append(ci)
    cust.set_editor_property("inputs", ins)
    link(uv0, "", cust, "UV0")
    link(uv1, "", cust, "UV1")
    link(vc, "", cust, "VC")
    link(vc, "A", cust, "VA")
    for n, e in texs:
        link(e, "", cust, n)
    rgb = node(mat, unreal.MaterialExpressionComponentMask, -600, -60, r=True, g=True, b=True, a=False)
    link(cust, "", rgb, "")
    rgh = node(mat, unreal.MaterialExpressionComponentMask, -600, 120, r=False, g=False, b=False, a=True)
    link(cust, "", rgh, "")
    output(rgb, "", MP.MP_BASE_COLOR)
    output(rgh, "", MP.MP_ROUGHNESS)
    output(const(mat, 0.0, -600, 260), "", MP.MP_METALLIC)
    output(const(mat, 0.5, -600, 360), "", MP.MP_SPECULAR)
    finish(mat)


def make_fence():
    """Grillage de sécurité au-dessus des murs : mailles carrées calculées (sans texture, UV en mètres), qui se fondent
    en voile gris au loin pour éviter le moiré."""
    mat = material("M_GPM_Fence")
    setp(mat, "blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    setp(mat, "two_sided", True)
    uv = node(mat, unreal.MaterialExpressionTextureCoordinate, -1500, 0, u_tiling=12.5, v_tiling=12.5)
    fr = node(mat, unreal.MaterialExpressionFrac, -1350, 0)
    link(uv, "", fr, "")
    centred = node(mat, unreal.MaterialExpressionAdd, -1200, 0)
    link(fr, "", centred, "A")
    centred.set_editor_property("const_b", -0.5)
    ab = node(mat, unreal.MaterialExpressionAbs, -1050, 0)
    link(centred, "", ab, "")
    mr = node(mat, unreal.MaterialExpressionComponentMask, -900, -60, r=True, g=False, b=False, a=False)
    link(ab, "", mr, "")
    mg = node(mat, unreal.MaterialExpressionComponentMask, -900, 60, r=False, g=True, b=False, a=False)
    link(ab, "", mg, "")
    mx = node(mat, unreal.MaterialExpressionMax, -750, 0)
    link(mr, "", mx, "A")
    link(mg, "", mx, "B")
    edge = node(mat, unreal.MaterialExpressionAdd, -600, 0)
    link(mx, "", edge, "A")
    edge.set_editor_property("const_b", -0.38)
    wire = mul(mat, edge, "", const(mat, 9.0, -600, 120), "", -450, 0)
    wsat = node(mat, unreal.MaterialExpressionSaturate, -300, 0)
    link(wire, "", wsat, "")
    depth = node(mat, unreal.MaterialExpressionPixelDepth, -750, 260)
    far = mul(mat, depth, "", const(mat, 1.0 / 2500.0, -750, 360), "", -600, 280)
    fsat = node(mat, unreal.MaterialExpressionSaturate, -450, 280)
    link(far, "", fsat, "")
    op = lerp(mat, wsat, "", None, "", fsat, "", -150, 100, const_b=0.3)
    output(mul(mat, op, "", scalar(mat, "Opacity", 0.85, -300, 400), "", 0, 150), "", MP.MP_OPACITY)
    output(vector(mat, "Color", (0.16, 0.17, 0.18), -150, -200), "", MP.MP_BASE_COLOR)
    output(scalar(mat, "Rough", 0.5, -150, -80), "", MP.MP_ROUGHNESS)
    output(const(mat, 0.6, -150, -20), "", MP.MP_METALLIC)
    finish(mat)


def make_water():
    """Eau de la pluie (gerbes derrière les voitures, gouttes qui tombent) : translucide sans éclairage, bords adoucis.
    Données d'instance 0 = opacité de chaque bouffée (elle s'éteint en vieillissant)."""
    mat = material("M_GPM_Water")
    setp(mat, "shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    setp(mat, "blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    setp(mat, "two_sided", True)
    output(mul(mat, vector(mat, "Color", (0.78, 0.81, 0.85), -500, -200), "", scalar(mat, "Bright", 1.0, -500, -60), "", -250, -120),
           "", MP.MP_EMISSIVE_COLOR)
    fres = node(mat, unreal.MaterialExpressionFresnel, -900, 120, exponent=1.6)
    soft = node(mat, unreal.MaterialExpressionOneMinus, -750, 120)
    link(fres, "", soft, "")
    cd0 = node(mat, unreal.MaterialExpressionPerInstanceCustomData, -900, 300, data_index=0)
    a = mul(mat, soft, "", cd0, "", -600, 200)
    b = mul(mat, a, "", scalar(mat, "Opacity", 0.35, -750, 420), "", -450, 260)
    sat = node(mat, unreal.MaterialExpressionSaturate, -300, 260)
    link(b, "", sat, "")
    output(sat, "", MP.MP_OPACITY)
    finish(mat, instanced=True)


def main():
    log("version %d, projet %s" % (VERSION, PROJECT))
    textures = {}
    for file_name, asset_name, normal, linear, sky in [
        ("asphalte.jpg", "T_Asphalt", False, False, False),
        ("asphalte-normal.jpg", "T_Asphalt_N", True, False, False),
        ("herbe.jpg", "T_Grass", False, False, False),
        ("gravier.jpg", "T_Gravel", False, False, False),
        ("sable.jpg", "T_Sand", False, False, False),
        ("nuages.jpg", "T_Clouds", False, False, True),
        ("nuages-alpha.jpg", "T_CloudsA", False, True, True),
        # ciels photo (HDRI Poly Haven CC0, voir Textures/CREDITS.md)
        ("ciel-nuages.jpg", "T_Sky_Nuages", False, False, True),
        ("ciel-cumulus.jpg", "T_Sky_Cumulus", False, False, True),
        ("ciel-clair.jpg", "T_Sky_Clair", False, False, True),
        ("ciel-automne.jpg", "T_Sky_Automne", False, False, True),
        ("ciel-crepuscule.jpg", "T_Sky_Crepuscule", False, False, True),
        ("ciel-couvert.jpg", "T_Sky_Couvert", False, False, True),
        # façades (atlas dessinés sur l'enduit Poly Haven, murs-rideaux ambientCG, tuiles Poly Haven : voir CREDITS.md)
        ("facade-ancien.png", "T_Facade_Ancien", False, False, False),
        ("facade-moderne.png", "T_Facade_Moderne", False, False, False),
        ("verre-clair.jpg", "T_Verre_Clair", False, False, False),
        ("verre-sombre.jpg", "T_Verre_Sombre", False, False, False),
        ("tuiles.jpg", "T_Tuiles", False, False, False),
    ]:
        try:
            textures[asset_name] = import_texture(file_name, asset_name, normal, linear, sky)
        except Exception:
            fail("texture %s : %s" % (asset_name, traceback.format_exc()))
    for fn, args in [(make_lit, ()), (make_ground, (textures.get("T_Asphalt"), textures.get("T_Asphalt_N"))), (make_inst, ()),
                     (make_sky, ()), (make_clouds, (textures.get("T_Clouds"), textures.get("T_CloudsA"))), (make_sky_photo, (textures.get("T_Sky_Nuages"), textures.get("T_Sky_Couvert"))), (make_fence, ()), (make_water, ()),
                     (make_decor, (textures.get("T_Facade_Ancien"), textures.get("T_Facade_Moderne"), textures.get("T_Verre_Clair"),
                                   textures.get("T_Verre_Sombre"), textures.get("T_Tuiles")))]:
        try:
            fn(*args)
        except Exception:
            fail("%s : %s" % (fn.__name__, traceback.format_exc()))
    stamp_dir = os.path.join(PROJECT, "Content", "GPM")
    os.makedirs(stamp_dir, exist_ok=True)
    with open(os.path.join(stamp_dir, "assets-v%d.txt" % VERSION), "w") as f:
        f.write("erreurs : %d\n" % len(errors))
        for e in errors:
            f.write(e + "\n")
    log("terminé, %d erreur(s)" % len(errors))


main()
