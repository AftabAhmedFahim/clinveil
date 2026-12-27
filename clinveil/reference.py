"""Reference tables: expected lab units, unit conversions, drug brands and known ingredients.

Taken from the codes and drug names in the Coherent Data Set, plus common metformin
brands. These are the tables to edit when a new lab, unit or drug appears.
"""

from typing import Callable

UnitConverter = Callable[[float], float]

# Canonical unit -> LOINC codes (and Synthea score codes) reported in that unit.
_CODES_BY_UNIT: dict[str, str] = {
    "mg/dL": (
        "17861-6 18262-6 19123-9 1975-2 20505-4 2085-9 2093-3 2160-0 2339-0 2345-7 "
        "2571-8 3094-0 38483-4 42719-5 49765-1 5792-7 5797-6 5804-0 6299-2"
    ),
    "%": (
        "10230-1 19926-5 20570-8 2502-3 2708-6 30385-9 4544-3 4548-4 59576-9 66519-0 "
        "66524-0 66529-9 66534-9 77606-2 788-0"
    ),
    "kU/L": (
        "6075-6 6082-2 6085-5 6095-4 6106-9 6158-0 6189-5 6206-7 6246-3 6248-9 6273-7 "
        "6276-0 6833-8 6844-5 7258-7"
    ),
    "mmol/L": "2028-9 20565-8 2069-3 2075-0 2823-3 2947-0 2951-2 33037-3 6298-4",
    "fL": "21000-5 30428-7 32207-3 32623-1 787-2",
    "g/dL": "10834-0 1751-7 2885-2 718-7 786-4",
    "U/L": "1742-6 1920-8 6768-6",
    "cm": "33728-7 8302-2 9843-4",
    "{#}": "85343-2 85344-0 85352-3",
    "{nominal}": "5811-5 75443-2 84215-3",
    "{score}": "72106-8 72514-3 QOLS",
    "/min": "8867-4 9279-1",
    "10*3/uL": "6690-2 777-3",
    "10*6/uL": "26453-1 789-8",
    "K/uL": "26464-8 26515-7",
    "a": "DALY QALY",
    "kg": "29463-7 74006-8",
    "mm[Hg]": "8462-4 8480-6",
    "ng/mL": "2857-1 57905-2",
    "pg/mL": "33762-6 89579-7",
    "ug/dL": "2498-4 2500-7",
    "units": "71970-8 71972-4",
    "Cel": "8310-5",
    "kg/m2": "39156-5",
    "mL/min/{1.73_m2}": "33914-3",
    "m[IU]/L": "3016-3",
    "mg/g": "14959-1",
    "mm": "33756-8",
    "ng/dl": "3024-7",
    "pH": "5803-2",
    "pg": "785-6",
    "ug/L": "2276-4",
    "{T-score}": "38265-5",
    "{count}": "46240-8",
}

# Known lab code -> the one unit its values are stored in.
EXPECTED_UNITS: dict[str, str] = {
    code: unit for unit, codes in _CODES_BY_UNIT.items() for code in codes.split()
}


# Known lab code -> other labels for the same unit. Only the label changes, never the number.
EQUIVALENT_UNITS: dict[str, frozenset[str]] = {
    "1742-6": frozenset({"[iU]/L"}),  # ALT: [iU] and U both mean international units
    "1920-8": frozenset({"[iU]/L"}),  # AST
    "6768-6": frozenset({"[iU]/L"}),  # alkaline phosphatase
    # eGFR: this code is by definition "per 1.73 m2", and the rows labelled mL/min
    # are described as "Glomerular filtration rate/1.73 sq M.predicted".
    "33914-3": frozenset({"mL/min"}),
}

# Known lab code -> {other accepted unit: converter that changes the number}.
# A unit that is not expected, equivalent or convertible is rejected as `unknown_unit`.
UNIT_CONVERSIONS: dict[str, dict[str, UnitConverter]] = {
    "4548-4": {"mmol/mol": lambda x: 0.09148 * x + 2.152},  # HbA1c, IFCC -> NGSP
    "10834-0": {"g/L": lambda x: x / 10.0},  # globulin
    "2885-2": {"g/L": lambda x: x / 10.0},  # total protein
}

# Two labs whose unit label contradicts the number. Both rules are our inference.
# Globulin is normally about 2-3.5 g/dL (20-35 g/L), so "g/L" below 10 is really g/dL.
GLOBULIN_LOINC = "10834-0"
GLOBULIN_RELABEL_BELOW = 10.0
# Total protein is normally about 6-8 g/dL (60-80 g/L), so "g/dL" from 20 up is really g/L.
TOTAL_PROTEIN_LOINC = "2885-2"
TOTAL_PROTEIN_RESCALE_FROM = 20.0

# Plausible value ranges applied after conversion to the expected unit.
PLAUSIBLE_RANGES: dict[str, tuple[float, float]] = {
    "4548-4": (2.0, 25.0),  # HbA1c (%)
}

# Codes whose text value is a whole recording (ECG signal or image), not a result.
# Each one is unique, so it could identify a patient. The row is kept without it.
WAVEFORM_CODES: frozenset[str] = frozenset({"29303009"})

# Brand names whose descriptions may omit the generic ingredient names.
BRAND_INGREDIENTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("jolivette", ("norethindrone",)),
    ("camila", ("norethindrone",)),
    ("errin", ("norethindrone",)),
    ("natazia", ("estradiol valerate", "dienogest")),
    ("yaz", ("drospirenone", "ethinyl estradiol")),
    ("levora", ("levonorgestrel", "ethinyl estradiol")),
    ("seasonique", ("levonorgestrel", "ethinyl estradiol")),
    ("trinessa", ("norgestimate", "ethinyl estradiol")),
    ("ortho tri-cyclen", ("norgestimate", "ethinyl estradiol")),
    ("norinyl", ("norethindrone", "mestranol")),
    ("estrostep fe", ("norethindrone acetate", "ethinyl estradiol", "ferrous fumarate")),
    ("mirena", ("levonorgestrel",)),
    ("kyleena", ("levonorgestrel",)),
    ("liletta", ("levonorgestrel",)),
    ("nuvaring", ("etonogestrel", "ethinyl estradiol")),
    ("verzenio", ("abemaciclib",)),
    ("pulmozyme", ("dornase alfa",)),
    # Metformin, alone and in combinations.
    ("glucophage", ("metformin",)),
    ("fortamet", ("metformin",)),
    ("glumetza", ("metformin",)),
    ("riomet", ("metformin",)),
    ("glycomet", ("metformin",)),
    ("siofor", ("metformin",)),
    ("diabex", ("metformin",)),
    ("diaformin", ("metformin",)),
    ("janumet", ("sitagliptin", "metformin")),
    ("jentadueto", ("linagliptin", "metformin")),
    ("kombiglyze", ("saxagliptin", "metformin")),
    ("kazano", ("alogliptin", "metformin")),
    ("invokamet", ("canagliflozin", "metformin")),
    ("synjardy", ("empagliflozin", "metformin")),
    ("xigduo", ("dapagliflozin", "metformin")),
    ("segluromet", ("ertugliflozin", "metformin")),
    ("trijardy", ("empagliflozin", "linagliptin", "metformin")),
    ("qternmet", ("dapagliflozin", "saxagliptin", "metformin")),
    ("eucreas", ("vildagliptin", "metformin")),
    ("galvumet", ("vildagliptin", "metformin")),
    ("galvus met", ("vildagliptin", "metformin")),
    ("actoplus met", ("pioglitazone", "metformin")),
    ("avandamet", ("rosiglitazone", "metformin")),
    ("glucovance", ("glyburide", "metformin")),
    ("metaglip", ("glipizide", "metformin")),
    ("prandimet", ("repaglinide", "metformin")),
)

# Generic names we recognise. A drug outside this list is kept but flagged `unmapped_drug`.
_GENERIC_NAMES = (
    "acetaminophen, albuterol, alendronic acid, alfentanil, allopurinol, alteplase, "
    "amiodarone, amlodipine, amoxicillin, ampicillin, aspirin, astemizole, atomoxetine, "
    "atorvastatin, atropine, calcium, captopril, carbamazepine, carvedilol, cefaclor, "
    "cefuroxime, cetirizine, chlorpheniramine, cholecalciferol, ciprofloxacin, cisplatin, "
    "clavulanate, clonazepam, clopidogrel, colchicine, cyclophosphamide, cyclosporine, "
    "desflurane, dextromethorphan, diazepam, digoxin, diphenhydramine, docetaxel, "
    "donepezil, doxorubicin, doxycycline, doxylamine, duloxetine, epinephrine, "
    "epirubicin, epoetin alfa, etoposide, exemestane, fentanyl, ferrous sulfate, "
    "fexofenadine, fluoxetine, fluticasone propionate, fulvestrant, furosemide, "
    "galantamine, heparin, hyaluronidase-oysk, hydrochlorothiazide, hydrocodone, "
    "hydrocortisone, ibuprofen, insulin human, insulin human isophane, insulin lispro, "
    "isoflurane, letrozole, leucovorin, leuprolide, levothyroxine, liraglutide, "
    "lisinopril, loratadine, losartan, medroxyprogesterone, memantine, meperidine, "
    "metformin, methotrexate, methylphenidate, midazolam, milnacipran, morphine, "
    "naproxen, neratinib, nicotine, nitrofurantoin, nitroglycerin, norelgestromin, "
    "norethynodrel, ondansetron, oxaliplatin, oxycodone, paclitaxel, palbociclib, "
    "pancreatin, penicillin g, penicillin v, phenazopyridine, piperacillin, prednisone, "
    "pregabalin, propofol, remifentanil, ribociclib, rocuronium, sacubitril, salmeterol, "
    "sertraline, simvastatin, sodium chloride, sufentanil, tacrine, tamoxifen, "
    "tazobactam, terfenadine, trastuzumab, valsartan, verapamil, vitamin b12, vitamin k, "
    "warfarin, zoledronic acid"
)
KNOWN_INGREDIENTS: frozenset[str] = frozenset(_GENERIC_NAMES.split(", ")) | frozenset(
    name for _, names in BRAND_INGREDIENTS for name in names
)
