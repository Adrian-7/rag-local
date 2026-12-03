"""Teste pentru impartirea textului in fragmente. Nu au nevoie de baza de date sau Ollama."""
from app.chunking import split_text


def test_text_scurt_ramane_un_singur_fragment():
    assert split_text("Un text scurt.") == ["Un text scurt."]


def test_text_gol_nu_produce_fragmente():
    assert split_text("") == []
    assert split_text("\n\n   \n\n") == []


def test_niciun_fragment_nu_depaseste_limita():
    paragrafe = [f"Paragraful {i}. " + "Aceasta este o propozitie de test. " * 8 for i in range(30)]
    chunks = split_text("\n\n".join(paragrafe), size=500, overlap=80)

    assert len(chunks) > 1
    assert all(len(c) <= 500 for c in chunks)


def test_tot_textul_se_regaseste_in_fragmente():
    paragrafe = [f"Paragraful numarul {i} are un continut unic." for i in range(50)]
    chunks = split_text("\n\n".join(paragrafe), size=300, overlap=0)
    toate = "\n".join(chunks)

    for p in paragrafe:
        assert p in toate


def test_fragmentele_consecutive_se_suprapun():
    propozitii = [f"Propozitia {i} vorbeste despre subiectul {i}." for i in range(40)]
    chunks = split_text("\n\n".join(propozitii), size=200, overlap=60)

    # Ultimul rand din fragmentul N apare si la inceputul fragmentului N+1.
    for anterior, urmator in zip(chunks, chunks[1:]):
        assert anterior.splitlines()[-1] in urmator


def test_paragraf_lung_se_taie_pe_propozitii():
    paragraf = " ".join(f"Propozitia numarul {i}." for i in range(100))  # un singur paragraf mare
    chunks = split_text(paragraf, size=200, overlap=0)

    assert len(chunks) > 1
    # Taietura e intre propozitii: fiecare fragment se termina cu punct.
    assert all(c.rstrip().endswith(".") for c in chunks)


def test_cuvant_fara_spatii_foarte_lung_nu_blocheaza():
    # Ex. un sir lung fara punct (tabel lipit). Trebuie taiat pe cuvinte, fara bucla infinita.
    text = "cuvant " * 1000
    chunks = split_text(text, size=300, overlap=50)
    assert all(len(c) <= 300 for c in chunks)
