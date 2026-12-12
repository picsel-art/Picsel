"""
CRÉA · Couverture portfolio · Halo néon rouge sous les mots
Cinema 4D 2024 sans Redshift · Extensions > Script Manager > Python

CE QUE FAIT LE SCRIPT
1. Repère tes deux blocs de mots par leurs noms dans Objects :
   DA GRAPHISTE SENIOR d'un côté, Créa de l'autre.
2. Glisse sous chaque bloc une rangée de lumières rouges invisibles, au ras du sol,
   tournées vers le sol et la caméra : le sol s'allume en rouge au pied des lettres
   et s'éteint en douceur. Les faces avant des lettres ne reçoivent pas ce rouge,
   elles gardent leur violet ; seuls les rebonds teintent légèrement leur base.
3. Baisse l'éclairage studio pour que le halo ressorte (réglable, non cumulatif).
4. Relancer le script remplace le halo. Cmd+Z annule tout en une fois.
"""

import math

import c4d


# ======================================================================
# 1. RÉGLAGES
# ======================================================================

# Un bloc = les noms exacts des objets dans Objects (majuscules et accents compris).
# Un nom de groupe (GRAPHISTE, SENIOR) prend tout ce qui est visible dedans.
BLOCS = [
    ["D", "A", "GRAPHISTE", "SENIOR"],
    ["C", "r", "é", "a"],
]

COULEUR_NEON = (228, 18, 28)   # sRGB 0 à 255 : le rouge du é
INTENSITE_NEON = 1.5           # 1.0 = 100 %
PORTEE = 0.9                   # rayon du halo, en fraction de la hauteur du bloc
HAUTEUR_SOURCE = 0.08          # hauteur des lumières au dessus du sol, en fraction de la hauteur
INCLINAISON = 25.0             # degrés : bascule le halo vers la caméra pour qu'il se voie
ATTENUER_STUDIO = 0.7          # éclairage studio x 0.7 pour faire ressortir le néon (1 = inchangé)

NOM_GROUPE = "NEON_SOUS_MOTS"
NOM_STUDIO = "ECLAIRAGE_STUDIO"
ID_INTENSITE_ORIGINE = 1063821  # mémoire privée : intensité d'origine des lumières studio


# ======================================================================
# 2. OUTILS
# ======================================================================

def parcourir(obj):
    """Tous les objets d'une branche, enfants compris."""
    while obj is not None:
        yield obj
        yield from parcourir(obj.GetDown())
        obj = obj.GetNext()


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


def scalaire(a, b):
    return a.x * b.x + a.y * b.y + a.z * b.z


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


def coins(obj):
    mg, mp, rad = obj.GetMg(), obj.GetMp(), obj.GetRad()
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                yield mg * (mp + c4d.Vector(sx * rad.x, sy * rad.y, sz * rad.z))


def objets_du_bloc(doc, noms):
    """Objets visibles qui produisent des polygones, pour une liste de noms.
    Un même nom peut exister plusieurs fois : seules les copies actives comptent."""
    retenus, trouves = [], set()
    for obj in parcourir(doc.GetFirstObject()):
        if obj.GetName() not in noms:
            continue
        trouves.add(obj.GetName())
        for o in [obj] + list(parcourir(obj.GetDown())):
            if est_actif(o) and contient_polygones(o) and o not in retenus:
                retenus.append(o)
    return retenus, [n for n in noms if n not in trouves]


def mesurer(objets, avant, haut, droite):
    """Encombrement du bloc dans le repère caméra : (u droite, y hauteur, w profondeur)."""
    u, y, w = [], [], []
    for obj in objets:
        for p in coins(obj):
            u.append(scalaire(p, droite))
            y.append(p.y)
            w.append(scalaire(p, avant))
    return min(u), max(u), min(y), max(y), min(w), max(w)


# ======================================================================
# 3. HALO ET STUDIO
# ======================================================================

def regler_falloff(lum, rayon):
    """Atténuation linéaire : pleine puissance à la source, nulle au rayon."""
    lineaire = getattr(c4d, "LIGHT_DETAILS_FALLOFF_LINEAR", None)
    if lineaire is None:
        lineaire = getattr(c4d, "LIGHT_DETAILS_FALLOFF_INVERSESQUARE_CLAMPED", None)
    if lineaire is not None:
        lum[c4d.LIGHT_DETAILS_FALLOFF] = lineaire
    lum[c4d.LIGHT_DETAILS_INNERDISTANCE] = 0.0
    lum[c4d.LIGHT_DETAILS_OUTERDISTANCE] = rayon


def creer_halo(index, mesure, avant, haut, droite):
    umin, umax, ymin, ymax, wmin, wmax = mesure
    hauteur = max(ymax - ymin, 1.0)
    largeur = max(umax - umin, 1.0)
    rayon = PORTEE * hauteur
    nombre = max(1, int(math.ceil(largeur / rayon)))
    segment = largeur / nombre
    profondeur = max(wmax - wmin, 0.15 * hauteur)
    w_centre = 0.5 * (wmin + wmax)
    y_source = ymin + HAUTEUR_SOURCE * hauteur

    a = math.radians(INCLINAISON)
    direction = haut * (-math.cos(a)) + avant * math.sin(a)
    rotation = c4d.utils.VectorToHPB(direction)
    couleur = c4d.Vector(*[c / 255.0 for c in COULEUR_NEON])  # gestion Basic : lu comme sRGB

    bloc = c4d.BaseObject(c4d.Onull)
    bloc.SetName("Halo bloc %d" % (index + 1))
    for i in range(nombre):
        lum = c4d.BaseObject(c4d.Olight)
        lum.SetName("Neon %d.%d" % (index + 1, i + 1))
        lum[c4d.LIGHT_TYPE] = c4d.LIGHT_TYPE_AREA
        lum[c4d.LIGHT_COLOR] = couleur
        lum[c4d.LIGHT_BRIGHTNESS] = INTENSITE_NEON
        lum[c4d.LIGHT_SHADOWTYPE] = c4d.LIGHT_SHADOWTYPE_NONE
        lum[c4d.LIGHT_AREADETAILS_SIZEX] = segment
        lum[c4d.LIGHT_AREADETAILS_SIZEY] = profondeur
        regler_falloff(lum, rayon)
        u = umin + segment * (i + 0.5)
        lum.SetAbsPos(droite * u + haut * y_source + avant * w_centre)
        lum.SetAbsRot(rotation)
        lum.InsertUnderLast(bloc)
    return bloc, nombre


def attenuer_studio(doc, rapport):
    studio = doc.SearchObject(NOM_STUDIO)
    if studio is None:
        return
    for lum in parcourir(studio.GetDown()):
        if lum.GetType() != c4d.Olight:
            continue
        doc.AddUndo(c4d.UNDOTYPE_CHANGE_SMALL, lum)
        bc = lum.GetDataInstance()
        origine = bc.GetFloat(ID_INTENSITE_ORIGINE, -1.0)
        if origine < 0:
            origine = lum[c4d.LIGHT_BRIGHTNESS]
            bc.SetFloat(ID_INTENSITE_ORIGINE, origine)
        lum[c4d.LIGHT_BRIGHTNESS] = origine * ATTENUER_STUDIO
    rapport.append("Éclairage studio réglé à %d %% de son intensité d'origine" % round(ATTENUER_STUDIO * 100))


# ======================================================================
# 4. PROGRAMME PRINCIPAL
# ======================================================================

def main():
    doc = c4d.documents.GetActiveDocument()
    rapport = []

    blocs = []
    for noms in BLOCS:
        objets, manquants = objets_du_bloc(doc, noms)
        if manquants:
            rapport.append("Introuvable dans Objects : " + ", ".join(manquants))
        if objets:
            blocs.append((noms, objets))
    if not blocs:
        c4d.gui.MessageDialog("Aucun bloc de mots trouvé : vérifie les noms dans BLOCS.\n" + "\n".join(rapport))
        return

    tous = [o for _, objets in blocs for o in objets]
    pts = [p for o in tous for p in coins(o)]
    centre = c4d.Vector(sum(p.x for p in pts) / len(pts),
                        sum(p.y for p in pts) / len(pts),
                        sum(p.z for p in pts) / len(pts))
    avant, haut, droite = axes_camera(doc, centre)

    doc.StartUndo()

    ancien = doc.SearchObject(NOM_GROUPE)
    if ancien is not None:
        doc.AddUndo(c4d.UNDOTYPE_DELETEOBJ, ancien)
        ancien.Remove()

    groupe = c4d.BaseObject(c4d.Onull)
    groupe.SetName(NOM_GROUPE)
    for i, (noms, objets) in enumerate(blocs):
        bloc, nombre = creer_halo(i, mesurer(objets, avant, haut, droite), avant, haut, droite)
        bloc.InsertUnderLast(groupe)
        rapport.append("Halo sous %s : %d lumières rouges" % (" ".join(noms), nombre))
    doc.InsertObject(groupe)
    doc.AddUndo(c4d.UNDOTYPE_NEWOBJ, groupe)

    if ATTENUER_STUDIO != 1.0:
        attenuer_studio(doc, rapport)

    doc.EndUndo()
    c4d.EventAdd()

    message = "\n".join(rapport)
    print(message)
    c4d.gui.MessageDialog(message)


if __name__ == "__main__":
    main()
