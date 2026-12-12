"""
CRÉA · Couverture portfolio · Rendu studio
Cinema 4D 2024 sans Redshift · Extensions > Script Manager > Python

CE QUE FAIT LE SCRIPT
1. Éteint tes lumières actuelles sans les supprimer (coche rouge, réversible).
2. Pose un éclairage studio neutre, calé automatiquement sur tes objets et ta caméra :
   lumière principale douce en haut à gauche avec ombres, débouchage à droite,
   contre jour derrière pour détacher les tranches des lettres.
3. Habille le Backdrop d'un gris clair mat et neutre : fini le voile rose.
4. Règle le rendu : moteur Physique, Illumination globale, Occlusion ambiante,
   sortie PNG 16 bits (supprime les bandes dans le dégradé du fond).
5. Relancer le script remplace l'éclairage studio. Cmd+Z annule tout en une fois.
"""

import c4d


# ======================================================================
# 1. RÉGLAGES
# ======================================================================

# Règle tout l'éclairage d'un coup : 0.8 plus sombre, 1.2 plus clair
EXPOSITION = 1.0

# Lumières, positionnées par rapport à la largeur totale de ta composition.
# cote      : position latérale vue de la caméra (négatif = gauche, positif = droite)
# hauteur   : position au dessus du centre des objets
# face      : positif = côté caméra, négatif = derrière les objets
# taille    : côté de la lumière surfacique (plus grand = ombres plus douces)
# intensite : 1.0 = 100 %
# ombres    : True pour des ombres surfaciques douces
LUMIERES = [
    {"nom": "Principale",  "cote": -0.70, "hauteur": 0.90, "face": 0.80,  "taille": 0.60, "intensite": 0.95, "ombres": True},
    {"nom": "Debouchage",  "cote": 1.00,  "hauteur": 0.30, "face": 0.70,  "taille": 0.80, "intensite": 0.30, "ombres": False},
    {"nom": "Contre_jour", "cote": 0.40,  "hauteur": 0.80, "face": -0.60, "taille": 0.50, "intensite": 0.60, "ombres": False},
]

# Gris du fond en sRGB 0 à 255 (255 = blanc). 210 donne un gris très clair une fois éclairé.
GRIS_FOND = 210

ETEINDRE_LUMIERES_EXISTANTES = True
REGLER_LE_RENDU = True

NOM_GROUPE = "ECLAIRAGE_STUDIO"
NOM_MATERIAU_FOND = "Fond_Studio"
MOT_BACKDROP = "backdrop"

# Objets ignorés pour mesurer la composition (fond, caméras, etc.)
MOTS_EXCLUS = ("backdrop", "fond", "floor", "sky", "ciel", "cyclo", "camera", "caméra")
TYPES_EXCLUS = {getattr(c4d, n) for n in ("Olight", "Ocamera", "Osky", "Ofloor", "Obackground",
                                          "Oforeground", "Oenvironment") if hasattr(c4d, n)}


# ======================================================================
# 2. OUTILS
# ======================================================================

def parcourir(obj):
    """Tous les objets d'une branche, enfants compris."""
    while obj is not None:
        yield obj
        yield from parcourir(obj.GetDown())
        obj = obj.GetNext()


def dans_groupe(obj, nom):
    p = obj
    while p is not None:
        if p.GetName() == nom:
            return True
        p = p.GetUp()
    return False


def nom_exclu(obj):
    """Vrai si l'objet ou un de ses parents porte un nom de fond, de caméra, etc."""
    p = obj
    while p is not None:
        nom = p.GetName().lower()
        if any(m in nom for m in MOTS_EXCLUS):
            return True
        p = p.GetUp()
    return False


def est_actif(obj):
    """Faux si l'objet ou un parent est désactivé ou caché au rendu."""
    p = obj
    while p is not None:
        try:
            if p[c4d.ID_BASEOBJECT_VISIBILITY_RENDER] == c4d.MODE_OFF:
                return False
        except Exception:
            pass
        if (p.GetInfo() & c4d.OBJECT_GENERATOR) and not p.GetDeformMode():
            return False
        p = p.GetUp()
    return True


def branche_polygones(obj, niveau):
    while obj is not None and niveau < 30:
        if contient_polygones(obj, niveau + 1):
            return True
        if branche_polygones(obj.GetDown(), niveau + 1):
            return True
        obj = obj.GetNext()
    return False


def contient_polygones(obj, niveau=0):
    """Vrai si l'objet est un maillage ou un générateur qui produit des polygones."""
    if niveau > 30:
        return False
    if isinstance(obj, c4d.PolygonObject) and obj.GetPolygonCount() > 0:
        return True
    for cache in (obj.GetDeformCache(), obj.GetCache()):
        if cache is not None and branche_polygones(cache, niveau + 1):
            return True
    return False


def boite_composition(doc):
    """Boîte englobante, en coordonnées monde, de tous les objets visibles de la composition."""
    mini = maxi = None
    for obj in parcourir(doc.GetFirstObject()):
        if obj.GetType() in TYPES_EXCLUS or dans_groupe(obj, NOM_GROUPE) or nom_exclu(obj):
            continue
        if not est_actif(obj) or not contient_polygones(obj):
            continue
        mg, mp, rad = obj.GetMg(), obj.GetMp(), obj.GetRad()
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    p = mg * (mp + c4d.Vector(sx * rad.x, sy * rad.y, sz * rad.z))
                    if mini is None:
                        mini, maxi = c4d.Vector(p.x, p.y, p.z), c4d.Vector(p.x, p.y, p.z)
                    else:
                        mini = c4d.Vector(min(mini.x, p.x), min(mini.y, p.y), min(mini.z, p.z))
                        maxi = c4d.Vector(max(maxi.x, p.x), max(maxi.y, p.y), max(maxi.z, p.z))
    return mini, maxi


def axes_camera(doc, centre):
    """Repère horizontal vu de la caméra de rendu : avant (vers la caméra), haut, droite."""
    avant = c4d.Vector(0, 0, -1)
    try:
        bd = doc.GetRenderBaseDraw()
        cam = bd.GetSceneCamera(doc) if bd is not None else None
        if cam is not None:
            v = cam.GetMg().off - centre
            v.y = 0.0
            if v.GetLength() > 1e-3:
                avant = v.GetNormalized()
    except Exception:
        pass
    haut = c4d.Vector(0, 1, 0)
    regard = -avant
    droite = c4d.Vector(haut.y * regard.z - haut.z * regard.y,
                        haut.z * regard.x - haut.x * regard.z,
                        haut.x * regard.y - haut.y * regard.x)
    return avant, haut, droite.GetNormalized()


# ======================================================================
# 3. ÉCLAIRAGE
# ======================================================================

def eteindre_lumieres(doc, rapport):
    eteintes = []
    for obj in parcourir(doc.GetFirstObject()):
        if obj.GetType() != c4d.Olight or dans_groupe(obj, NOM_GROUPE):
            continue
        try:
            if obj[c4d.ID_BASEOBJECT_GENERATOR_FLAG]:
                doc.AddUndo(c4d.UNDOTYPE_CHANGE_SMALL, obj)
                obj[c4d.ID_BASEOBJECT_GENERATOR_FLAG] = False
                eteintes.append(obj.GetName())
        except Exception:
            pass
    if eteintes:
        rapport.append("Lumières éteintes (coche rouge, réversible) : " + ", ".join(eteintes))


def creer_lumiere(cfg, centre, largeur, avant, haut, droite):
    lum = c4d.BaseObject(c4d.Olight)
    lum.SetName(cfg["nom"])
    lum[c4d.LIGHT_TYPE] = c4d.LIGHT_TYPE_AREA
    lum[c4d.LIGHT_COLOR] = c4d.Vector(1.0, 1.0, 1.0)  # neutre : la couleur vient des matériaux
    lum[c4d.LIGHT_BRIGHTNESS] = cfg["intensite"] * EXPOSITION
    lum[c4d.LIGHT_SHADOWTYPE] = c4d.LIGHT_SHADOWTYPE_AREA if cfg["ombres"] else c4d.LIGHT_SHADOWTYPE_NONE
    lum[c4d.LIGHT_DETAILS_FALLOFF] = c4d.LIGHT_DETAILS_FALLOFF_NONE
    cote = cfg["taille"] * largeur
    lum[c4d.LIGHT_AREADETAILS_SIZEX] = cote
    lum[c4d.LIGHT_AREADETAILS_SIZEY] = cote

    pos = (centre
           + droite * (cfg["cote"] * largeur)
           + haut * (cfg["hauteur"] * largeur)
           + avant * (cfg["face"] * largeur))
    lum.SetAbsPos(pos)
    lum.SetAbsRot(c4d.utils.VectorToHPB(centre - pos))  # la lumière vise le centre des objets
    return lum


# ======================================================================
# 4. FOND ET RENDU
# ======================================================================

def habiller_fond(doc, rapport):
    fond = next((o for o in parcourir(doc.GetFirstObject())
                 if MOT_BACKDROP in o.GetName().lower()), None)
    if fond is None:
        rapport.append("Aucun objet Backdrop trouvé : fond inchangé")
        return

    mat = doc.SearchMaterial(NOM_MATERIAU_FOND)
    if mat is None:
        mat = c4d.BaseMaterial(c4d.Mmaterial)
        mat.SetName(NOM_MATERIAU_FOND)
        g = GRIS_FOND / 255.0  # gestion des couleurs Basic : valeur lue comme sRGB
        mat[c4d.MATERIAL_COLOR_COLOR] = c4d.Vector(g, g, g)
        try:  # mat : on retire la brillance par défaut
            for i in reversed(range(mat.GetReflectionLayerCount())):
                mat.RemoveReflectionLayerIndex(i)
        except Exception:
            pass
        doc.InsertMaterial(mat)
        doc.AddUndo(c4d.UNDOTYPE_NEWOBJ, mat)

    deja = any(t.GetType() == c4d.Ttexture and t[c4d.TEXTURETAG_MATERIAL] == mat
               for t in fond.GetTags())
    if not deja:
        tag = fond.MakeTag(c4d.Ttexture)
        tag[c4d.TEXTURETAG_MATERIAL] = mat
        doc.AddUndo(c4d.UNDOTYPE_NEWOBJ, tag)
    rapport.append("Fond : matériau %s appliqué sur %s" % (NOM_MATERIAU_FOND, fond.GetName()))


def activer_videopost(rd, type_id):
    vp = rd.GetFirstVideoPost()
    while vp is not None and vp.GetType() != type_id:
        vp = vp.GetNext()
    if vp is None:
        vp = c4d.documents.BaseVideoPost(type_id)
        rd.InsertVideoPost(vp)
    try:
        vp.DelBit(c4d.BIT_VPDISABLED)
    except Exception:
        pass
    return vp


def regler_rendu(doc, rapport):
    rd = doc.GetActiveRenderData()
    doc.AddUndo(c4d.UNDOTYPE_CHANGE, rd)
    rd[c4d.RDATA_RENDERENGINE] = c4d.RDATA_RENDERENGINE_PHYSICAL
    activer_videopost(rd, c4d.VPxmbsampler)           # moteur Physique
    activer_videopost(rd, c4d.VPglobalillumination)   # lumière qui rebondit
    activer_videopost(rd, c4d.VPambientocclusion)     # ombres de contact
    rd[c4d.RDATA_FORMAT] = c4d.FILTER_PNG
    rd[c4d.RDATA_FORMATDEPTH] = c4d.RDATA_FORMATDEPTH_16
    rapport.append("Rendu : Physique, Illumination globale, Occlusion ambiante, PNG 16 bits")


# ======================================================================
# 5. PROGRAMME PRINCIPAL
# ======================================================================

def main():
    doc = c4d.documents.GetActiveDocument()
    rapport = []

    mini, maxi = boite_composition(doc)
    if mini is None:
        c4d.gui.MessageDialog("Aucun objet visible trouvé : rien n'a été modifié.")
        return
    centre = (mini + maxi) * 0.5
    dim = maxi - mini
    largeur = max(dim.x, dim.y, dim.z, 1.0)
    avant, haut, droite = axes_camera(doc, centre)

    doc.StartUndo()

    ancien = doc.SearchObject(NOM_GROUPE)
    if ancien is not None:
        doc.AddUndo(c4d.UNDOTYPE_DELETEOBJ, ancien)
        ancien.Remove()

    if ETEINDRE_LUMIERES_EXISTANTES:
        eteindre_lumieres(doc, rapport)

    groupe = c4d.BaseObject(c4d.Onull)
    groupe.SetName(NOM_GROUPE)
    for cfg in LUMIERES:
        creer_lumiere(cfg, centre, largeur, avant, haut, droite).InsertUnderLast(groupe)
    doc.InsertObject(groupe)
    doc.AddUndo(c4d.UNDOTYPE_NEWOBJ, groupe)
    rapport.append("Éclairage studio : %d lumières, composition de %.0f cm de large"
                   % (len(LUMIERES), largeur))

    habiller_fond(doc, rapport)
    if REGLER_LE_RENDU:
        regler_rendu(doc, rapport)

    doc.EndUndo()
    c4d.EventAdd()

    message = "\n".join(rapport)
    print(message)
    c4d.gui.MessageDialog(message)


if __name__ == "__main__":
    main()
