"""
CRÉA · Couverture portfolio · Typographie éclatée en 3D
Cinema 4D 2024 · Extensions > Gestionnaire de scripts > Python

CE QUE FAIT LE SCRIPT
1. Construit chaque ligne en lettres séparées (spline Texte + Extrusion par lettre),
   en gardant le crénage exact de la police.
2. Éclate les lettres de façon contrôlée : décalage vertical, profondeur, inclinaison.
   L'ordre de lecture est conservé, chaque mot reste lisible.
3. Applique deux matériaux : violet dominant, rouge sur les lettres entre crochets.
4. Range tout dans un Neutre "TYPO_PORTFOLIO", calé sur le Neutre "ANCRE_TYPO" s'il existe.
5. Relancer le script remplace le bloc précédent. Ctrl+Z annule tout en une fois.

PRÉPARATION DANS LA SCÈNE (2 minutes, une seule fois)
1. Matériaux : renomme tes deux matériaux existants "Violet" et "Rouge".
   Le script les réutilise, donc teinte et brillance identiques au C et au é.
2. Polices : crée deux splines Texte (Splines > Texte).
   Nomme la première "POLICE_TITRE" et choisis la police du C.
   Nomme la seconde "POLICE_TEXTE" et choisis la police de "réa".
   Les splines ne sortent pas au rendu, tu peux les laisser dans la scène.
3. Position : crée un Neutre nommé "ANCRE_TYPO". En vue caméra, place le à gauche,
   sur la ligne de base de "réa". Son échelle règle la taille de tout le bloc.
"""

import math
import random

import c4d


# ======================================================================
# 1. RÉGLAGES : tout se règle ici
# ======================================================================

# Lignes de texte, de haut en bas.
# Les lettres entre crochets sortent en rouge : "D[E]SIGN" met le E en rouge.
# hauteur    : corps du texte en cm (taille de police dans C4D)
# interligne : distance en cm entre la ligne de base précédente et celle ci
# approche   : espace ajouté entre les lettres, en cm (approche de groupe)
# police     : "titre" ou "texte", renvoie aux gabarits POLICE_TITRE et POLICE_TEXTE
# eclat      : intensité de l'éparpillement pour cette ligne (0 = lettres alignées)
LIGNES = [
    {"texte": "D[E]SIGN",               "hauteur": 120.0, "interligne": 0.0,  "approche": 6.0, "police": "titre", "eclat": 1.0},
    {"texte": "Dir[e]ction artistique", "hauteur": 34.0,  "interligne": 74.0, "approche": 1.5, "police": "texte", "eclat": 0.45},
    {"texte": "Graphist[e] senior",     "hauteur": 34.0,  "interligne": 48.0, "approche": 1.5, "police": "texte", "eclat": 0.45},
]

# Éparpillement
ECLATEMENT = 1.0      # multiplicateur global : 0 aligné, 1 recommandé, 2 très éclaté
GRAINE = 7            # change ce nombre pour une autre variante avec les mêmes réglages
AMPLITUDE_Y = 0.10    # décalage vertical maximum, en fraction de la hauteur du texte
AMPLITUDE_Z = 0.60    # décalage en profondeur maximum, en fraction de la hauteur
ROTATION_Z = 7.0      # inclinaison maximum dans le plan du texte, en degrés
ROTATION_Y = 14.0     # pivot maximum autour de l'axe vertical, en degrés (montre les flancs)
AVANCEE_ROUGE = 0.35  # les lettres rouges avancent vers la caméra, en fraction de la hauteur

# Volume
PROFONDEUR = 0.12     # épaisseur d'extrusion, en fraction de la hauteur du texte
ANGLE_COURBES = 4.0   # finesse des courbes en degrés (plus petit = plus lisse, plus lourd)

# Noms utilisés dans la scène
NOM_GROUPE = "TYPO_PORTFOLIO"
NOM_ANCRE = "ANCRE_TYPO"
GABARITS_POLICE = {"titre": "POLICE_TITRE", "texte": "POLICE_TEXTE"}
MATERIAU_VIOLET = "Violet"
MATERIAU_ROUGE = "Rouge"

# Couleurs de secours en sRGB 0 à 255, utilisées seulement si les matériaux n'existent pas.
# Le rouge reste sous 255 pour garder du modelé à la lumière.
VIOLET_RVB = (126, 52, 118)
ROUGE_RVB = (228, 18, 28)


# ======================================================================
# 2. OUTILS
# ======================================================================

def parser_texte(brut):
    """Retire les crochets. Renvoie le texte propre et, pour chaque caractère
    visible (hors espaces), True s'il doit sortir en rouge."""
    propre, rouges = [], []
    rouge = False
    for ch in brut:
        if ch == "[":
            rouge = True
            continue
        if ch == "]":
            rouge = False
            continue
        propre.append(ch)
        if not ch.isspace():
            rouges.append(rouge)
    return "".join(propre), rouges


def mediane(valeurs):
    v = sorted(valeurs)
    n = len(v)
    if n == 0:
        return 0.0
    if n % 2:
        return v[n // 2]
    return 0.5 * (v[n // 2 - 1] + v[n // 2])


def matrice_globale(obj):
    """Matrice globale calculée par la hiérarchie, valable hors document."""
    m = obj.GetMl()
    parent = obj.GetUp()
    while parent is not None:
        m = parent.GetMl() * m
        parent = parent.GetUp()
    return m


def parcourir(obj):
    """Tous les objets d'une branche, enfants compris."""
    while obj is not None:
        yield obj
        yield from parcourir(obj.GetDown())
        obj = obj.GetNext()


def lire_police(doc, nom):
    """Lit la police d'une spline Texte gabarit. None si absente."""
    gabarit = doc.SearchObject(nom)
    if gabarit is None:
        return None
    try:
        return gabarit[c4d.PRIM_TEXT_FONT]
    except Exception:
        return None


def couleur_scene(doc, rvb):
    """Convertit une couleur sRGB 0 à 255 dans l'espace de rendu de la scène.
    En gestion OCIO (défaut de C4D 2024), les valeurs sont stockées en ACEScg linéaire."""
    r, g, b = [c / 255.0 for c in rvb]
    try:
        ocio = doc[c4d.DOCUMENT_COLOR_MANAGEMENT] == c4d.DOCUMENT_COLOR_MANAGEMENT_OCIO
    except Exception:
        ocio = False
    if not ocio:
        return c4d.Vector(r, g, b)

    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = lin(r), lin(g), lin(b)
    # sRGB linéaire vers ACEScg (matrice standard, adaptation Bradford D65 vers D60)
    return c4d.Vector(
        0.61319 * r + 0.33951 * g + 0.04737 * b,
        0.07021 * r + 0.91634 * g + 0.01345 * b,
        0.02062 * r + 0.10957 * g + 0.86961 * b,
    )


def obtenir_materiau(doc, nom, rvb, crees):
    """Réutilise le matériau de la scène s'il existe, sinon en crée un."""
    mat = doc.SearchMaterial(nom)
    if mat is not None:
        return mat
    mat = c4d.BaseMaterial(c4d.Mmaterial)
    mat.SetName(nom)
    mat[c4d.MATERIAL_COLOR_COLOR] = couleur_scene(doc, rvb)
    doc.InsertMaterial(mat)
    doc.AddUndo(c4d.UNDOTYPE_NEWOBJ, mat)
    crees.append(nom)
    return mat


def regler_extrusion(ext, profondeur):
    """Extrusion le long de Z sur la profondeur voulue.
    C4D 2024 : Direction = Absolue, puis vecteur Mouvement."""
    direction = getattr(c4d, "EXTRUDEOBJECT_DIRECTION", None)
    absolue = getattr(c4d, "EXTRUDEOBJECT_DIRECTION_ABSOLUTE", None)
    if direction is not None and absolue is not None:
        ext[direction] = absolue
    ext[c4d.EXTRUDEOBJECT_MOVE] = c4d.Vector(0, 0, profondeur)


# ======================================================================
# 3. LETTRES SÉPARÉES AVEC LE CRÉNAGE DE LA POLICE
# ======================================================================

def lettres_separees(texte, hauteur, approche, police):
    """Crée une spline Texte avec l'option Lettres séparées, la convertit
    (Objet courant) dans un document temporaire, puis renvoie une liste de
    lettres triées de gauche à droite. Chaque lettre est centrée sur son axe."""
    spl = c4d.BaseObject(c4d.Osplinetext)
    spl[c4d.PRIM_TEXT_TEXT] = texte
    spl[c4d.PRIM_TEXT_HEIGHT] = hauteur
    spl[c4d.PRIM_TEXT_HSPACING] = approche
    spl[c4d.PRIM_TEXT_SEPARATE] = True
    if police is not None:
        spl[c4d.PRIM_TEXT_FONT] = police

    temp = c4d.documents.BaseDocument()
    temp.InsertObject(spl)
    res = c4d.utils.SendModelingCommand(
        c4d.MCOMMAND_CURRENTSTATETOOBJECT, [spl],
        c4d.MODELINGCOMMANDMODE_ALL, c4d.BaseContainer(), temp)
    if not res or not isinstance(res, list):
        return []
    racine = res[0]

    splines = [o for o in parcourir(racine.GetDown())
               if isinstance(o, c4d.SplineObject) and o.GetPointCount() > 0]
    if not splines and isinstance(racine, c4d.SplineObject) and racine.GetPointCount() > 0:
        splines = [racine]

    lettres = []
    for s in splines:
        m = matrice_globale(s)
        pts = [m * p for p in s.GetAllPoints()]
        xs = [p.x for p in pts]
        ys = [p.y for p in pts]
        centre = c4d.Vector(0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.0)

        lettre = s.GetClone()
        # La lettre garde sa forme mais son axe passe au centre de son dessin :
        # les rotations se font autour de la lettre et non du début du mot.
        lettre.SetMl(c4d.utils.MatrixMove(-centre) * m)
        lettre[c4d.SPLINEOBJECT_INTERPOLATION] = c4d.SPLINEOBJECT_INTERPOLATION_ADAPTIVE
        lettre[c4d.SPLINEOBJECT_ANGLE] = math.radians(ANGLE_COURBES)

        lettres.append({"spline": lettre, "centre": centre, "xmin": min(xs), "ymin": min(ys)})

    lettres.sort(key=lambda l: l["xmin"])
    return lettres


# ======================================================================
# 4. CONSTRUCTION D'UNE LIGNE
# ======================================================================

def construire_ligne(cfg, police, mat_violet, mat_rouge, rng, y_base):
    texte, rouges = parser_texte(cfg["texte"])
    h = float(cfg["hauteur"])
    k = ECLATEMENT * float(cfg.get("eclat", 1.0))

    ligne = c4d.BaseObject(c4d.Onull)
    ligne.SetName("Ligne " + texte)
    ligne.SetRelPos(c4d.Vector(0, y_base, 0))

    lettres = lettres_separees(texte, h, float(cfg.get("approche", 0.0)), police)
    if not lettres:
        return ligne, "%s : conversion impossible, ligne vide" % texte

    visibles = [ch for ch in texte if not ch.isspace()]
    correspondance = len(visibles) == len(lettres)
    gauche = min(l["xmin"] for l in lettres)
    ligne_de_base = mediane([l["ymin"] for l in lettres])

    for i, l in enumerate(lettres):
        est_rouge = correspondance and rouges[i]
        nom = visibles[i] if correspondance else str(i + 1)

        ext = c4d.BaseObject(c4d.Oextrude)
        ext.SetName("%02d %s" % (i + 1, nom))
        regler_extrusion(ext, PROFONDEUR * h)
        l["spline"].SetName(nom)
        l["spline"].InsertUnder(ext)

        # Éparpillement contrôlé : tirages reproductibles grâce à la GRAINE
        dy = rng.uniform(-1.0, 1.0) * AMPLITUDE_Y * h * k
        dz = rng.uniform(-1.0, 1.0) * AMPLITUDE_Z * h * k
        rz = math.radians(rng.uniform(-1.0, 1.0) * ROTATION_Z * k)
        ry = math.radians(rng.uniform(-1.0, 1.0) * ROTATION_Y * k)
        if est_rouge:
            dz -= AVANCEE_ROUGE * h * k  # Z négatif = vers la caméra dans l'axe par défaut

        ext.SetRelPos(c4d.Vector(l["centre"].x - gauche, l["centre"].y - ligne_de_base + dy, dz))
        ext.SetRelRot(c4d.Vector(ry, 0.0, rz))  # ordre H, P, B

        tag = ext.MakeTag(c4d.Ttexture)
        tag[c4d.TEXTURETAG_MATERIAL] = mat_rouge if est_rouge else mat_violet

        ext.InsertUnderLast(ligne)

    info = "%s : %d lettres" % (texte, len(lettres))
    if not correspondance:
        info += " (attention : %d caractères attendus, couleurs rouges ignorées)" % len(visibles)
    return ligne, info


# ======================================================================
# 5. PROGRAMME PRINCIPAL
# ======================================================================

def main():
    doc = c4d.documents.GetActiveDocument()
    rng = random.Random(GRAINE)
    rapport = []

    doc.StartUndo()

    crees = []
    mat_violet = obtenir_materiau(doc, MATERIAU_VIOLET, VIOLET_RVB, crees)
    mat_rouge = obtenir_materiau(doc, MATERIAU_ROUGE, ROUGE_RVB, crees)

    polices = {cle: lire_police(doc, nom) for cle, nom in GABARITS_POLICE.items()}
    for cle, nom in GABARITS_POLICE.items():
        if polices[cle] is None:
            rapport.append("Gabarit %s absent : police de secours utilisée" % nom)
    # Si un seul gabarit existe, il sert aux deux niveaux
    if polices["titre"] is None:
        polices["titre"] = polices["texte"]
    if polices["texte"] is None:
        polices["texte"] = polices["titre"]

    # Placement : l'ancre gagne, sinon la position du bloc précédent, sinon l'origine
    ancien = doc.SearchObject(NOM_GROUPE)
    ancre = doc.SearchObject(NOM_ANCRE)
    if ancre is not None:
        mg = ancre.GetMg()
    elif ancien is not None:
        mg = ancien.GetMg()
    else:
        mg = c4d.Matrix()
        rapport.append("Neutre %s absent : bloc posé à l'origine" % NOM_ANCRE)

    if ancien is not None:
        doc.AddUndo(c4d.UNDOTYPE_DELETEOBJ, ancien)
        ancien.Remove()

    groupe = c4d.BaseObject(c4d.Onull)
    groupe.SetName(NOM_GROUPE)

    y = 0.0
    for cfg in LIGNES:
        y -= float(cfg.get("interligne", 0.0))
        police = polices.get(cfg.get("police", "texte"))
        ligne, info = construire_ligne(cfg, police, mat_violet, mat_rouge, rng, y)
        ligne.InsertUnderLast(groupe)
        rapport.append(info)

    doc.InsertObject(groupe)
    groupe.SetMg(mg)
    doc.AddUndo(c4d.UNDOTYPE_NEWOBJ, groupe)
    doc.EndUndo()

    doc.SetActiveObject(groupe)
    c4d.EventAdd()

    if crees:
        rapport.append("Matériaux créés (introuvables dans la scène) : " + ", ".join(crees))
    rapport.append("Graine %d, éclatement %.2f" % (GRAINE, ECLATEMENT))
    message = "\n".join(rapport)
    print(message)
    c4d.gui.MessageDialog(message)


if __name__ == "__main__":
    main()
