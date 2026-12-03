"""Teste pentru transformarea intrebarii in interogare full-text."""
from app.repository import keyword_query


def test_scoate_cuvintele_dese():
    assert keyword_query("Ce este Hyla arborea?") == "hyla | arborea"


def test_stopwords_cu_diacritice():
    # "și", "în", "când" sunt cuvinte dese chiar daca au diacritice.
    assert keyword_query("Când și în ce an?") == "an"


def test_pastreaza_coduri_si_cifre():
    assert keyword_query("Codul ROSCI0065 din 1991") == "codul | rosci0065 | 1991"


def test_fara_dubluri():
    assert keyword_query("Delta delta DELTA") == "delta"


def test_doar_cuvinte_dese_da_text_gol():
    assert keyword_query("Ce este și unde?") == ""


def test_caractere_speciale_sunt_ignorate():
    # Caractere ca & | ! ( ) au sens special in to_tsquery; nu trebuie sa ajunga acolo.
    assert keyword_query("Python & (Rust) | !Go") == "python | rust | go"
