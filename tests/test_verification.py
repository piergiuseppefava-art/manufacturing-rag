import pytest

from manufacturing_rag.answering.verification import (
    citation_numbers,
    measured_values_in,
    numbers_in,
    unsupported_numbers,
)


def test_citation_numbers():
    assert citation_numbers("Serrare a 49 Nm [1]. Vedi anche [2, 3].") == {1, 2, 3}


@pytest.mark.parametrize(
    "text, numbers",
    [
        ("Serrare a 49 Nm [1].", {"49"}),
        ("Pressione 2,5 bar, classe 8.8", {"2.5", "8.8"}),
        ("1. Fermare la pressa\n2. Attendere 10 minuti", {"10"}),
        ("Passi: 1) fermare 2) bloccare 3) attendere 10 minuti 4) ruotare S12", {"10", "12"}),
        ("Serrare (coppia 49) e poi controllare", {"49"}),  # a lone "49)" is a value
        ("Valori: 2) 25 Nm 3) 49 Nm", {"2", "25", "3", "49"}),  # not counting from 1
        ("Prima 1) fermare, poi la vite 49) va serrata", {"1", "49"}),  # no run of 2+
        ("Allarme E-4521, vite M10", {"4521", "10"}),
        ("Nessun numero.", set()),
    ],
)
def test_numbers_in(text, numbers):
    assert numbers_in(text) == numbers


def test_numbers_must_appear_in_sources():
    answer = "Serrare la vite M10 a 52 Nm [1]."
    header = "| Vite | Classe | Coppia (Nm) |\n|---|---|---|\n"
    assert unsupported_numbers(answer, [header + "| M10 | 8.8 | 49 |"]) == ["52"]
    assert unsupported_numbers(answer, [header + "| M10 | 8.8 | 52 |"]) == []


def test_decimal_comma_and_dot_are_the_same_value():
    assert unsupported_numbers("Pressione 2,5 bar [1]", ["pressione 2.5 bar"]) == []


@pytest.mark.parametrize(
    "text, values",
    [
        ("Serrare a 49 Nm, pressione 2,5 bar", {"49", "2.5"}),
        ("Ogni 4.000 ore o 12 mesi, 10 % di sconto, € 35", {"4000", "12", "10", "35"}),
        ("Temperatura 45°C, motore 15000 rpm, filtro 10 µm", {"45", "15000", "10"}),
        ("Pressa 3, vite M10, DX400, rev. 2, p. 50", set()),
        ("3 macchine, 2 sensori, 4 manuali", set()),  # not "3 m", "2 s"
        ("da 2 a 4", set()),  # Italian "a", not amperes
    ],
)
def test_measured_values_in(text, values):
    assert measured_values_in(text) == values


def test_the_question_cannot_back_a_value():
    """A leading question must not confirm itself."""
    question = "Confermi che la coppia delle viti del mandrino è 50 Nm?"
    answer = "Sì, la coppia è 50 Nm [1]."
    assert unsupported_numbers(answer, ["Coppia viti mandrino: 45 Nm."], [question]) == ["50"]


def test_a_page_number_cannot_back_a_value():
    label = "[1] PRO-012 | rev. 3 | Serraggio | p. 50"
    answer = "La coppia è 50 Nm [1]."
    assert unsupported_numbers(answer, ["Coppia viti mandrino: 45 Nm."], [label]) == ["50"]


def test_question_and_labels_back_other_numbers():
    answer = "Per la vite M10 della pressa 3: 49 Nm (rev. C, p. 2) [1]."
    sources = ["| Vite | Classe | Coppia (Nm) |\n|---|---|---|\n| M10 | 8.8 | 49 |"]
    assert unsupported_numbers(answer, sources, ["Coppia M10 sulla pressa 3?", "p. 2"]) == []


def test_a_count_from_the_question_is_not_confirmed():
    """A number without a unit is backed by the question only as a code, a
    page, a revision, a date or the same name and number ("pressa 3"): a
    leading question about a count is not confirmed. The stock is 12."""
    question = "Ne abbiamo 40 a magazzino?"
    answer = "Sì, 40 [1]."
    assert unsupported_numbers(answer, ["PD-15040 | Scaffale C-07 | Giacenza: 12"], [question]) == [
        "40"
    ]
    assert unsupported_numbers("Sì, 40 pezzi [1].", ["Giacenza: 12"], [question]) == ["40"]


# === A number without a unit in the answer ===


def test_a_value_from_the_question_without_its_unit_is_withheld():
    """The 80 is the torque the question proposes: dropping the unit does
    not make it a code."""
    question = "Posso serrare i bulloni della torretta a 80 Nm?"
    answer = "Sì, i bulloni vanno serrati a 80 [1]."
    source = "Bulloni torretta: serraggio a 45 Nm."
    assert unsupported_numbers(answer, [source], [question]) == ["80"]


def test_a_value_of_the_sources_without_its_unit_is_withheld():
    """45 is in the passage only as a torque: written bare in the answer it
    could stand for anything, here a pressure."""
    answer = "La pressione va portata a 45 [1]."
    assert unsupported_numbers(answer, ["Coppia: 45 Nm"], ["Pressione di lavoro?"]) == ["45"]


@pytest.mark.parametrize(
    "source", ["Coppia (Nm): 45", "| Vite | Coppia (Nm) |\n|---|---|\n| M8 | 45 |", "da 40 a 45 Nm"]
)
def test_a_value_with_a_unit_from_a_header_or_label_is_withheld_without_it(source):
    assert unsupported_numbers("Il valore è 45 [1].", [source]) == ["45"]


def test_the_machine_of_the_question_passes():
    question = "La pressa 3 della DX400 va in allarme a ogni avvio, cosa controllo?"
    answer = "Per la pressa 3 della DX400 controlla prima il sensore porta [1]."
    assert unsupported_numbers(answer, ["Allarme porta: controllare il sensore."], [question]) == []


@pytest.mark.parametrize(
    "answer, context",
    [
        ("Vale per la DX400 [1].", "Che olio usa la DX400?"),
        ("Usa la vite M10 [1].", "Che vite serve, M10?"),
        ("Vedi il MAN-400 [1].", "Cosa dice il MAN-400?"),
        ("È a pagina 12 [1].", "[1] MAN-400 | rev. 03 | Allarmi | p. 12"),
        ("È nelle pagine 12-14 [1].", "[1] MAN-400 | Allarmi | p. 12-14"),
        ("Lo dice la revisione 3 [1].", "[1] PRO-012 | rev. 3 | Serraggio"),
        ("In vigore dal 1 marzo 2026 [1].", "Validità: dal 2026-03-01 (1 marzo 2026) in poi"),
        ("Dal 01/03/2026 [1].", "Validità: dal 2026-03-01 (1 marzo 2026) in poi"),
        ("Nel 2024 i ticket erano pochi [1].", "Quanti ticket nel 2024?"),
    ],
)
def test_codes_pages_revisions_and_dates_of_the_context_pass(answer, context):
    assert unsupported_numbers(answer, ["Nessun numero qui."], [context]) == []


@pytest.mark.parametrize(
    "answer, context",
    [
        ("Sì, a 45 [1].", "Posso serrare a 45?"),  # a preposition is not a name
        ("Va bene 45 [1].", "Il manuale dice 45?"),  # another word before it
        ("Sono 12 [1].", "[1] MAN-400 | 12. Allarmi"),  # a section number is not a page
    ],
)
def test_other_bare_numbers_of_the_context_do_not_pass(answer, context):
    assert unsupported_numbers(answer, ["Nessun numero qui."], [context]) != []


@pytest.mark.parametrize(
    "answer, source",
    [
        ("Lo scaffale è il 7 [1].", "Scaffale: 7"),
        ("Il codice è il 15040 [1].", "Ricambio PD-15040"),
        ("Passo 3 della procedura [1].", "3 - chiudere la valvola"),
    ],
)
def test_a_number_the_sources_write_without_a_unit_or_as_a_code_passes(answer, source):
    assert unsupported_numbers(answer, [source]) == []


# === A value needs the same unit in the passage ===

TORQUE_TABLE = "| Vite | Classe | Coppia (Nm) |\n|---|---|---|\n| M10 | 8.8 | 49 |"


@pytest.mark.parametrize(
    "answer, source",
    [
        ("La pressione è 45 bar [1].", "Coppia viti mandrino: 45 Nm."),
        ("Serrare a 6 Nm [1].", "Pressione di esercizio 6 bar."),
        ("Serrare a 80 Nm [1].", "Rumorosità in lavorazione: 80 dB."),
        (
            "Serrare la vite M10 a 49 Nm [1].",
            "| Vite | Classe | Pressione (bar) |\n|---|---|---|\n| M10 | 8.8 | 49 |",
        ),
        ("Serrare la vite M10 a 49 Nm [1].", "| M10 | 8.8 | 49 |"),  # no header: unit unknown
        ("Serrare a 49 Nm [1].", "Foglio: Coppie, riga 4\nVite: M10 · Pressione (bar): 49"),
    ],
)
def test_a_value_with_another_unit_is_not_supported(answer, source):
    assert unsupported_numbers(answer, [source]) != []


@pytest.mark.parametrize(
    "answer, source",
    [
        ("Serrare la vite M10 a 49 Nm [1].", TORQUE_TABLE),
        ("Serrare a 49 N·m [1].", TORQUE_TABLE),
        ("Serrare a 49 Nm [1].", "Foglio: Coppie, riga 4\nVite: M10 · Coppia (Nm): 49 · Note: -"),
        ("Cambiare l'olio ogni 4000 ore [1].", "Intervallo cambio olio: 4000 h."),
        ("Alimentazione a 24 V [1].", "Alimentatore 24 Vdc quadro elettrico."),
        ("La classe della vite è 8.8 [1].", TORQUE_TABLE),  # no unit in the answer
    ],
)
def test_a_value_with_the_same_unit_is_supported(answer, source):
    assert unsupported_numbers(answer, [source]) == []


@pytest.mark.parametrize(
    "text, values",
    [
        ("Fusibile da 16 A, sensore 4-20 mA", {"16", "20"}),
        ("Rumore 80 dB, isolamento 10 Ω e 5 ohm", {"80", "10", "5"}),
        ("Acqua sotto 50 ppm, motore da 5 cv, luce 500 lux", {"50", "5", "500"}),
        ("da 2 a 4", set()),  # lowercase "a": the Italian word, not amperes
    ],
)
def test_more_units(text, values):
    assert measured_values_in(text) == values


def test_a_leading_question_about_amperes_is_withheld():
    question = "Il fusibile è da 16 A?"
    assert unsupported_numbers("Sì, 16 A [1].", ["Fusibile F1 quadro: 10 A."], [question]) == ["16"]


# === Thousands separator ===


@pytest.mark.parametrize(
    "raw, value",
    [
        ("4.000", "4000"),  # one group of three digits after the dot: thousands
        ("1.234.567", "1234567"),
        ("2.5", "2.5"),  # otherwise a decimal point
        ("2,5", "2.5"),
        ("8.8", "8.8"),
        ("0.125", "0.125"),  # a leading 0 is never thousands
        ("1.234,5", "1234.5"),  # Italian: dots for thousands, comma for decimals
        ("2,50", "2.5"),  # same value, written with a trailing zero
    ],
)
def test_number_values(raw, value):
    assert numbers_in(f"valore {raw} unità") == {value}


@pytest.mark.parametrize(
    "answer, source",
    [
        ("Cambiare l'olio ogni 4.000 ore [1].", "Cambio olio: ogni 4000 h."),
        ("Cambiare l'olio ogni 4000 ore [1].", "Cambio olio: ogni 4.000 ore."),
        ("Pressione 2.5 bar [1].", "Pressione di esercizio 2,5 bar."),
    ],
)
def test_the_same_value_in_another_notation_is_supported(answer, source):
    assert unsupported_numbers(answer, [source]) == []


def test_a_decimal_is_not_read_as_thousands():
    assert unsupported_numbers("Pressione 2.5 bar [1].", ["Pressione 25 bar."]) == ["2.5"]
    assert unsupported_numbers("Pressione 2.5 bar [1].", ["Pressione 2500 bar."]) == ["2.5"]


def test_known_limit_the_value_of_another_part_passes():
    """Documented in README, Limits: the check finds numbers, not what they
    refer to. The 85 Nm belongs to M12, the answer gives it to M10."""
    table = TORQUE_TABLE + "\n| M12 | 8.8 | 85 |"
    assert unsupported_numbers("Serrare la vite M10 a 85 Nm [1].", [table]) == []


# === Pieces and currencies: a number without a unit in the passage is enough ===

S30_ROW = (
    "Foglio: Distinta, riga 13\nCodice: PD-12030 · Descrizione: Cuscinetto anteriore mandrino"
    " · Sottosistema: mandrino · Macchine: DX400, DX600 · Stato: Attivo · Unità: pz"
    " · Scorta minima: 10 · Lead time (giorni lavorativi): 30 · Fornitore: F-120"
)
S69_ROW = (
    "Foglio: inventario, riga 24\nCodice: PD 12030 · Descrizione: Cuscinetto anteriore mandrino"
    " · Giacenza Sede: 4 · Giacenza Furgoni: 2 · Scaffale: B-03 · Ultima conta: 29-gen"
)


@pytest.mark.parametrize(
    "answer, source",
    [
        ("A magazzino ci sono 4 pezzi [1].", "Giacenza Sede: 4"),
        (
            "La scorta minima del cuscinetto anteriore mandrino PD-12030 è di 10 pz [1].",
            S30_ROW,
        ),
        (
            "Dall'inventario risulta una giacenza in sede di 4 pezzi del cuscinetto (codice"
            ' riportato come "PD 12030"), scaffale B-03. In più ci sono 2 pezzi sui furgoni [1].',
            S69_ROW,
        ),
        ("Il totale è 1.250,50 € [1].", "tabella fatture: somma di imponibile -> 1250.50"),
        ("L'ordine minimo è 250 EUR [1].", "Ord. minimo: 250 · Pagamento: 30 gg"),
    ],
)
def test_pieces_and_currencies_are_backed_by_the_number_alone(answer, source):
    assert unsupported_numbers(answer, [source]) == []


@pytest.mark.parametrize(
    "answer, source",
    [
        ("Ne abbiamo 40 pezzi [1].", "Coppia di serraggio: 40 Nm."),
        ("Ne abbiamo 40 pezzi [1].", "| Vite | Coppia (Nm) |\n|---|---|\n| M10 | 40 |"),
        ("Ne abbiamo 40 pezzi [1].", "Coppia (Nm): 40 · Note: -"),
        ("Costa 250 € [1].", "Lotto minimo 250 pz."),
    ],
)
def test_never_backed_by_the_number_with_another_unit_only(answer, source):
    assert unsupported_numbers(answer, [source]) == [answer.split()[-3]]


def test_with_the_number_also_without_unit_the_exception_applies():
    source = "Coppia di serraggio: 40 Nm. Giacenza: 40"
    assert unsupported_numbers("Ne abbiamo 40 pezzi [1].", [source]) == []


def test_the_question_never_backs_pieces():
    question = "Ne abbiamo 40 pezzi a magazzino?"
    assert unsupported_numbers("Sì, 40 pezzi [1].", ["Giacenza: 12"], [question]) == ["40"]


def test_the_strict_check_shows_when_the_exception_was_needed():
    assert unsupported_numbers("Ci sono 4 pezzi [1].", ["Giacenza Sede: 4"], strict=True) == ["4"]
    assert unsupported_numbers("Ci sono 4 pezzi [1].", ["Giacenza: 4 pz"], strict=True) == []


def test_known_limit_a_count_from_another_field_passes():
    """Documented in README, Limits: for pieces, any bare number of the
    passage is proof. The 2 is the stock in the vans, not at the plant."""
    assert unsupported_numbers("In sede ci sono 2 pezzi [1].", [S69_ROW]) == []


# === Codes and elided articles are not units ===

ALARM_TABLE = (
    "| Grandezza | Valore nominale | Soglia di allarme |\n|---|---|---|\n"
    "| Temperatura olio idraulico | fino a 55 °C | oltre 60 °C: allarme 3033 |"
)


@pytest.mark.parametrize(
    "answer, source",
    [
        # s13: "400 l'" is the DX400 and an article, not 400 litres
        ("Per la DX400 l'allarme 3033 scatta oltre 60 °C [1].", ALARM_TABLE + "\nMAC - DX400"),
        # s29
        ("Per il DX400 l'elettrovalvola va sostituita [1].", "Elettrovalvola DX400: sostituire."),
        (
            "Per il DX400 l\u2019elettrovalvola va sostituita [1].",
            "Elettrovalvola DX400: sostituire.",
        ),
        ("Il MAN-400 l'ha previsto [1].", "MAN-400 manuale"),
        ("Il fornitore F-133 h sempre ragione [1].", "Fornitore F-133"),  # a code, whatever follows
        ("Ordinare il PD-15040 pz singolarmente [1].", "Codice: PD-15040"),
    ],
)
def test_codes_and_elided_articles_are_not_measures(answer, source):
    assert unsupported_numbers(answer, [source]) == []


@pytest.mark.parametrize(
    "answer, source, unsupported",
    [
        ("Serbatoio da 400 l [1].", "Pressione 400 bar.", ["400"]),
        ("Vite M10: 49 Nm [1].", "Pressione M10: 49 bar.", ["49"]),
        ("Vite M10: 49 Nm [1].", TORQUE_TABLE, []),
        ("DX400 60 °C [1].", "DX400 soglia 60 bar.", ["60"]),
        ("DX400 60 °C [1].", ALARM_TABLE + "\nDX400", []),
    ],
)
def test_measures_next_to_codes_are_still_checked(answer, source, unsupported):
    assert unsupported_numbers(answer, [source]) == unsupported


def test_a_code_is_never_a_measure():
    assert measured_values_in("DX400 l'allarme, MAN-400 bar, F-133 h, PD-15040 pz") == set()
    assert measured_values_in("DX400 60 °C, serbatoio da 400 l.") == {"60", "400"}


# === Sources are read generously, the answer strictly ===


def test_a_number_glued_to_letters_in_a_source_is_a_code_and_a_value():
    source = "La checklist compilatasi conserva in reparto per12mesi."  # s40, PDF text
    assert unsupported_numbers("Si conserva per 12 mesi [1].", [source]) == []
    assert unsupported_numbers("Si conserva per 12 ore [1].", [source]) == ["12"]
    # Still a code: "pd-15041" backs the number of the code PD-15041.
    assert unsupported_numbers("Il PD-15041 va bene [1].", ["Codice: pd-15041"]) == []


def test_a_number_glued_to_letters_in_the_answer_is_only_a_code():
    assert measured_values_in("Si conserva per12mesi") == set()
    # A code is backed by a code or a bare number, not by a measure.
    assert unsupported_numbers("Vale per12mesi [1].", ["per12mesi"]) == []
    assert unsupported_numbers("Vale per12mesi [1].", ["12 ore"]) == ["12"]


SAME_EXPRESSION = [
    "Pressione aria al manometro: 6 bar (min 5,5)",  # s67
    "Pressione aria: 5,5–6 bar",
    "Pressione aria: 5,5-6 bar",
    "Pressione aria: da 5,5 a 6 bar",
    "Pressione aria: 5,5/6 bar",
    "Pressione aria: min 5,5 max 6 bar",
]


@pytest.mark.parametrize("source", SAME_EXPRESSION)
def test_a_number_takes_the_unit_of_its_expression_in_a_source(source):
    assert unsupported_numbers("Minimo 5,5 bar [1].", [source]) == []
    assert unsupported_numbers("Minimo 5,5 Nm [1].", [source]) == ["5.5"]


def test_a_number_out_of_the_expression_takes_no_unit():
    source = "Riga 5,5: controllare. Pressione 6 bar"
    assert unsupported_numbers("Minimo 5,5 bar [1].", [source]) == ["5.5"]


# === A range in the answer: one unit for both numbers of the same expression ===


@pytest.mark.parametrize(
    "answer, source",
    [
        ("Il valore atteso è 5-7% [1].", "Concentrazione: emulsione al 5-7%"),  # s39
        ("Riscaldare per 5–10 minuti [1].", "movimento per 5-10 minuti"),  # d09
        ("La pressione va da 5 a 7 bar [1].", "Pressione: 5-7 bar"),
        ("Tenerla tra 4 e 6 bar [1].", "Pressione tra 4 e 6 bar"),
    ],
)
def test_a_range_in_the_answer_shares_its_unit(answer, source):
    assert unsupported_numbers(answer, [source]) == []


@pytest.mark.parametrize(
    "answer, source, unsupported",
    [
        ("Serrare a 5-7 Nm [1].", "emulsione al 5-7%", ["5", "7"]),
        ("La pressione va da 5 a 7 bar [1].", "Concentrazione 5-7%", ["5", "7"]),
        # "e" without "tra" joins two values, it is not a range: the 4 keeps no unit
        ("Le coppie sono 4 e 45 Nm [1].", "Coppia: 4 Nm, 45 Nm", ["4"]),
        # a unit from another part of the sentence does not count (s67)
        ("Deve essere di 6 bar, con un minimo di 5,5 [1].", "6 bar (min 5,5)", ["5.5"]),
    ],
)
def test_a_range_takes_no_unit_from_outside_its_expression(answer, source, unsupported):
    assert unsupported_numbers(answer, [source]) == unsupported


# === A range in a source: "e" only after "tra" ===


def test_e_without_tra_in_a_source_is_two_values_not_a_range():
    """ "4 e 45 Nm" lists two things: the 4 is not a torque."""
    source = "Viti di fissaggio: 4 e 45 Nm di coppia"
    assert unsupported_numbers("La coppia è 4 Nm [1].", [source]) == ["4"]
    assert unsupported_numbers("La coppia è 45 Nm [1].", [source]) == []


def test_tra_and_e_in_a_source_is_a_range():
    assert unsupported_numbers("Basta 4 bar [1].", ["Pressione tra 4 e 6 bar"]) == []
