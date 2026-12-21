"""v14 copy of lexicon.py (unit words from UNITS.csv). Word lists for recipe_language_id.py (PO 22 Nov: language of a recipe from (a) measurements, (b) foods,
(c) script, (d) language of the whole string, (e) whether all strings share one language).

Only words that a reader takes as one language are listed. A word that is also an English recipe word
("pour", "per", "sale", "in", "of", "air") is left out of the foreign lists. A word shared by several
foreign languages ("de", "con") is listed for each; it scores every one of them.
Languages are ISO 639-1 codes, the same codes fastText (input/lid.176.bin) returns.
"""

# ---- (a) measurement words -------------------------------------------------------------------------
# g, kg, ml, l, cl are metric and shared: they score no language.
import os as _os
import sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
# v14 (CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md 3.2, 4.2): the unit words come from UNITS.csv, the rows with
# language_reader=yes (phase5/units.py is not imported). Same shapes as phase5/units.py gave:
# CASED_UNITS {word: (languages)} (rows with cased=yes), EN_UNITS {word} (language en), FOREIGN_UNITS {lang: "w w"}.
from phase5.helper_lists import UNITS_CSV as _UNITS_CSV, read_rows as _read_rows  # noqa: E402


def _unit_tables():
    cased, en, foreign = {}, set(), {}
    for r in _read_rows(_UNITS_CSV):
        w = ' '.join((r.get('word') or '').split())
        lang = (r.get('language') or '').strip()
        if not w or (r.get('language_reader') or '').strip().lower() != 'yes':
            continue
        if (r.get('cased') or '').strip() == 'yes':
            cased[w] = tuple(dict.fromkeys(cased.get(w, ()) + (lang,)))
        elif lang == 'en':
            en.add(w.lower())
        elif lang and lang != 'ALL':
            foreign.setdefault(lang, []).append(w.lower())
    return cased, en, {l: ' '.join(dict.fromkeys(ws)) for l, ws in foreign.items()}


CASED_UNITS, EN_UNITS, FOREIGN_UNITS = _unit_tables()

import re as _re

# French spoon abbreviations: c. à s. / c.à.s / c.s. / c.c. / c à table / c. à thé / cs / cc after a number
PATTERNS = (
    (_re.compile(r"\bc\.?\s?à\.?\s?(?:s|c|soupe|café|thé|table)\b\.?", _re.I), ("fr",)),
    (_re.compile(r"\bc\.\s?[sc]\.", _re.I), ("fr",)),
    (_re.compile(r"(?<=\d)\s?(?:cs|cc|càs|càc)\b"), ("fr",)),
)
# elision before a word: d'ail, l'huile, qu'il, dell'olio
ELISION = _re.compile(r"\b(?:d|l|qu|dell|dall|nell|sull|all)['’](?=[^\W\d_])", _re.I)
ELISION_LANGS = ("fr", "it", "ca")

# case-sensitive tokens: German / Dutch spoon abbreviations written in capitals
# CASED_UNITS: phase5/units.py

# FOREIGN_UNITS: phase5/units.py

# ---- (d) function and preparation words ------------------------------------------------------------
EN_WORDS = set("""
and with without for the into plus about chopped sliced diced minced grated shredded ground fresh freshly
finely roughly coarsely thinly thickly large small medium peeled seeded cored crushed melted softened
divided optional taste room temperature packed whole halved quartered cut drained rinsed cooked uncooked
dried frozen thawed beaten lightly more needed serving garnish juice zest leaves extra virgin unsalted
salted boneless skinless lean purpose brown white black red green yellow sugar salt pepper flour water
oil eggs egg milk cream cheese onion onions garlic lemon lemons lime limes chicken beef pork broth stock
vinegar honey rice beans potatoes potato carrots carrot celery parsley cilantro ginger powder cinnamon
nutmeg seeds baking soda yeast vanilla extract almonds walnuts nuts apple apples bread crumbs breadcrumbs
sweet sour hot cold warm cup heavy sour toasted roasted fried boiled mashed sifted at least such as
chilled stalk stalks med sprinkle teaspoon each other also if you like your favorite store bought homemade
""".split())

FOREIGN_WORDS = {
    "de": """und oder mit für fuer frisch frische frischer frischen gehackt gehackte gehackter gehackten gewürfelt
             gewürfelte gerieben geriebene geriebener geriebenen geschält geschälte getrocknet getrocknete
             gemahlen gemahlener gemahlene kleine kleiner kleinen große großer großen grosse etwas nach belieben
             zum zur vom von aus ohne evtl eventuell weich weiche kalte heiß heisses geschmolzen geschmolzene
             feine grob gekocht gekochte halbiert gehäuft gestrichen stücke einige sowie zimmerwarm dünn des der
             dem das ein eine einer einem einen salz pfeffer zucker mehl milch eier ei zwiebel zwiebeln knoblauch
             wasser sahne öl oel zitrone saft gemüsebrühe""",
    "nl": """en met voor zonder vers verse gehakt gesneden fijngesneden geraspt geraspte gemalen grof fijn fijne
             kleine grote groot naar smaak een het van ongeveer gesmolten gekookt gekookte optioneel halve rijpe
             ui uien zout peper suiker bloem melk eieren boter knoflook water olie citroen sap""",
    "fr": """et ou avec sans du des de la le les au aux un une frais fraîche fraiche haché hachée hachées hachés
             émincé émincée râpé râpée coupé coupée coupés en dés moulu moulue petits gros grosse environ
             facultatif morceaux ramolli entier entière finement mûr mûre sel poivre sucre farine lait oeufs
             œufs beurre oignon oignons ail eau huile citron jus""",
    "es": """y con sin para de del la las los al picado picada picados picadas fresco fresca frescos rallado
             rallada molido molida cortado cortada en trozos cubitos gusto opcional grande grandes pequeño
             pequeña mediano mediana maduro madura una uno unos unas cocido cocida derretida finamente sal
             pimienta azúcar azucar harina leche huevo huevos mantequilla cebolla ajo agua aceite limón jugo""",
    "it": """e con senza di del della dei delle il gli la fresco fresca tritato tritata tritati grattugiato
             grattugiata macinato tagliato tagliata piccolo piccola grande un uno una facoltativo circa maturi
             pepe zucchero farina latte uova burro cipolla aglio acqua olio limone succo""",
    "pt": """e com sem para de do da dos das picado picada fresco ralado ralada moído moída cortado em cubos
             gosto opcional grande pequeno pequena médio média uma um cozido derretida aproximadamente sopa chá
             sal pimenta açúcar farinha leite ovo ovos manteiga cebola alho água azeite limão suco""",
    "sv": """och eller med utan till för färsk färska hackad hackade riven rivna finhackad malen mald smält efter
             smak ett liten stor stora salt peppar socker mjöl mjölk ägg smör lök vitlök vatten olja citron""",
    "da": """og eller med uden til frisk friske hakket hakkede revet efter smag lille store salt peber sukker mel
             mælk æg smør løg hvidløg vand olie citron""",
    "no": """og eller med uten til fersk ferske hakket revet etter smak liten store salt pepper sukker mel melk egg
             smør løk hvitløk vann olje sitron""",
    "pl": """lub ze bez do na świeży świeże posiekany posiekana starty starta mielony drobno według uznania smaku
             około sól pieprz cukier mąka mleko jajka jajko masło cebula czosnek woda olej cytryna""",
    "cs": """nebo bez na čerstvý nasekaný nastrouhaný mletý podle chuti asi sůl pepř cukr mouka mléko vejce máslo
             cibule česnek voda olej citron""",
    "sl": """ali brez za svež sveža sesekljan sesekljana nariban narezan narezana mlet po okusu približno sol poper
             sladkor moka mleko jajce jajca maslo čebula česen voda olje limona""",
    "hr": """ili sa bez za svježi svježe sjeckani naribani mljeveni po ukusu oko sol papar šećer brašno mlijeko
             jaja jaje maslac luk češnjak voda ulje limun""",
    "ro": """și sau cu fără pentru de proaspăt proaspătă tocat tocată rasă măcinat după gust gustul
             aproximativ sare piper zahăr făină lapte ou ouă unt ceapă usturoi apă ulei lămâie suc""",
    "hu": """és vagy nélkül friss apróra vágott reszelt őrölt ízlés szerint kb darab só bors cukor liszt tej tojás
             vaj hagyma fokhagyma víz olaj citrom""",
    "fi": """ja tai tuore tuoretta hienonnettu raastettu jauhettu maun mukaan noin suola pippuri sokeri vehnäjauho
             maito kananmuna voi sipuli valkosipuli vesi öljy sitruuna""",
    "tr": """ve veya ile yarım taze doğranmış rendelenmiş öğütülmüş isteğe bağlı göre kadar tuz karabiber şeker un
             süt yumurta tereyağı soğan sarımsak su yağ limon""",
    "id": """dan atau untuk dengan tanpa yang potong cincang iris haluskan parut secukupnya sesuai selera bawang
             putih merah garam minyak santan daun cabai cabe kecap telur tepung bubuk gula""",
    "ms": """dan atau untuk dengan tanpa yang potong cincang hiris kisar secukupnya bawang putih merah garam minyak
             santan daun cili kicap telur tepung serbuk gula""",
    "ca": """amb sense de picat picada ratllat fresc fresca gust sal pebre sucre farina llet ou ous mantega ceba
             aigua oli llimona""",
    "vi": """và hoặc với muối đường tiêu tỏi hành nước dầu""",
}

# ---- accents that point to a language (weak: "jalapeño", "crème fraîche" occur in English lines) -----
DIACRITICS = {
    "de": "äöüß", "nl": "ë", "fr": "àâçéèêëîïôûùœ", "es": "ñáéíóú¿¡", "it": "àèéìòù", "pt": "ãõáâêçó",
    "sv": "åäö", "da": "æøå", "no": "æøå", "pl": "ąćęłńśźż", "cs": "čďěňřšťůž", "sl": "čšž", "hr": "čćđšž",
    "ro": "ăâîșțşţ", "hu": "őűáéíóöü", "fi": "äö", "tr": "çğışöü",
    "vi": "ơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹđ",
}

# ---- (c) scripts ------------------------------------------------------------------------------------
# (code, first, last). Kana before Han: Japanese text mixes both.
SCRIPTS = (
    ("ja", 0x3040, 0x30FF), ("ko", 0xAC00, 0xD7AF), ("ko", 0x1100, 0x11FF), ("zh", 0x4E00, 0x9FFF),
    ("ru", 0x0400, 0x04FF), ("el", 0x0370, 0x03FF), ("he", 0x0590, 0x05FF), ("ar", 0x0600, 0x06FF),
    ("ar", 0x0750, 0x077F), ("hi", 0x0900, 0x097F), ("bn", 0x0980, 0x09FF), ("pa", 0x0A00, 0x0A7F),
    ("gu", 0x0A80, 0x0AFF), ("ta", 0x0B80, 0x0BFF), ("te", 0x0C00, 0x0C7F), ("kn", 0x0C80, 0x0CFF),
    ("ml", 0x0D00, 0x0D7F), ("si", 0x0D80, 0x0DFF), ("th", 0x0E00, 0x0E7F), ("lo", 0x0E80, 0x0EFF),
    ("my", 0x1000, 0x109F), ("ka", 0x10A0, 0x10FF), ("am", 0x1200, 0x137F), ("km", 0x1780, 0x17FF),
    ("hy", 0x0530, 0x058F),
)

# language names in the reviewed word list -> ISO code (names with no fastText code are kept as written)
NAME_CODE = {
    "Dutch": "nl", "German": "de", "Spanish": "es", "French": "fr", "Japanese": "ja", "Slovenian": "sl",
    "Malay": "ms", "Italian": "it", "Romanian": "ro", "Swedish": "sv", "Urdu": "ur", "Czech": "cs",
    "Croatian": "hr", "Hindi": "hi", "Arabic": "ar", "Turkish": "tr", "Maori": "mi", "Portuguese": "pt",
    "Greek": "el", "Polish": "pl", "Indonesian": "id", "Russian": "ru", "Tagalog": "tl", "Bengali": "bn",
    "Catalan": "ca", "Danish": "da", "Chinese": "zh", "Finnish": "fi", "Vietnamese": "vi", "Estonian": "et",
    "Kannada": "kn", "Korean": "ko", "Latin": "la", "Punjabi": "pa", "Marathi": "mr", "Thai": "th",
    "Malayalam": "ml", "Hungarian": "hu", "Persian": "fa", "Tamil": "ta", "Ukrainian": "uk", "Afrikaans": "af",
    "Slovak": "sk", "Swahili": "sw", "Telugu": "te", "Nepali": "ne", "Icelandic": "is", "Maltese": "mt",
    "Azerbaijani": "az", "Uzbek": "uz", "Lao": "lo", "Yoruba": "yo",
}
