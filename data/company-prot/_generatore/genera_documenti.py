"""Generate the non-Markdown documents of the fictitious company (DX400/DX600).

Every value comes from the vault notes or from the FACTS below, so the files
agree with each other and the golden questions can be checked against them.

Run from data/company-prot:
    uv run --with reportlab python _generatore/genera_documenti.py
"""

import json
import random
import re
from pathlib import Path

from docx import Document
from docx.shared import Pt
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent.parent
FONTS = Path("/System/Library/Fonts/Supplemental")
random.seed(42)  # same files on every run

pdfmetrics.registerFont(TTFont("Arial", FONTS / "Arial.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Bold", FONTS / "Arial Bold.ttf"))
pdfmetrics.registerFontFamily("Arial", normal="Arial", bold="Arial-Bold")
_base = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=_base["Heading1"], fontName="Arial-Bold", fontSize=16)
H2 = ParagraphStyle("h2", parent=_base["Heading2"], fontName="Arial-Bold", fontSize=13)
BODY = ParagraphStyle("body", parent=_base["BodyText"], fontName="Arial", fontSize=10, leading=14)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=9, leading=11)

# === Facts not present in the vault notes (the vault says "see the manual") ===

COMMON = {
    "alimentazione": "400 V ±10%, trifase, 50 Hz",
    "aria_nominale_bar": "6",
    "aria_min_bar": "5,5",
    "aria_max_bar": "7",
    "pressostato_aria_bar": "5",  # alarm 3510 below this
    "olio_idraulico": "ISO VG 46 tipo HM (DIN 51524-2 HLP 46)",
    "serbatoio_l": "40",
    "pressione_centralina_bar": "60",
    "soglia_3005_bar": "45",
    "temp_olio_max_c": "55",
    "soglia_3033_c": "60",
    "grasso_guide": "grasso al litio NLGI 2",
    "intervallo_guide_h": "500",
    "intervallo_filtro_idraulico_h": "2.000",
    "intervallo_filtro_aria_h": "2.000",
    "intervallo_olio_h": "5.000",  # Rev02 of the DX400 manual: 4.000
    "batteria_anni": "2",
    "lubrorefrigerante": "emulsione al 5-7%",
    "coppia_viti_pinza_nm": "49",
    "coppia_giunto_asse_x_nm": "35",
    "temp_cuscinetti_rodaggio_max_c": "45",
    "soglia_2040_c": "55",
    "batteria_nominale_v": "3,6",
    "soglia_4090_v": "3,0",
    "attesa_condensatori_min": "5",
}
DX400 = {
    "code": "MAN-400",
    "model": "DX400",
    "variant": "DX400-42",
    "magazzino": "24 posizioni (DX400-42: 42 posizioni)",
    "anno": "2021",
    "corse": "X 800 mm / Y 700 mm / Z 600 mm",
    "mandrino": "elettromandrino 12.000 rpm, 15 kW",
    "rpm_max": "12.000",
    "peso_pezzo": "400 kg",
    "peso_macchina": "7.800 kg",
    "potenza_installata": "32 kVA",
    "consumo_aria": "250 Nl/min",
    "precarica_z_bar": "90",
    "tiro_barra_kn": "18",
    "ricambio_mandrino": "PD-12010",
}
DX600 = {
    "code": "MAN-600",
    "model": "DX600",
    "variant": "DX600-60",
    "magazzino": "32 posizioni (DX600-60: 60 posizioni)",
    "anno": "2022",
    "corse": "X 1200 mm / Y 900 mm / Z 800 mm",
    "mandrino": "elettromandrino 15.000 rpm, 22 kW",
    "rpm_max": "15.000",
    "peso_pezzo": "600 kg",
    "peso_macchina": "11.500 kg",
    "potenza_installata": "45 kVA",
    "consumo_aria": "300 Nl/min",
    "precarica_z_bar": "110",
    "tiro_barra_kn": "25",
    "ricambio_mandrino": "PD-12011",
}


# === Helpers ===


def frontmatter(path: Path) -> tuple[dict[str, str], str]:
    text = path.read_text()
    _, fm, body = text.split("---", 2)
    fields = {}
    for line in fm.splitlines():
        if ":" in line and not line.startswith(" "):
            key, value = line.split(":", 1)
            fields[key.strip()] = value.split("#")[0].strip().strip('"')
    return fields, body


def section(body: str, heading: str) -> str:
    match = re.search(rf"## {re.escape(heading)}\n(.*?)(?=\n## |\Z)", body, re.S)
    text = match.group(1) if match else ""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"\[\[(?:[A-Z]+ - )?([^\]]+)\]\]", r"\1", text)  # wikilinks to plain names
    return re.sub(r"\s+", " ", text).strip()


def table(rows, widths, header=True):
    data = [[Paragraph(str(c), CELL) for c in row] for row in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6e6e6")))
    t.setStyle(TableStyle(style))
    return t


def pdf(path: Path, title: str, footer: str, story: list) -> None:
    def on_page(canvas, doc):
        canvas.setFont("Arial", 8)
        canvas.drawString(2 * cm, 1.2 * cm, footer)
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Pagina {doc.page}")

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(path), pagesize=A4, title=title, leftMargin=2 * cm, rightMargin=2 * cm
    )
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)


def xlsx_sheet(wb: Workbook, name: str, header: list[str], rows: list[list], first=False):
    ws = wb.active if first else wb.create_sheet()
    ws.title = name
    ws.append(header)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for row in rows:
        ws.append(row)
    for col in ws.columns:
        width = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[col[0].column_letter].width = min(max(width + 2, 10), 60)
    return ws


# === Machine manuals (PDF, common to levels 1 and 2) ===


def machine_manual(m: dict, revision: str, date: str, olio_h: str, previous: str) -> list:
    c = COMMON
    s = [
        Paragraph(f"{m['model']} — Manuale di uso e manutenzione", H1),
        Paragraph(
            f"Codice documento {m['code']} · Revisione {revision} · Data {date}<br/>"
            f"Centro di lavoro CNC 5 assi, controllo CNC-GX. Valido per {m['model']} e {m['variant']}.",
            BODY,
        ),
        Spacer(1, 12),
        Paragraph("Storico revisioni", H2),
        Paragraph(previous, BODY),
        Paragraph("1. Dati tecnici", H2),
        table(
            [
                ["Caratteristica", "Valore"],
                ["Anno di introduzione", m["anno"]],
                ["Corse", m["corse"]],
                ["Tavola", "birotativa, asse C continuo (360°) + asse B ±110°"],
                ["Mandrino", m["mandrino"]],
                ["Magazzino utensili", m["magazzino"]],
                ["Peso massimo pezzo su pallet", m["peso_pezzo"]],
                ["Peso macchina", m["peso_macchina"]],
                ["Alimentazione elettrica", c["alimentazione"]],
                ["Potenza installata", m["potenza_installata"]],
                [
                    "Aria compressa",
                    f"{c['aria_nominale_bar']} bar nominali (minimo {c['aria_min_bar']} bar, "
                    f"massimo {c['aria_max_bar']} bar), consumo {m['consumo_aria']}",
                ],
                [
                    "Centralina idraulica",
                    f"serbatoio {c['serbatoio_l']} litri, pressione di esercizio "
                    f"{c['pressione_centralina_bar']} bar",
                ],
            ],
            [6 * cm, 11 * cm],
        ),
        Paragraph("2. Sicurezza", H2),
        Paragraph(
            "Prima di qualunque intervento di manutenzione aprire il sezionatore generale e "
            "bloccarlo con il lucchetto personale (procedura di blocco e cartellinatura). Dopo "
            f"l'apertura del sezionatore attendere almeno {c['attesa_condensatori_min']} minuti "
            "prima di accedere al quadro elettrico: i condensatori degli azionamenti restano carichi.",
            BODY,
        ),
        Paragraph(
            "Gli elementi della catena di sicurezza (funghi di emergenza, barriere fotoelettriche, "
            "finecorsa delle porte) non devono mai essere esclusi, ponticellati o bypassati, "
            "neppure temporaneamente. In caso di emergenza non resettabile individuare e risolvere "
            "la causa tramite la pagina diagnostica degli ingressi di sicurezza del CNC-GX.",
            BODY,
        ),
        Paragraph("3. Lubrificanti e fluidi", H2),
        table(
            [
                ["Utilizzo", "Prodotto", "Quantità"],
                ["Centralina idraulica", c["olio_idraulico"], f"{c['serbatoio_l']} litri"],
                ["Guide lineari e pattini assi X/Y/Z", c["grasso_guide"], "secondo i punti di ingrassaggio"],
                ["Lubrorefrigerante", c["lubrorefrigerante"], "secondo l'impianto"],
            ],
            [5 * cm, 8 * cm, 4 * cm],
        ),
        Paragraph(
            "Non miscelare oli idraulici di tipo diverso nel serbatoio, anche per un semplice "
            "rabbocco.",
            BODY,
        ),
        PageBreak(),
        Paragraph("4. Piano di manutenzione", H2),
        Paragraph("Gli intervalli sono espressi in ore di funzionamento macchina.", BODY),
        table(
            [
                ["Intervallo", "Intervento", "Ricambio"],
                ["Ogni turno", "Controllo livello olio idraulico (tra MIN e MAX dell'indicatore)", "—"],
                ["Ogni turno", f"Controllo pressione aria al manometro: {c['aria_nominale_bar']} bar", "—"],
                ["Settimanale", "Scarico condensa del filtro aria compressa", "—"],
                [f"{c['intervallo_guide_h']} ore", f"Lubrificazione guide lineari con {c['grasso_guide']}", "—"],
                [f"{c['intervallo_filtro_idraulico_h']} ore", "Sostituzione filtro idraulico in linea", "PD-15040"],
                [f"{c['intervallo_filtro_aria_h']} ore", "Sostituzione filtro aria compressa", "PD-16040"],
                [
                    f"{olio_h} ore",
                    f"Sostituzione completa olio centralina ({c['serbatoio_l']} litri) e filtro idraulico",
                    "PD-15040",
                ],
                ["Annuale", "Pulizia scambiatore di calore della centralina idraulica", "—"],
                ["Annuale", "Verifica precarica accumulatore di bilanciamento asse Z", "—"],
                [
                    f"Ogni {c['batteria_anni']} anni",
                    "Sostituzione batteria tampone encoder, a macchina accesa",
                    "PD-17025",
                ],
            ],
            [3 * cm, 10.5 * cm, 3.5 * cm],
        ),
        Paragraph("5. Valori di taratura", H2),
        table(
            [
                ["Grandezza", "Valore nominale", "Soglia di allarme"],
                [
                    "Pressione aria compressa",
                    f"{c['aria_nominale_bar']} bar (max {c['aria_max_bar']} bar)",
                    f"sotto {c['pressostato_aria_bar']} bar: allarme 3510",
                ],
                [
                    "Pressione centralina idraulica",
                    f"{c['pressione_centralina_bar']} bar",
                    f"sotto {c['soglia_3005_bar']} bar: allarme 3005",
                ],
                [
                    "Temperatura olio idraulico",
                    f"fino a {c['temp_olio_max_c']} °C",
                    f"oltre {c['soglia_3033_c']} °C: allarme 3033",
                ],
                ["Precarica accumulatore bilanciamento asse Z", f"{m['precarica_z_bar']} bar (azoto)", "—"],
                ["Forza di tiro barra serraggio utensile", f"{m['tiro_barra_kn']} kN", "—"],
                [
                    "Tensione batteria tampone encoder",
                    f"{c['batteria_nominale_v']} V",
                    f"sotto {c['soglia_4090_v']} V: allarme 4090",
                ],
            ],
            [6.5 * cm, 5 * cm, 5.5 * cm],
        ),
        Paragraph("6. Coppie di serraggio", H2),
        table(
            [
                ["Collegamento", "Coppia"],
                ["Viti di fissaggio pinza di bloccaggio tavola rotativa (M10, classe 10.9)", f"{c['coppia_viti_pinza_nm']} Nm"],
                ["Viti del giunto motore-vite asse X", f"{c['coppia_giunto_asse_x_nm']} Nm"],
            ],
            [12 * cm, 5 * cm],
        ),
        Paragraph("7. Rodaggio del mandrino dopo la sostituzione dei cuscinetti", H2),
        Paragraph(
            "Eseguire il rodaggio a regime crescente, 10 minuti per ogni gradino, fino al regime "
            f"massimo di {m['rpm_max']} rpm. Durante il rodaggio la temperatura dei cuscinetti "
            f"anteriori non deve superare {c['temp_cuscinetti_rodaggio_max_c']} °C; l'allarme 2040 "
            f"interviene oltre {c['soglia_2040_c']} °C. Gruppo mandrino di ricambio: "
            f"{m['ricambio_mandrino']}.",
            BODY,
        ),
    ]
    return s


def manuals() -> None:
    out = ROOT / "comuni-1-e-2" / "manuali"
    pdf(
        out / "MAN-400 - Manuale DX400 uso e manutenzione Rev03.pdf",
        "DX400 — Manuale di uso e manutenzione Rev03",
        "MAN-400 Rev03 — Documento interno",
        machine_manual(
            DX400, "03", "10/02/2025", COMMON["intervallo_olio_h"],
            "Rev03 (10/02/2025): aggiornato il piano di manutenzione del capitolo 4 e aggiunto il "
            "capitolo 6 sulle coppie di serraggio. Sostituisce la Rev02 del 15/03/2023.",
        ),
    )
    # Previous revision, kept apart: used to test that only the current one is answered from.
    pdf(
        ROOT / "versioni-precedenti" / "MAN-400 - Manuale DX400 uso e manutenzione Rev02.pdf",
        "DX400 — Manuale di uso e manutenzione Rev02",
        "MAN-400 Rev02 — Documento interno",
        machine_manual(DX400, "02", "15/03/2023", "4.000", "Rev02 (15/03/2023): prima edizione digitale."),
    )
    pdf(
        out / "MAN-600 - Manuale DX600 uso e manutenzione Rev02.pdf",
        "DX600 — Manuale di uso e manutenzione Rev02",
        "MAN-600 Rev02 — Documento interno",
        machine_manual(
            DX600, "02", "20/05/2025", COMMON["intervallo_olio_h"],
            "Rev02 (20/05/2025): aggiornato il piano di manutenzione del capitolo 4. Sostituisce la "
            "Rev01 del 2022.",
        ),
    )


# === CNC-GX alarm manual (PDF, level 1) ===

CLASS = {"bloccante": "A", "degradante": "B", "avviso": "C"}
POWER_ON = {"5001", "5090", "4055"}  # alarms that need the control switched off and on


def alarm_manual() -> None:
    rows = [["Codice", "Testo allarme", "Classe", "Reset", "Descrizione"]]
    for p in sorted((ROOT / "livello-1" / "40-Allarmi").glob("*.md")):
        fm, body = frontmatter(p)
        code = fm["codice_allarme"]
        name = p.stem.split(" - ", 2)[2]
        rows.append([
            code,
            name,
            CLASS[fm["gravita"]],
            "POWER ON" if code in POWER_ON else "RESET",
            section(body, "Significato"),
        ])
    story = [
        Paragraph("CNC-GX — Elenco allarmi CNC e PLC", H1),
        Paragraph("Codice documento MAN-900 · Revisione 05 · Data 01/06/2025", BODY),
        Paragraph(
            "Il manuale vale per tutte le macchine con controllo CNC-GX e architettura PLC-GX, "
            "indipendentemente dal modello.",
            BODY,
        ),
        Paragraph("1. Classi di allarme", H2),
        table(
            [
                ["Classe", "Effetto sulla macchina"],
                ["A", "Arresto immediato di assi e mandrino. Il ciclo non può ripartire."],
                ["B", "Arresto al termine del blocco di programma in corso."],
                ["C", "Solo messaggio a video, nessun arresto."],
            ],
            [3 * cm, 14 * cm],
        ),
        Paragraph("2. Reset", H2),
        Paragraph(
            "RESET: l'allarme si cancella con il tasto RESET dopo aver eliminato la causa. "
            "POWER ON: l'allarme si cancella solo spegnendo e riaccendendo il controllo, attendendo "
            "almeno 30 secondi a controllo spento.",
            BODY,
        ),
        Paragraph(
            "La soglia dell'errore di inseguimento degli assi lineari (allarmi 1021, 1034, 1045) è "
            "definita dal parametro P-2140, valore di fabbrica 1,0 mm. Il parametro può essere "
            "modificato solo dal costruttore.",
            BODY,
        ),
        Paragraph("3. Elenco allarmi", H2),
        table(rows, [1.5 * cm, 4 * cm, 1.4 * cm, 1.9 * cm, 8.2 * cm]),
    ]
    pdf(
        ROOT / "livello-1" / "manuali" / "MAN-900 - Manuale CNC-GX elenco allarmi Rev05.pdf",
        "CNC-GX — Elenco allarmi Rev05",
        "MAN-900 Rev05 — Documento interno",
        story,
    )


# === Supplier datasheet in English (PDF, common) ===


def datasheet() -> None:
    story = [
        Paragraph("Norvane Filtration Ltd — Technical Datasheet", H1),
        Paragraph("HF-250 high-capacity inline hydraulic filter element · Datasheet DS-15041 · Issue 4, 2024", BODY),
        Paragraph(
            "Customer part number: PD-15041 (DX400 / DX600 hydraulic power unit). "
            "Supplier part number: HF-250-10-N. Drop-in replacement for the standard element "
            "PD-15040 (HF-120-10-N): same housing, same filtration rating, twice the dirt holding "
            "capacity.",
            BODY,
        ),
        Paragraph("Technical data", H2),
        table(
            [
                ["Parameter", "HF-250 (PD-15041)", "HF-120 (PD-15040)"],
                ["Filtration rating", "10 µm absolute (β10 ≥ 200)", "10 µm absolute (β10 ≥ 200)"],
                ["Dirt holding capacity", "18 g", "9 g"],
                ["Nominal flow", "60 l/min", "60 l/min"],
                ["Maximum operating pressure", "210 bar", "210 bar"],
                ["Clogging indicator setting", "Δp 2.5 bar", "Δp 2.5 bar"],
                ["Bypass valve opening", "Δp 3.5 bar", "Δp 3.5 bar"],
                ["Operating temperature", "-10 °C to +100 °C", "-10 °C to +100 °C"],
                ["Seals", "NBR", "NBR"],
                ["Compatible fluids", "Mineral oils HM / HLP (ISO VG 22-68)", "Mineral oils HM / HLP (ISO VG 22-68)"],
            ],
            [6 * cm, 5.5 * cm, 5.5 * cm],
        ),
        Paragraph("Replacement", H2),
        Paragraph(
            "Replace the element when the clogging indicator trips or at the interval of the machine "
            "maintenance plan, whichever comes first. Recommended where fine particles (for example "
            "aluminium machining) shorten the life of the standard element. Do not clean or reuse "
            "elements: the filter media is not washable.",
            BODY,
        ),
        Paragraph("Storage", H2),
        Paragraph("Store in the original sealed bag, 5 °C to 40 °C. Shelf life: 5 years.", BODY),
    ]
    pdf(
        ROOT / "comuni-1-e-2" / "schede-fornitori" / "DS-15041 - Norvane HF-250 high capacity filter datasheet.pdf",
        "Norvane HF-250 datasheet",
        "DS-15041 Issue 4 — Norvane Filtration Ltd",
        story,
    )


# === Scanned daily checklist (image-only PDF, level 1) ===


def scanned_checklist() -> None:
    c = COMMON
    lines = [
        ("Checklist controllo di inizio turno — DX400 / DX600", 40, "bold"),
        ("Codice CHK-010 · Revisione A · Modulo da compilare a mano", 26, ""),
        ("", 20, ""),
        ("N.  Controllo                                   Valore atteso          OK  KO", 24, "mono"),
        ("1   Livello olio centralina idraulica           tra MIN e MAX          [ ] [ ]", 24, "mono"),
        (f"2   Pressione aria al manometro                 {c['aria_nominale_bar']} bar (min {c['aria_min_bar']})       [ ] [ ]", 24, "mono"),
        ("3   Prova funghi di emergenza                   arresto immediato      [ ] [ ]", 24, "mono"),
        ("4   Prova barriere fotoelettriche               arresto immediato      [ ] [ ]", 24, "mono"),
        ("5   Perdite olio visibili                       nessuna                [ ] [ ]", 24, "mono"),
        ("6   Concentrazione lubrorefrigerante            5-7% (rifrattometro)   [ ] [ ]", 24, "mono"),
        ("7   Pulizia trucioli zona tavola                eseguita               [ ] [ ]", 24, "mono"),
        ("", 20, ""),
        ("Se un controllo di sicurezza (punti 3 e 4) risulta KO la macchina", 26, ""),
        ("NON deve essere avviata: avvisare subito il capoturno.", 26, ""),
        ("Un KO sui punti 1, 2, 5, 6 va annotato e segnalato alla manutenzione", 26, ""),
        ("entro la fine del turno.", 26, ""),
        ("La checklist compilata si conserva in reparto per 12 mesi.", 26, ""),
        ("", 20, ""),
        ("Data ____________   Turno ______   Matricola macchina ______________", 26, ""),
        ("Firma operatore ______________________", 26, ""),
    ]
    fonts = {
        "bold": FONTS / "Arial Bold.ttf",
        "mono": FONTS / "Courier New.ttf",
        "": FONTS / "Arial.ttf",
    }
    width, height = 1654, 2339  # A4 at 200 dpi
    page = Image.new("L", (width, height), 250)
    draw = ImageDraw.Draw(page)
    y = 160
    for text, size, kind in lines:
        scale = 1.05 if kind == "mono" else 1.25  # monospace lines are the widest
        font = ImageFont.truetype(str(fonts[kind]), size * scale)
        assert draw.textlength(text, font=font) < width - 2 * 130, text  # stays on the page
        draw.text((130, y), text, fill=25, font=font)
        y += int(size * 1.25 * 1.6)
    # Scanner look: slight rotation, blur and speckle noise.
    page = page.rotate(0.8, resample=Image.BICUBIC, fillcolor=250, expand=False)
    page = page.filter(ImageFilter.GaussianBlur(0.7))
    pixels = page.load()
    for _ in range(25000):
        x, yy = random.randrange(width), random.randrange(height)
        pixels[x, yy] = random.choice((90, 160, 200))
    out = ROOT / "livello-1" / "scansioni" / "CHK-010 - Checklist inizio turno DX400-DX600 Rev A.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    page.convert("RGB").save(out, "PDF", resolution=200)


# === Spare parts office documents (level 2) ===

SUPPLIERS = ["F-101", "F-102", "F-117", "F-120", "F-133"]


def components() -> list[dict]:
    items = []
    for p in sorted((ROOT / "comuni-1-e-2" / "20-Componenti").glob("*.md")):
        fm, body = frontmatter(p)
        code = fm["codice_erp"]
        machines = "DX400, DX600" if "GEN" in fm["macchine"] else re.sub(r"[\[\]\"]|MAC - ", "", fm["macchine"])
        items.append({
            "code": code,
            "name": p.stem.split(" - ", 2)[2].removesuffix(" GEN"),
            "subsystem": fm["sottosistema"],
            "machines": machines,
            "obsolete": fm["obsoleto"] == "true",
            "equivalence": section(body, "Equivalenze"),
            "obsolescence": section(body, "Obsolescenza"),
        })
    return items


def spare_parts_list(items: list[dict]) -> dict:
    wb = Workbook()
    xlsx_sheet(
        wb, "Info", ["Campo", "Valore"],
        [
            ["Documento", "ERP-001 Distinta ricambi DX400-DX600"],
            ["Revisione", "Rev2026-01"],
            ["Data estrazione", "15/01/2026"],
            ["Note", "Minuteria standard esclusa. Prezzi non inclusi: vedere il gestionale."],
        ],
        first=True,
    )
    rows, stock = [], {}
    for it in items:
        lead = random.choice([5, 10, 15, 20, 30, 45]) if not it["obsolete"] else None
        minimum = 0 if it["obsolete"] else random.choice([1, 2, 2, 4, 6, 10])
        replaced_by = re.search(r"PD-\d{5}", it["obsolescence"]) if it["obsolete"] else None
        rows.append([
            it["code"], it["name"], it["subsystem"], it["machines"],
            "Obsoleto" if it["obsolete"] else "Attivo",
            replaced_by.group(0) if replaced_by else "",
            "pz", minimum, lead if lead else "non più ordinabile",
            random.choice(SUPPLIERS),
        ])
        stock[it["code"]] = {"scorta_minima": minimum, "lead_time_gg": lead}
    xlsx_sheet(
        wb, "Distinta",
        ["Codice", "Descrizione", "Sottosistema", "Macchine", "Stato", "Sostituito da",
         "Unità", "Scorta minima", "Lead time (giorni lavorativi)", "Fornitore"],
        rows,
    )
    out = ROOT / "livello-2" / "ERP-001 - Distinta ricambi DX400-DX600 Rev2026-01.xlsx"
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return stock


def equivalences(items: list[dict]) -> None:
    wb = Workbook()
    eq_rows = []
    for it in items:
        for other in re.findall(r"PD-\d{5}", it["equivalence"]):
            if other == it["code"] or "non intercambiabile" in it["equivalence"]:
                continue
            confirmed = "confermat" in it["equivalence"].lower() and "non ancora" not in it["equivalence"]
            eq_rows.append([
                it["code"], other,
                "Confermata ERP" if confirmed else "Segnalazione di campo, da verificare",
                "Proponibile senza autorizzazione" if confirmed
                else "Serve l'autorizzazione del responsabile Service",
            ])
    xlsx_sheet(wb, "Equivalenze", ["Codice", "Equivalente", "Stato equivalenza", "Uso"], eq_rows, first=True)
    obs_dates = {"PD-12099": "01/03/2023", "PD-15099": "01/09/2024", "PD-17040": "01/01/2025"}
    obs_rows = []
    for it in items:
        if it["obsolete"]:
            sub = re.search(r"PD-\d{5}", it["obsolescence"]).group(0)
            obs_rows.append([it["code"], it["name"], sub, obs_dates[it["code"]], "Fino a esaurimento scorte di reparto"])
    xlsx_sheet(wb, "Obsolescenze", ["Codice obsoleto", "Descrizione", "Sostituto", "Obsoleto dal", "Note"], obs_rows)
    wb.save(ROOT / "livello-2" / "ERP-002 - Equivalenze e obsolescenze ricambi Rev2026-01.xlsx")


def parts_procedure() -> None:
    doc = Document()
    doc.styles["Normal"].font.name = "Arial"
    doc.styles["Normal"].font.size = Pt(10)
    doc.add_heading("RIC-001 — Gestione delle richieste di ricambi", 0)
    doc.add_paragraph("Ufficio ricambi · Revisione B · Data 12/01/2026")
    doc.add_heading("1. Scopo", 1)
    doc.add_paragraph(
        "Definire come l'ufficio ricambi riceve, verifica ed evade le richieste di ricambi per i "
        "centri di lavoro DX400 e DX600, dal Service tecnico e dai clienti."
    )
    doc.add_heading("2. Priorità delle richieste", 1)
    t = doc.add_table(rows=1, cols=3)
    t.style = "Table Grid"
    for cell, text in zip(t.rows[0].cells, ["Priorità", "Situazione", "Tempo di evasione"], strict=True):
        cell.text = text
    for row in [
        ("P1", "Macchina ferma", "Spedizione in giornata se a magazzino, corriere espresso con consegna entro 24 ore"),
        ("P2", "Macchina in funzione con prestazioni ridotte", "Entro 3 giorni lavorativi"),
        ("P3", "Manutenzione programmata", "Entro 10 giorni lavorativi"),
    ]:
        cells = t.add_row().cells
        for cell, text in zip(cells, row, strict=True):
            cell.text = text
    doc.add_heading("3. Verifica del codice e delle equivalenze", 1)
    doc.add_paragraph(
        "Verificare sempre il codice richiesto sulla distinta ERP-001. Se il codice è obsoleto, "
        "proporre il sostituto indicato nel foglio Obsolescenze del documento ERP-002."
    )
    doc.add_paragraph(
        "Un'equivalenza con stato \"Confermata ERP\" può essere proposta direttamente. "
        "Un'equivalenza con stato \"Segnalazione di campo, da verificare\" richiede l'autorizzazione "
        "scritta del responsabile Service prima della spedizione, e non va mai proposta per macchine "
        "in garanzia."
    )
    doc.add_heading("4. Ricambi non originali", 1)
    doc.add_paragraph(
        "L'ufficio ricambi fornisce solo ricambi originali o equivalenze confermate. Se il cliente "
        "segnala l'uso di ricambi o portautensili non originali, informare il Service tecnico: "
        "possono causare anomalie non coperte dalla garanzia."
    )
    doc.add_heading("5. Garanzia e resi", 1)
    doc.add_paragraph(
        "I ricambi forniti sono garantiti 12 mesi dalla data di consegna. I resi si accettano entro "
        "30 giorni dalla consegna, con il modulo MR-02 compilato e il ricambio nell'imballo originale. "
        "Il ricambio difettoso in garanzia va restituito entro 15 giorni dalla spedizione del sostituto."
    )
    doc.add_heading("6. Scorte", 1)
    doc.add_paragraph(
        "Il gestionale emette il riordino automatico quando la giacenza scende sotto la scorta "
        "minima indicata nella distinta ERP-001. Le scorte minime vengono riviste ogni trimestre "
        "con il Service tecnico, sulla base dei consumi e dei casi risolti."
    )
    doc.save(ROOT / "livello-2" / "RIC-001 - Gestione richieste ricambi Rev B.docx")


# === Service ticket export (level 3) ===


def ticket_export() -> list[dict]:
    rows, tickets = [], []
    cases = sorted((ROOT / "livello-1" / "50-Casi-Risolti").glob("*.md"))
    for n, p in enumerate(cases, start=1):
        fm, body = frontmatter(p)
        year = int(fm["anno"])
        month, day = random.randint(1, 12), random.randint(1, 28)
        hours = random.choice([2, 3, 4, 6, 8, 12])
        downtime = hours + random.choice([0, 4, 8, 16, 24, 40])
        ticket = {
            "ticket": f"TK-{year}-{n:04d}",
            "apertura": f"{day:02d}/{month:02d}/{year}",
            "cliente": fm["cliente"],
            "seriale": fm["seriale"],
            "modello": fm["seriale"].split("-")[0],
            "allarme": re.sub(r"^- ", "", section(body, "Allarme/i coinvolti")),
            "sintomo": section(body, "Sintomo riportato"),
            "diagnosi": section(body, "Diagnosi"),
            "soluzione": section(body, "Soluzione applicata"),
            "esito": fm["esito"],
            "ore_intervento": hours,
            "ore_fermo": downtime,
            "garanzia": "sì" if int(fm["seriale"].split("-")[1]) >= year - 1 else "no",
            "tecnico": random.choice(["M.B.", "L.F.", "G.R.", "A.C."]),
            "caso": p.stem,
        }
        tickets.append(ticket)
        rows.append([ticket[k] for k in (
            "ticket", "apertura", "cliente", "seriale", "modello", "allarme", "sintomo",
            "diagnosi", "soluzione", "esito", "ore_intervento", "ore_fermo", "garanzia", "tecnico")])
    wb = Workbook()
    xlsx_sheet(
        wb, "Ticket",
        ["Ticket", "Data apertura", "Cliente", "Seriale", "Modello", "Allarme", "Sintomo",
         "Diagnosi", "Soluzione", "Esito", "Ore intervento", "Ore fermo macchina",
         "In garanzia", "Tecnico"],
        rows, first=True,
    )
    xlsx_sheet(
        wb, "Info", ["Campo", "Valore"],
        [
            ["Documento", "TKT-2026 Export ticket Service 2023-2025"],
            ["Revisione", "Rev2026-01"],
            ["Riservatezza", "Riservato: solo responsabili. Clienti anonimizzati con codice CLI-nnn."],
        ],
    )
    out = ROOT / "riservati-livello-3" / "TKT-2026 - Export ticket Service 2023-2025 Rev2026-01.xlsx"
    wb.save(out)
    return tickets

# === Hand-made Excel files, with the defects real spreadsheets have ===
# Their own random generator: adding them must not change the files above.

SUPPLIER_NAMES = {
    "F-101": ("Torniture Bellandi S.r.l.", "mandrini, centraline, alimentatori", "sig. Dario P.", 500),
    "F-102": ("Elettro Quadri Norvesi S.p.A.", "componenti elettrici e pneumatici", "ufficio vendite", 150),
    "F-117": ("Sensortecnica Ardesio S.r.l.", "sensori, encoder, filtri aria", "sig.ra Paola R.", 250),
    "F-120": ("Cuscinetti e Guide Lombarda S.r.l.", "cuscinetti, pattini, motori assi", "sig. Ivan T.", 300),
    "F-133": ("Motori Castelverde S.p.A.", "motori torque, riduttori, viti", "sig.ra Marta D.", 1000),
}


def _code_as_typed(code: str, rng: random.Random) -> str:
    """The same code as different people type it."""
    digits = code.removeprefix("PD-")
    return rng.choice([code, code, f"PD {digits}", f"pd-{digits}", f"PD{digits}"])


def messy_stock(items: list[dict], rng: random.Random) -> dict:
    wb = Workbook()
    ws = wb.active
    ws.title = "inventario"
    ws["A1"] = "MAGAZZINO RICAMBI - INVENTARIO"
    ws["A1"].font = Font(bold=True, size=14)
    ws.merge_cells("A1:G1")
    ws["A2"] = "aggiornato da M. il 30/01/2026 - conta fisica sede + furgoni"
    # Two-row header: "Giacenza" spans "Sede" and "Furgoni".
    for col, text in zip("ABCEFG", ["Codice", "Descrizione", "Giacenza", "Scaffale", "Ultima conta", "Note"]):
        ws[f"{col}4"] = text
    ws["C5"], ws["D5"] = "Sede", "Furgoni"
    ws.merge_cells("C4:D4")
    for col in "ABEFG":
        ws.merge_cells(f"{col}4:{col}5")
    for row in ws["A4:G5"]:
        for cell in row:
            cell.font = Font(bold=True)

    fixed = {  # the rows the golden questions ask about
        "PD-12030": ("PD 12030", 4, 2, "B-03"),
        "PD-15040": ("pd-15040", 7, 1, "C-07"),
        "PD-10061": ("PD-10061", 5, "3 pz", "A-12"),
    }
    facts, r = {}, 6
    for subsystem in dict.fromkeys(it["subsystem"] for it in items):
        ws.cell(r, 1, subsystem.upper().replace("-", " ")).font = Font(bold=True)
        r += 1
        total = 0
        for it in (i for i in items if i["subsystem"] == subsystem):
            code = it["code"]
            if code in fixed:
                typed, site, vans, shelf = fixed[code]
            else:
                typed = _code_as_typed(code, rng)
                site, vans = rng.randint(0, 9), rng.randint(0, 3)
                shelf = f"{rng.choice('ABCD')}-{rng.randint(1, 15):02d}"
                if rng.random() < 0.25:
                    site = f"{site} pz"  # a number typed as text
            day = rng.choice(["28/01/2026", "29-gen", "30/1", "2026-01-30"])
            note = "obsoleto, non riordinare" if it["obsolete"] else ""
            for c, value in enumerate([typed, it["name"], site, vans, shelf, day, note], start=1):
                ws.cell(r, c, value)
            if code == "PD-11051":  # red means "blocked": the meaning is only in the colour
                for c in range(1, 8):
                    ws.cell(r, c).fill = PatternFill("solid", fgColor="FF9999")
            facts[code] = {"sede": site, "furgoni": vans, "scaffale": shelf}
            total += int(str(site).split()[0])
            r += 1
        ws.cell(r, 2, f"Totale {subsystem.replace('-', ' ')}").font = Font(italic=True)
        ws.cell(r, 3, total)
        r += 2
    # A note where someone had room for it, far from the row it is about.
    ws["I9"] = (
        "ATTENZIONE: cuscinetti anteriori mandrino NON ordinare prima di marzo, "
        "lotto di 20 pz in arrivo dal fornitore"
    )
    for col, width in zip("ABCDEFG", [12, 48, 8, 9, 10, 13, 26]):
        ws.column_dimensions[col].width = width
    wb.save(ROOT / "livello-2" / "Scorte magazzino ricambi - inventario gennaio 2026.xlsx")
    return facts


def messy_planning() -> dict:
    wb = Workbook()
    ws = wb.active
    ws.title = "Febbraio"
    ws["A1"] = "Pianificazione interventi - febbraio 2026"
    ws["A1"].font = Font(bold=True, size=13)
    header = ["Cliente", "Data", "Macchina (seriale)", "Tecnico", "Attività", "Ore previste"]
    for c, text in enumerate(header, start=1):
        ws.cell(3, c, text).font = Font(bold=True)
    visits = [  # customer written once, in a cell merged over its rows
        ("CLI-002", [("03/02/2026", "DX400-2020-0004", "M.B.", "Manutenzione programmata 2.000 h", 6)]),
        ("CLI-011", [
            ("10/02/2026", "DX400-2021-0007", "A.C.", "Manutenzione programmata 2.000 h", 6),
            ("24-feb", "DX600-2023-0031", "L.F.", "Sostituzione cuscinetti anteriori mandrino", 12),
        ]),
        ("CLI-004", [("2026-02-18", "DX600-2022-0015", "M.B.", "Calibrazione asse rotativo C", 4)]),
        ("CLI-007", [
            ("19/2", "DX400-2019-0002", "G.R.", "Sostituzione batteria tampone encoder", 2),
            ("19/2", "DX400-2022-0011", "G.R.", "Verifica bilanciamento asse Z", 3),
            ("26/02/2026", "DX600-2024-0040", "A.C.", "Sostituzione filtro idraulico", 2),
        ]),
    ]
    r = 4
    for customer, rows in visits:
        ws.cell(r, 1, customer)
        if len(rows) > 1:
            ws.merge_cells(start_row=r, start_column=1, end_row=r + len(rows) - 1, end_column=1)
        for row in rows:
            for c, value in enumerate(row, start=2):
                ws.cell(r, c, value)
            r += 1
    r += 2  # a second table further down the same sheet
    ws.cell(r, 1, "Reperibilità weekend").font = Font(bold=True)
    r += 1
    for c, text in enumerate(["Weekend", "Tecnico", "Interno"], start=1):
        ws.cell(r, c, text).font = Font(bold=True)
    on_call = [("7-8 feb", "A.C.", 214), ("14-15 feb", "G.R.", 231),
               ("21/22 febbraio", "M.B.", 208), ("28 feb - 1 mar", "L.F.", 219)]
    for weekend, technician, extension in on_call:
        r += 1
        for c, value in enumerate([weekend, technician, extension], start=1):
            ws.cell(r, c, value)
    for col, width in zip("ABCDEF", [22, 13, 20, 9, 44, 12]):
        ws.column_dimensions[col].width = width
    notes = wb.create_sheet("Foglio2")
    notes["B2"] = "chiamare CLI-009 per conferma data"
    notes["D5"] = "chiave dinamometrica: è sul furgone 2"
    notes["B9"] = "???"
    wb.save(ROOT / "livello-1" / "Interventi clienti 2026 - pianificazione tecnici.xlsx")
    return {"interventi": {c: rows for c, rows in visits}, "reperibilita": on_call}


def messy_suppliers(items: list[dict], rng: random.Random) -> dict:
    wb = Workbook()
    ws = wb.active
    ws.title = "Fornitori"
    ws["A1"] = "LISTINO FORNITORI E CONTATTI"
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = "agg. gennaio 2026 (chiedere a ufficio acquisti per modifiche)"
    header = ["Cod.", "Rag. sociale", "Cosa forniscono", "Rif.", "Ord. min. (€)", "Pagam.", "Sconto ns. %"]
    for c, text in enumerate(header, start=1):
        ws.cell(4, c, text).font = Font(bold=True)
    r, discounts = 5, {}
    for code, (name, goods, contact, minimum) in SUPPLIER_NAMES.items():
        discounts[code] = rng.choice([8, 12, 15, 18, 22])
        row = [code, name, goods, contact, minimum, rng.choice(["30 gg d.f.", "60 gg f.m.", "RiBa 90"]),
               discounts[code]]
        for c, value in enumerate(row, start=1):
            ws.cell(r, c, value)
        r += rng.choice([1, 2])  # blank rows here and there
    ws.column_dimensions["G"].hidden = True  # our discount: not for everyone
    for col, width in zip("ABCDEF", [8, 36, 38, 18, 14, 14]):
        ws.column_dimensions[col].width = width
    prices = wb.create_sheet("Prezzi acquisto")
    prices.append(["Codice", "Descrizione", "Prezzo acquisto (€)"])
    cost = {}
    for it in items:
        cost[it["code"]] = rng.randrange(40, 2000, 10) if not it["name"].startswith("Elettromandrino") else 18400
        prices.append([it["code"], it["name"], cost[it["code"]]])
    prices.sheet_state = "hidden"
    wb.save(ROOT / "comuni-1-e-2" / "Listino fornitori e contatti - aggiornato 2026.xlsx")
    return {
        "fornitori": {k: {"nome": v[0], "ordine_minimo": v[3]} for k, v in SUPPLIER_NAMES.items()},
        "nascosti": {"sconto_percento": discounts, "prezzo_acquisto": cost},
    }


def messy_excels(items: list[dict]) -> dict:
    rng = random.Random(4242)
    return {
        "scorte_magazzino": messy_stock(items, rng),
        "pianificazione": messy_planning(),
        "listino": messy_suppliers(items, rng),
    }


def main() -> None:
    manuals()
    alarm_manual()
    datasheet()
    scanned_checklist()
    items = components()
    stock = spare_parts_list(items)
    equivalences(items)
    parts_procedure()
    tickets = ticket_export()
    facts = {"comuni": COMMON, "DX400": DX400, "DX600": DX600, "scorte": stock, "ticket": tickets}
    facts["excel_sporchi"] = messy_excels(items)
    (ROOT / "_generatore" / "fatti.json").write_text(json.dumps(facts, ensure_ascii=False, indent=2))
    for p in sorted(ROOT.rglob("*")):
        if p.suffix in (".pdf", ".xlsx", ".docx"):
            print(f"{p.stat().st_size:>8}  {p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
