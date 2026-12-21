"""The one shared unit table (PO 26 Nov: "the one shared unit table with each word's standard unit and language").

Every measurement word the project knows, with its standard unit, its language(s) and which reader uses it:


  `UNIT_TABLE`: {(word, cased): {"standard": str | None, "languages": tuple, "readers": tuple}}
      cased = True for words matched with their capitals only (`EL`, `TL`: German / Dutch spoons).
      readers: "amount" = the amount reader maps the word to its standard unit (`STD_UNIT`, `std_unit()`, used by the
               loaders, the capture and Stage 7); "language" = the language reader counts the word as evidence of its
               language(s) (`recipe-language/lexicon.py`, `recipe_language_id.py`).

Derived from the table (and checked equal to the lists they replace, `phase5/test_units.py`):
  `STD_UNIT`        word -> standard unit for the amount reader (75 words, unchanged)
  `EN_UNITS`        English unit words the language reader counts
  `FOREIGN_UNITS`   {language: "word word ..."} non-English unit words the language reader counts (20 languages)
  `CASED_UNITS`     {word: languages} capitalised unit words the language reader counts

A standard unit is given to a foreign word when its meaning is one unit (`esslöffel` tbsp, `gousse` clove); a word
that names two units or none (`cuillère` spoon of either size, `qb` to taste, `kryddmått` 1 ml) has no standard.
Foreign words are not yet read as amounts: the amount reader's pattern (`phase5/lines.py` `UNITS`) and the template
checks' pattern (`phase4/page_lines.py` `UNITS`) are unchanged; reading these words as amounts changes which lines get
an amount and needs its own check run. `python -m phase5.units` prints the table as CSV.

Also here: `FRAC`, `std_unit(u)` (moved from phase5/lines.py 25 Nov). No file reads.
"""
from __future__ import annotations  # keep `str | None` importable on system Python 3.9 (PO 09-DEC)

FRAC = "½⅓⅔¼¾⅛⅜⅝⅞"

# ---- the amount reader's words (until 26 Nov the STD_UNIT dict; content unchanged) ----
_AMOUNT = {"c": "cup", "cup": "cup", "cups": "cup", "t": "tsp", "tsp": "tsp", "tsps": "tsp",
           "teaspoon": "tsp", "teaspoons": "tsp", "tbsp": "tbsp", "tbsps": "tbsp", "tbs": "tbsp",
           "tablespoon": "tbsp", "tablespoons": "tbsp", "tb": "tbsp", "tbl": "tbsp", "tbls": "tbsp", "oz": "oz",
           "ounce": "oz", "ounces": "oz", "lb": "lb", "lbs": "lb", "pound": "lb", "pounds": "lb", "g": "g",
           "gram": "g", "grams": "g", "kg": "kg", "kilogram": "kg", "kilograms": "kg", "ml": "ml",
           "ml di": "ml", "l": "l", "l di": "l", "liter": "l", "litre": "l", "liters": "l", "litres": "l",
           "qt": "qt", "qts": "qt", "quart": "qt", "quarts": "qt", "sachet": "sachet", "sachets": "sachet",
           "pkg": "package", "pkgs": "package", "package": "package", "packages": "package",
           "packet": "package", "packets": "package", "can": "can", "cans": "can", "tin": "can", "tins": "can",
           # MEASUREMENTS-TO-ADD-18NOV2026 (PO 18 Nov); keys are lowercased by std_unit()
           "el": "tbsp", "tl": "tsp", "päckchen": "package", "packchen": "package", "p": "package",
           "taza": "cup", "tazas": "cup",
           "cucharada": "tbsp", "cucharadas": "tbsp", "cucharadita": "tsp", "cucharaditas": "tsp",
           "rebanada": "slice", "rebanadas": "slice",
           "cucchiaio": "tbsp", "cucchiai": "tbsp", "cucchiaii": "tbsp", "cucchiaino": "tsp", "cucchiaini": "tsp",
           "botte": "bunch", "bottes": "bunch", "pouchette": "package", "pouchettes": "package"}
# language of the amount reader's non-English words (the rest are English or metric, which belong to no language)
_AMOUNT_LANG = {"el": ("de", "nl"), "tl": ("de", "nl"), "päckchen": ("de",), "packchen": ("de",), "p": ("de",),
                "taza": ("es",), "tazas": ("es",), "cucharada": ("es",), "cucharadas": ("es",),
                "cucharadita": ("es",), "cucharaditas": ("es",), "rebanada": ("es",), "rebanadas": ("es",),
                "cucchiaio": ("it",), "cucchiai": ("it",), "cucchiaii": ("it",), "cucchiaino": ("it",),
                "cucchiaini": ("it",), "ml di": ("it",), "l di": ("it",), "botte": ("fr",), "bottes": ("fr",),
                "pouchette": ("fr",), "pouchettes": ("fr",)}
_METRIC = {"g", "gram", "grams", "kg", "kilogram", "kilograms", "ml", "l", "liter", "litre", "liters", "litres"}

# ---- the language reader's English unit words (until 26 Nov recipe-language/lexicon.py EN_UNITS) ----
_EN_LANGUAGE = """
cup cups tsp tsps teaspoon teaspoons tbsp tbsps tbs tbl tblsp tablespoon tablespoons oz ounce ounces
lb lbs pound pounds pint pints quart quarts qt gallon gallons fl stick sticks inch inches pinch pinches
dash dashes can cans package packages pkg packet packets bunch bunches clove cloves slice slices sprig
sprigs handful jar jars bottle bottles piece pieces heaping level scant envelope envelopes container
""".split()
_EN_NOT_A_UNIT = {"heaping", "level", "scant", "fl"}          # size words; `fl` is half of `fl oz`

# ---- capitalised words (until 26 Nov lexicon.py CASED_UNITS) ----
_CASED = {"EL": (("de", "nl"), "tbsp"), "TL": (("de", "nl"), "tsp"), "Msp": (("de",), "pinch"),
          "Pck": (("de",), "package"), "Pkt": (("de",), "package"), "Stk": (("de",), "piece"),
          "ST": (("de",), "piece"), "Bd": (("de",), "bunch")}

# ---- the language reader's non-English unit words (until 26 Nov lexicon.py FOREIGN_UNITS), with standard units ----
# Per language, in the order of the old lists: "word=standard" or "word" (no single standard unit).
_FOREIGN = {
    "de": """essl=tbsp esslöffel=tbsp eßlöffel=tbsp teelöffel=tsp prise=pinch prisen=pinch bund=bunch becher=container
             päckchen=package pck=package pkt=package msp=pinch messerspitze=pinch
             zehe=clove zehen=clove stück=piece stk=piece dose=can dosen=can scheibe=slice scheiben=slice tasse=cup
             tassen=cup schuss=dash handvoll=handful gramm=g würfel=cube""",
    "nl": """eetlepel=tbsp eetlepels=tbsp theelepel=tsp theelepels=tsp snufje=pinch snuf=pinch teen=clove
             teentje=clove teentjes=clove blik=can blikje=can zakje=package
             takje=sprig takjes=sprig bosje=bunch plak=slice plakken=slice kopje=cup kopjes=cup mespunt=pinch
             scheutje=dash handje=handful stuks=piece""",
    "fr": """cuillère cuillères cuillere cuilleres càs=tbsp càc=tsp cac=tsp c.à.s=tbsp c.à.c=tsp pincée=pinch
             pincées=pinch pincee=pinch gousse=clove gousses=clove
             boîte=can tranche=slice tranches=slice tasse=cup tasses=cup verre=glass brin=sprig brins=sprig
             botte=bunch bouquet=bunch""",
    "es": """cucharada=tbsp cucharadas=tbsp cucharadita=tsp cucharaditas=tsp taza=cup tazas=cup pizca=pinch
             diente=clove dientes=clove lata=can latas=can sobre=sachet
             rama=sprig ramas=sprig rodaja=slice rodajas=slice vaso=glass puñado=handful chorrito=dash gramos=g
             litro=l litros=l""",
    "it": """cucchiaio=tbsp cucchiai=tbsp cucchiaino=tsp cucchiaini=tsp pizzico=pinch spicchio=clove spicchi=clove
             bicchiere=glass mazzetto=bunch fetta=slice fette=slice
             rametto=sprig rametti=sprig qb grammi=g ciuffo=bunch bustina=sachet""",
    "pt": """colher colheres xícara=cup xícaras=cup xicara=cup chávena=cup chávenas=cup pitada=pinch dente=clove
             dentes=clove pacote=package fatia=slice fatias=slice copo=glass
             ramo=bunch gramas=g""",
    "sv": """msk=tbsp tsk=tsp krm matsked=tbsp matskedar=tbsp tesked=tsp teskedar=tsp kryddmått nypa=pinch
             klyfta=clove klyftor=clove påse=package burk=can skiva=slice skivor=slice""",
    "da": """spsk=tbsp tsk=tsp knsp=pinch fed=clove dåse=can bundt=bunch skive=slice skiver=slice""",
    "no": """ss=tbsp spiseskje=tbsp teskje=tsp klype=pinch fedd=clove boks=can pakke=package""",
    "pl": """łyżka=tbsp łyżki=tbsp łyżek=tbsp łyżeczka=tsp łyżeczki=tsp szklanka=cup szklanki=cup szczypta=pinch
             ząbek=clove ząbki=clove opakowanie=package plaster=slice
             plastry=slice garść=handful""",
    "cs": """lžíce=tbsp lžička=tsp lžičky=tsp špetka=pinch stroužek=clove stroužky=clove hrnek=cup balení=package
             plátek=slice""",
    "sl": """žlica=tbsp žlice=tbsp žlici=tbsp žlička=tsp žličke=tsp žličk=tsp ščep=pinch strok=clove stroka=clove
             skodelica=cup skodelice=cup""",
    "hr": """žlica=tbsp žlice=tbsp žličica=tsp žličice=tsp prstohvat=pinch režanj=clove režnja=clove češanj=clove
             šalica=cup šalice=cup""",
    "ro": """lingură=tbsp linguri=tbsp linguriță=tsp lingurițe=tsp lingurita=tsp cană=cup căni=cup praf=pinch
             cățel=clove căței=clove catel=clove plic=sachet felie=slice felii=slice""",
    "hu": """evőkanál=tbsp ek=tbsp teáskanál=tsp tk=tsp csipet=pinch gerezd=clove csomag=package bögre=cup dkg""",
    "fi": """rkl=tbsp ruokalusikka=tbsp ruokalusikallinen=tbsp teelusikka=tsp teelusikallinen=tsp ripaus=pinch
             kynsi=clove pussi=package purkki=can""",
    "tr": """kaşığı kaşık bardağı=cup bardak=cup tutam diş=clove paket=package dilim=slice adet=piece""",
    "id": """sdm=tbsp sdt=tsp sendok siung=clove butir=piece batang=stalk lembar=sheet gelas=glass bungkus=package
             ruas genggam=handful ekor=piece sejumput=pinch""",
    "ms": """sudu besar kecil siung=clove biji=piece batang=stalk helai=sheet cawan=cup""",
    "ca": """cullerada=tbsp cullerades=tbsp culleradeta=tsp culleradetes=tsp pessic=pinch""",
}


def _build():
    table = {}

    def add(word, cased, standard, langs, reader):
        row = table.setdefault((word, cased), {"standard": standard, "languages": (), "readers": ()})
        if standard and not row["standard"]:
            row["standard"] = standard
        row["languages"] = tuple(dict.fromkeys(row["languages"] + tuple(langs)))
        if reader not in row["readers"]:
            row["readers"] = row["readers"] + (reader,)

    for w, s in _AMOUNT.items():
        add(w, False, s, _AMOUNT_LANG.get(w, () if w in _METRIC else ("en",)), "amount")
    for w in _EN_LANGUAGE:
        add(w, False, None if w in _EN_NOT_A_UNIT else _AMOUNT.get(w) or (w[:-1] if w.endswith("s") and len(w) > 3
            and w[:-1] in _EN_LANGUAGE else w), ("en",), "language")
    for w, (langs, s) in _CASED.items():
        add(w, True, s, langs, "language")
    for lang, text in _FOREIGN.items():
        for tok in text.split():
            w, _, s = tok.partition("=")
            add(w, False, s or None, (lang,), "language")
    return table


UNIT_TABLE = _build()

# ---- derived lists (each reader uses its own, exactly as before 26 Nov) ----
STD_UNIT = {w: r["standard"] for (w, cased), r in UNIT_TABLE.items() if "amount" in r["readers"] and not cased}
EN_UNITS = set(_EN_LANGUAGE)
CASED_UNITS = {w: langs for w, (langs, _) in _CASED.items()}
FOREIGN_UNITS = {lang: " ".join(t.partition("=")[0] for t in text.split()) for lang, text in _FOREIGN.items()}


def std_unit(u: str | None) -> str | None:
    """Standard unit form for comparison and nutrition; the unit as written is kept too."""
    if not u:
        return None
    if u.rstrip(".") == "T":                            # capital T is a tablespoon, lower case t a teaspoon (PO 04-NOV)
        return "tbsp"
    u = u.lower().rstrip(".")
    if u in STD_UNIT:
        return STD_UNIT[u]
    return u[:-1] if u.endswith("s") and len(u) > 3 else u


if __name__ == "__main__":
    import csv
    import sys
    w = csv.writer(sys.stdout)
    w.writerow(["word", "matched with capitals only", "standard unit", "languages", "readers"])
    for (word, cased), r in sorted(UNIT_TABLE.items(), key=lambda x: (x[1]["languages"][:1] or ("",), x[0][0])):
        w.writerow([word, "yes" if cased else "", r["standard"] or "", " ".join(r["languages"]),
                    " ".join(r["readers"])])
