from datetime import date, timedelta
from decimal import Decimal
import sys
import threading
import time
from unittest.mock import Mock

import pytest

from zespol_H import (
    BankSystem,
    KontoNieIstnieje,
    KontoZablokowane,
    ProcesorNiedostepny,
    ZewnetrznyProcesor,
)


NUMER_KONTA = "1234567895"
NUMER_ODBIORCY = "1111111119"
NUMER_BOGATEGO_KLIENTA = "2468135795"
NUMER_NIEISTNIEJACY = "0000000000"


def przygotuj_konta(system):
    system.utworz_konto(NUMER_ODBIORCY, "Anna Nowak", 0)
    system.utworz_konto(NUMER_BOGATEGO_KLIENTA, "Bogaty Klient", 2_000_000)


@pytest.fixture
def system():
    bank = BankSystem()
    bank.utworz_konto(NUMER_KONTA, "Jan Kowalski", 10000)
    przygotuj_konta(bank)
    return bank


def stan_kont(system):
    return {
        numer: (konto.saldo, list(konto.historia), konto.status)
        for numer, konto in system.konta.items()
    }


def test_poprawne_utworzenie_konta():
    system = BankSystem()

    konto = system.utworz_konto(NUMER_KONTA, "Jan Kowalski", 10000)

    assert system.konta[NUMER_KONTA] is konto
    assert konto.numer == NUMER_KONTA
    assert konto.wlasciciel == "Jan Kowalski"
    assert konto.saldo == Decimal("10000")
    assert konto.status == "aktywne"
    assert konto.historia == []


def test_nieprawidlowa_suma_kontrolna_ValueError():
    system = BankSystem()

    with pytest.raises(ValueError, match="Nieprawidlowy numer konta"):
        system.utworz_konto("1234567890", "Zla Suma")

    assert system.konta == {}


def test_duplikat_numeru_konta_ValueError(system):
    konto_przed = system.konta[NUMER_KONTA]
    stan_przed = stan_kont(system)

    with pytest.raises(ValueError, match="juz istnieje"):
        system.utworz_konto(NUMER_KONTA, "Inny wlasciciel")

    assert system.konta[NUMER_KONTA] is konto_przed
    assert konto_przed.wlasciciel == "Jan Kowalski"
    assert stan_kont(system) == stan_przed


def test_poprawna_wplata(system):
    wynik = system.wplac(NUMER_KONTA, 500)

    assert wynik == Decimal("10500")
    assert system.konta[NUMER_KONTA].saldo == Decimal("10500")
    assert system.konta[NUMER_KONTA].historia == [
        (date.today(), "wplata", Decimal("500"))
    ]


def test_wplata_zerowa_ValueError(system):
    stan_przed = stan_kont(system)

    with pytest.raises(ValueError, match="Kwota wplaty musi byc dodatnia"):
        system.wplac(NUMER_KONTA, 0)

    assert stan_kont(system) == stan_przed


def test_wplata_nieliczbowa_TypeError(system):
    stan_przed = stan_kont(system)

    with pytest.raises(TypeError, match="Kwota musi byc liczba"):
        system.wplac(NUMER_KONTA, "sto zlotych")

    assert stan_kont(system) == stan_przed


def test_wplata_ujemna_ValueError(system):
    stan_przed = stan_kont(system)

    with pytest.raises(ValueError, match="Kwota wplaty musi byc dodatnia"):
        system.wplac(NUMER_KONTA, -100)

    assert stan_kont(system) == stan_przed


def test_wplata_na_nieistniejace_konto_KontoNieIstnieje(system):
    stan_przed = stan_kont(system)

    with pytest.raises(KontoNieIstnieje, match=NUMER_NIEISTNIEJACY):
        system.wplac(NUMER_NIEISTNIEJACY, 100)

    assert stan_kont(system) == stan_przed


def test_wyplata_powyzej_salda_ValueError(system):
    stan_przed = stan_kont(system)

    with pytest.raises(ValueError, match="Niewystarczajace srodki na koncie"):
        system.wyplac(NUMER_KONTA, 100000)

    assert stan_kont(system) == stan_przed


def test_wyplata_powyzej_dziennego_limitu_5000_ValueError(system):
    stan_przed = stan_kont(system)

    with pytest.raises(ValueError, match="Przekroczono dzienny limit wyplat"):
        system.wyplac(NUMER_KONTA, 6000)

    assert stan_kont(system) == stan_przed


def test_operacja_na_zablokowanym_koncie_KontoZablokowane(system):
    system.zablokuj_konto(NUMER_KONTA)
    stan_przed = stan_kont(system)

    with pytest.raises(KontoZablokowane, match=NUMER_KONTA):
        system.wyplac(NUMER_KONTA, 100)

    assert stan_kont(system) == stan_przed


def test_odblokowanie_konta_przywracanie_stanu(system):
    system.zablokuj_konto(NUMER_KONTA)

    system.odblokuj_konto(NUMER_KONTA)
    wynik = system.wyplac(NUMER_KONTA, 100)

    assert system.konta[NUMER_KONTA].status == "aktywne"
    assert wynik == Decimal("9900")
    assert system.konta[NUMER_KONTA].saldo == Decimal("9900")
    assert system.konta[NUMER_KONTA].historia == [
        (date.today(), "wyplata", Decimal("100"))
    ]


def test_poprawna_wyplata(system):
    wynik = system.wyplac(NUMER_KONTA, 500)

    assert wynik == Decimal("9500")
    assert system.konta[NUMER_KONTA].saldo == Decimal("9500")
    assert system.konta[NUMER_KONTA].historia == [
        (date.today(), "wyplata", Decimal("500"))
    ]


@pytest.mark.parametrize("kwota", [0, -100])
def test_wyplata_niedodatnia_ValueError(system, kwota):
    stan_przed = stan_kont(system)

    with pytest.raises(ValueError, match="Kwota wyplaty musi byc dodatnia"):
        system.wyplac(NUMER_KONTA, kwota)

    assert stan_kont(system) == stan_przed


def test_wyplata_z_nieistniejacego_konta_KontoNieIstnieje(system):
    stan_przed = stan_kont(system)

    with pytest.raises(KontoNieIstnieje, match=NUMER_NIEISTNIEJACY):
        system.wyplac(NUMER_NIEISTNIEJACY, 100)

    assert stan_kont(system) == stan_przed


def test_wyplata_dokladnie_dzienny_limit(system):
    wynik = system.wyplac(NUMER_KONTA, 5000)

    assert wynik == Decimal("5000")
    assert system.konta[NUMER_KONTA].saldo == Decimal("5000")
    assert system.konta[NUMER_KONTA].historia == [
        (date.today(), "wyplata", Decimal("5000"))
    ]


def test_wyplaty_sumowane_do_dziennego_limitu(system):
    system.wplac(NUMER_KONTA, 500)
    system.wyplac(NUMER_KONTA, 3000)
    stan_przed = stan_kont(system)

    with pytest.raises(ValueError, match="Przekroczono dzienny limit wyplat"):
        system.wyplac(NUMER_KONTA, 2500)

    assert system.konta[NUMER_KONTA].saldo == Decimal("7500")
    assert stan_kont(system) == stan_przed


def test_przelew_na_nieistniejace_konto_KontoNieIstnieje(system):
    stan_przed = stan_kont(system)

    with pytest.raises(KontoNieIstnieje, match=NUMER_NIEISTNIEJACY):
        system.przelew(NUMER_KONTA, NUMER_NIEISTNIEJACY, 100)

    assert stan_kont(system) == stan_przed


def test_przelew_powyzej_limitu_systemowego_1000000_ValueError(system):
    stan_przed = stan_kont(system)

    with pytest.raises(ValueError, match="Przelew przekracza dzienny limit systemowy"):
        system.przelew(NUMER_BOGATEGO_KLIENTA, NUMER_ODBIORCY, 1_000_001)

    assert stan_kont(system) == stan_przed


def test_poprawny_przelew_z_kwota_zmiennoprzecinkowa_float_Decimal(system):
    wynik = system.przelew(NUMER_KONTA, NUMER_ODBIORCY, 250.75)

    assert wynik == Decimal("9749.25")
    assert isinstance(wynik, Decimal)
    assert system.konta[NUMER_KONTA].saldo == Decimal("9749.25")
    assert system.konta[NUMER_ODBIORCY].saldo == Decimal("250.75")
    assert (
        system.konta[NUMER_KONTA].saldo + system.konta[NUMER_ODBIORCY].saldo
        == Decimal("10000")
    )
    assert system.konta[NUMER_KONTA].historia == [
        (date.today(), "przelew_wychodzacy", Decimal("250.75"))
    ]
    assert system.konta[NUMER_ODBIORCY].historia == [
        (date.today(), "przelew_przychodzacy", Decimal("250.75"))
    ]


@pytest.mark.parametrize("kwota", [0, -100])
def test_przelew_niedodatni_ValueError(system, kwota):
    stan_przed = stan_kont(system)

    with pytest.raises(ValueError, match="Kwota przelewu musi byc dodatnia"):
        system.przelew(NUMER_KONTA, NUMER_ODBIORCY, kwota)

    assert stan_kont(system) == stan_przed


def test_przelew_z_zablokowanego_konta_KontoZablokowane(system):
    system.zablokuj_konto(NUMER_KONTA)
    stan_przed = stan_kont(system)

    with pytest.raises(KontoZablokowane, match="jest zablokowane"):
        system.przelew(NUMER_KONTA, NUMER_ODBIORCY, 100)

    assert stan_kont(system) == stan_przed


def test_przelew_z_nieistniejacego_konta_KontoNieIstnieje(system):
    stan_przed = stan_kont(system)

    with pytest.raises(KontoNieIstnieje, match=NUMER_NIEISTNIEJACY):
        system.przelew(NUMER_NIEISTNIEJACY, NUMER_ODBIORCY, 100)

    assert stan_kont(system) == stan_przed


def test_przelew_powyzej_salda_ValueError(system):
    stan_przed = stan_kont(system)

    with pytest.raises(ValueError, match="Niewystarczajace srodki na koncie zrodlowym"):
        system.przelew(NUMER_KONTA, NUMER_ODBIORCY, 100000)

    assert stan_kont(system) == stan_przed


def test_przelew_dokladnie_limit_systemowy(system):
    wynik = system.przelew(NUMER_BOGATEGO_KLIENTA, NUMER_ODBIORCY, 1_000_000)

    assert wynik == Decimal("1000000")
    assert system.konta[NUMER_BOGATEGO_KLIENTA].saldo == Decimal("1000000")
    assert system.konta[NUMER_ODBIORCY].saldo == Decimal("1000000")
    assert system.konta[NUMER_BOGATEGO_KLIENTA].historia == [
        (date.today(), "przelew_wychodzacy", Decimal("1000000"))
    ]
    assert system.konta[NUMER_ODBIORCY].historia == [
        (date.today(), "przelew_przychodzacy", Decimal("1000000"))
    ]


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Znany blad SUT: range(miesiace - 1) pomija jeden miesiac odsetek",
)
def test_odsetki_miesiace_1_off_by_one(system):
    wynik = system.nalicz_odsetki(
        NUMER_KONTA, roczna_stopa_procentowa=12, miesiace=1
    )

    assert wynik == Decimal("10100")
    assert system.konta[NUMER_KONTA].saldo == Decimal("10100")
    assert system.konta[NUMER_KONTA].historia == [
        (date.today(), "odsetki", Decimal("100.00"))
    ]


def test_przelew_zewnetrzny_awaryjny_procesor_ProcesorNiedostepny(system):
    awaryjny = ZewnetrznyProcesor(prawdopodobienstwo_awarii=1.0)
    stan_przed = stan_kont(system)

    with pytest.raises(ProcesorNiedostepny, match="nie odpowiada"):
        system.przelew_zewnetrzny(
            NUMER_KONTA, "PL1234567890", 50, procesor=awaryjny
        )

    assert awaryjny.licznik_wywolan == 1
    assert stan_kont(system) == stan_przed


def test_przelew_zewnetrzny_zawsze_dostepny_procesor_sukces(system):
    niezawodny = ZewnetrznyProcesor(prawdopodobienstwo_awarii=0.0)

    wynik = system.przelew_zewnetrzny(
        NUMER_KONTA, "PL1234567890", 50, procesor=niezawodny
    )

    assert wynik == {"status": "zaksiegowano", "numer_referencyjny": "REF000001"}
    assert niezawodny.licznik_wywolan == 1
    assert system.konta[NUMER_KONTA].saldo == Decimal("9950")
    assert system.konta[NUMER_KONTA].historia == [
        (date.today(), "przelew_zewnetrzny", Decimal("50"))
    ]


@pytest.mark.parametrize(
    "numer", [None, 1234567895, "", "123456789", "123456789X"]
)
def test_nieprawidlowy_format_numeru_konta_ValueError(numer):
    system = BankSystem()

    with pytest.raises(ValueError, match="Nieprawidlowy numer konta"):
        system.utworz_konto(numer, "Nieprawidlowe konto")

    assert system.konta == {}


def test_wyplata_pomija_limit_z_poprzedniego_dnia(system):
    konto = system.konta[NUMER_KONTA]
    wczoraj = date.today() - timedelta(days=1)
    konto.dodaj_wpis("wyplata", Decimal("5000"), data_operacji=wczoraj)

    wynik = system.wyplac(NUMER_KONTA, 5000)

    assert wynik == Decimal("5000")
    assert konto.saldo == Decimal("5000")
    assert konto.historia == [
        (wczoraj, "wyplata", Decimal("5000")),
        (date.today(), "wyplata", Decimal("5000")),
    ]


def test_procesor_z_opoznieniem(monkeypatch):
    uspienie = Mock()
    monkeypatch.setattr("zespol_H.time.sleep", uspienie)
    procesor = ZewnetrznyProcesor(
        prawdopodobienstwo_awarii=0.0, opoznienie_s=0.25
    )

    wynik = procesor.wyslij_przelew("PL1234567890", Decimal("50"))

    uspienie.assert_called_once_with(0.25)
    assert procesor.licznik_wywolan == 1
    assert wynik == {"status": "zaksiegowano", "numer_referencyjny": "REF000001"}


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Znany blad SUT: range(miesiace - 1) pomija jeden miesiac odsetek",
)
@pytest.mark.parametrize(
    "saldo_poczatkowe,miesiace,oczekiwane_odsetki,oczekiwane_saldo",
    [
        ("10000", 3, ["100.00", "101.00", "102.01"], "10303.01"),
        ("10000.50", 2, ["100.01", "101.01"], "10201.52"),
    ],
    ids=["kapitalizacja", "zaokraglenie_pol_grosza_w_gore"],
)
def test_odsetki_kapitalizacja_i_zaokraglenie(
    saldo_poczatkowe, miesiace, oczekiwane_odsetki, oczekiwane_saldo
):
    system = BankSystem()
    konto = system.utworz_konto(
        NUMER_KONTA, "Jan Kowalski", Decimal(saldo_poczatkowe)
    )

    wynik = system.nalicz_odsetki(NUMER_KONTA, 12, miesiace)

    assert konto.historia == [
        (date.today(), "odsetki", Decimal(kwota))
        for kwota in oczekiwane_odsetki
    ]
    assert wynik == Decimal(oczekiwane_saldo)
    assert konto.saldo == Decimal(oczekiwane_saldo)


def test_odsetki_dla_zera_miesiecy(system):
    stan_przed = stan_kont(system)

    wynik = system.nalicz_odsetki(NUMER_KONTA, 12, 0)

    assert wynik == Decimal("10000")
    assert stan_kont(system) == stan_przed


def test_historia_w_okresie_dla_pustej_historii(system):
    wynik = system.historia_w_okresie(
        NUMER_KONTA, date(2026, 4, 1), date(2026, 4, 30)
    )

    assert wynik == []


def test_historia_w_okresie_wybiera_wlasciwe_wpisy(system):
    konto = system.konta[NUMER_KONTA]
    wpisy = [
        (date(2026, 3, 31), "wyplata", Decimal("50")),
        (date(2026, 4, 10), "wplata", Decimal("200")),
        (date(2026, 4, 20), "wyplata", Decimal("100")),
        (date(2026, 5, 1), "wplata", Decimal("300")),
    ]
    for data_operacji, typ, kwota in wpisy:
        konto.dodaj_wpis(typ, kwota, data_operacji=data_operacji)
    stan_przed = stan_kont(system)

    wynik = system.historia_w_okresie(
        NUMER_KONTA, date(2026, 4, 1), date(2026, 4, 30)
    )

    assert wynik == wpisy[1:3]
    assert stan_kont(system) == stan_przed


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Znany blad SUT: historia_w_okresie wyklucza date 'od' (spec 6.7: wlacznie z granicami)",
)
def test_historia_w_okresie_obejmuje_date_poczatkowa(system):
    konto = system.konta[NUMER_KONTA]
    konto.dodaj_wpis("wplata", Decimal("200"), data_operacji=date(2026, 4, 1))

    wynik = system.historia_w_okresie(
        NUMER_KONTA, date(2026, 4, 1), date(2026, 4, 30)
    )

    assert wynik == [(date(2026, 4, 1), "wplata", Decimal("200"))]


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Znany blad SUT: historia_w_okresie wyklucza date 'do' (spec 6.7: wlacznie z granicami)",
)
def test_historia_w_okresie_obejmuje_date_koncowa(system):
    konto = system.konta[NUMER_KONTA]
    konto.dodaj_wpis("wyplata", Decimal("100"), data_operacji=date(2026, 4, 30))

    wynik = system.historia_w_okresie(
        NUMER_KONTA, date(2026, 4, 1), date(2026, 4, 30)
    )

    assert wynik == [(date(2026, 4, 30), "wyplata", Decimal("100"))]


def test_wyciag_miesieczny_dla_pustej_historii(system):
    stan_przed = stan_kont(system)

    wynik = system.wyciag_miesieczny(NUMER_KONTA, 2026, 4)

    assert wynik == {
        "wplaty": Decimal("0"),
        "wyplaty": Decimal("0"),
        "saldo_koncowe": Decimal("10000"),
    }
    assert stan_kont(system) == stan_przed


def test_wyciag_miesieczny_sumuje_operacje_wybranego_miesiaca(system):
    konto = system.konta[NUMER_KONTA]
    wpisy = [
        (date(2025, 4, 12), "wyplata", Decimal("888")),
        (date(2026, 3, 31), "wplata", Decimal("999")),
        (date(2026, 4, 1), "wplata", Decimal("100")),
        (date(2026, 4, 2), "przelew_przychodzacy", Decimal("200")),
        (date(2026, 4, 3), "odsetki", Decimal("10")),
        (date(2026, 4, 4), "wyplata", Decimal("40")),
        (date(2026, 4, 5), "przelew_wychodzacy", Decimal("60")),
        (date(2026, 4, 6), "blokada", Decimal("0")),
    ]
    for data_operacji, typ, kwota in wpisy:
        konto.dodaj_wpis(typ, kwota, data_operacji=data_operacji)
    konto.saldo = Decimal("10321")
    stan_przed = stan_kont(system)

    wynik = system.wyciag_miesieczny(NUMER_KONTA, 2026, 4)

    assert wynik == {
        "wplaty": Decimal("310"),
        "wyplaty": Decimal("100"),
        "saldo_koncowe": Decimal("10321"),
    }
    assert stan_kont(system) == stan_przed


def test_przelew_zewnetrzny_z_zablokowanego_konta_KontoZablokowane(system):
    system.zablokuj_konto(NUMER_KONTA)
    stan_przed = stan_kont(system)
    procesor = ZewnetrznyProcesor(prawdopodobienstwo_awarii=0.0)

    with pytest.raises(KontoZablokowane, match=NUMER_KONTA):
        system.przelew_zewnetrzny(
            NUMER_KONTA, "PL1234567890", 50, procesor=procesor
        )

    assert procesor.licznik_wywolan == 0
    assert stan_kont(system) == stan_przed


@pytest.mark.parametrize("kwota", [0, -50])
def test_przelew_zewnetrzny_niedodatni_ValueError(system, kwota):
    stan_przed = stan_kont(system)
    procesor = ZewnetrznyProcesor(prawdopodobienstwo_awarii=0.0)

    with pytest.raises(ValueError, match="Kwota przelewu musi byc dodatnia"):
        system.przelew_zewnetrzny(
            NUMER_KONTA, "PL1234567890", kwota, procesor=procesor
        )

    assert procesor.licznik_wywolan == 0
    assert stan_kont(system) == stan_przed


def test_przelew_zewnetrzny_powyzej_salda_ValueError(system):
    stan_przed = stan_kont(system)
    procesor = ZewnetrznyProcesor(prawdopodobienstwo_awarii=0.0)

    with pytest.raises(ValueError, match="Niewystarczajace srodki na koncie zrodlowym"):
        system.przelew_zewnetrzny(
            NUMER_KONTA, "PL1234567890", 10001, procesor=procesor
        )

    assert procesor.licznik_wywolan == 0
    assert stan_kont(system) == stan_przed


def test_przelew_zewnetrzny_z_nieistniejacego_konta_KontoNieIstnieje(system):
    stan_przed = stan_kont(system)
    procesor = ZewnetrznyProcesor(prawdopodobienstwo_awarii=0.0)

    with pytest.raises(KontoNieIstnieje, match=NUMER_NIEISTNIEJACY):
        system.przelew_zewnetrzny(
            NUMER_NIEISTNIEJACY, "PL1234567890", 50, procesor=procesor
        )

    assert procesor.licznik_wywolan == 0
    assert stan_kont(system) == stan_przed


def test_przelew_zewnetrzny_uzywa_domyslnego_procesora(system, monkeypatch):
    procesor = ZewnetrznyProcesor(prawdopodobienstwo_awarii=0.0)
    fabryka = Mock(return_value=procesor)
    monkeypatch.setattr("zespol_H.ZewnetrznyProcesor", fabryka)

    wynik = system.przelew_zewnetrzny(NUMER_KONTA, "PL1234567890", 50)

    fabryka.assert_called_once_with()
    assert procesor.licznik_wywolan == 1
    assert wynik == {"status": "zaksiegowano", "numer_referencyjny": "REF000001"}
    assert system.konta[NUMER_KONTA].saldo == Decimal("9950")
    assert system.konta[NUMER_KONTA].historia == [
        (date.today(), "przelew_zewnetrzny", Decimal("50"))
    ]


def test_procesor_z_zerowym_prawdopodobienstwem_awarii_nigdy_nie_zawodzi():
    generator = Mock()
    generator.random.return_value = 0.0
    procesor = ZewnetrznyProcesor(prawdopodobienstwo_awarii=0.0, generator=generator)

    wynik = procesor.wyslij_przelew("PL1234567890", Decimal("50"))

    assert wynik["status"] == "zaksiegowano"


def test_wplata_minimalna_kwota(system):
    wynik = system.wplac(NUMER_KONTA, 0.01)

    assert wynik == Decimal("10000.01")
    assert system.konta[NUMER_KONTA].historia == [
        (date.today(), "wplata", Decimal("0.01"))
    ]


def test_wyplata_minimalna_kwota(system):
    wynik = system.wyplac(NUMER_KONTA, 0.01)

    assert wynik == Decimal("9999.99")


def test_przelew_minimalna_kwota(system):
    wynik = system.przelew(NUMER_KONTA, NUMER_ODBIORCY, 0.01)

    assert wynik == Decimal("9999.99")
    assert system.konta[NUMER_ODBIORCY].saldo == Decimal("0.01")


def test_przelew_zewnetrzny_minimalna_kwota(system):
    procesor = ZewnetrznyProcesor(prawdopodobienstwo_awarii=0.0)

    system.przelew_zewnetrzny(NUMER_KONTA, "PL1234567890", 0.01, procesor=procesor)

    assert system.konta[NUMER_KONTA].saldo == Decimal("9999.99")


def test_wyplata_calego_salda(system):
    system.konta[NUMER_KONTA].saldo = Decimal("4000")

    wynik = system.wyplac(NUMER_KONTA, 4000)

    assert wynik == Decimal("0")


def test_przelew_calego_salda(system):
    wynik = system.przelew(NUMER_KONTA, NUMER_ODBIORCY, 10000)

    assert wynik == Decimal("0")
    assert system.konta[NUMER_ODBIORCY].saldo == Decimal("10000")


def test_przelew_zewnetrzny_calego_salda(system):
    procesor = ZewnetrznyProcesor(prawdopodobienstwo_awarii=0.0)

    system.przelew_zewnetrzny(NUMER_KONTA, "PL1234567890", 10000, procesor=procesor)

    assert system.konta[NUMER_KONTA].saldo == Decimal("0")


def test_odsetki_pierwszy_miesiac_poprawna_stopa(system):
    system.nalicz_odsetki(NUMER_KONTA, 12, 2)

    assert system.konta[NUMER_KONTA].historia[0] == (
        date.today(), "odsetki", Decimal("100.00")
    )



LICZBA_WATKOW = 12

def test_wspolbiezne_przelewy_nie_gubia_aktualizacji_salda():
    KWOTA_WSPOLBIEZNEGO_PRZELEWU = Decimal("10")

    def wykonaj_wspolbiezne_przelewy(
        liczba_watkow=LICZBA_WATKOW, kwota=KWOTA_WSPOLBIEZNEGO_PRZELEWU
    ):
        bank = BankSystem()
        bank.utworz_konto(NUMER_KONTA, "Zrodlo", saldo_poczatkowe=10000)
        bank.utworz_konto(NUMER_ODBIORCY, "Cel", saldo_poczatkowe=0)

        bledy = []

        def wykonaj_przelew():
            try:
                bank.przelew(NUMER_KONTA, NUMER_ODBIORCY, kwota)
            except Exception as e:
                bledy.append(e)

        watki = [threading.Thread(target=wykonaj_przelew) for _ in range(liczba_watkow)]
        for w in watki:
            w.start()
        for w in watki:
            w.join()

        return bank, bledy

    bank, bledy = wykonaj_wspolbiezne_przelewy()

    zrodlo = bank.konta[NUMER_KONTA]
    cel = bank.konta[NUMER_ODBIORCY]
    oczekiwana_suma = LICZBA_WATKOW * KWOTA_WSPOLBIEZNEGO_PRZELEWU

    assert bledy == [], f"Watki zglosily wyjatki: {bledy}"

    assert cel.saldo == oczekiwana_suma, (
        f"Saldo celu {cel.saldo}, oczekiwano {oczekiwana_suma} "
        f"(zgubiono {oczekiwana_suma - cel.saldo})"
    )
    assert zrodlo.saldo == Decimal("10000") - oczekiwana_suma, (
        f"Saldo zrodla {zrodlo.saldo}, "
        f"oczekiwano {Decimal('10000') - oczekiwana_suma}"
    )


LICZBA_OPERACJI_OBCIAZENIOWYCH = 10_000
KWOTA_OBCIAZENIOWEJ_WPLATY = Decimal("10")

def test_obciazeniowy_wplac_sekwencyjnie_10k(capsys):
    bank = BankSystem()
    bank.utworz_konto(NUMER_KONTA, "Jan Kowalski", 0)

    start = time.perf_counter()
    for _ in range(LICZBA_OPERACJI_OBCIAZENIOWYCH):
        bank.wplac(NUMER_KONTA, KWOTA_OBCIAZENIOWEJ_WPLATY)
    czas = time.perf_counter() - start

    with capsys.disabled():
        print(
            f"\n[wplac sekwencyjnie] {LICZBA_OPERACJI_OBCIAZENIOWYCH} operacji "
            f"w {czas:.4f} s ({LICZBA_OPERACJI_OBCIAZENIOWYCH / czas:.0f} op/s)"
        )

    konto = bank.konta[NUMER_KONTA]
    oczekiwane = KWOTA_OBCIAZENIOWEJ_WPLATY * LICZBA_OPERACJI_OBCIAZENIOWYCH
    assert konto.saldo == oczekiwane
    assert len(konto.historia) == LICZBA_OPERACJI_OBCIAZENIOWYCH


def test_obciazeniowy_wplac_rownolegle_12_watkow_10k(capsys):
    bank = BankSystem()
    bank.utworz_konto(NUMER_KONTA, "Jan Kowalski", 0)

    bazowo, reszta = divmod(
        LICZBA_OPERACJI_OBCIAZENIOWYCH, LICZBA_WATKOW
    )
    operacje_na_watek = [
        bazowo + (1 if i < reszta else 0)
        for i in range(LICZBA_WATKOW)
    ]
    bledy = []
    czasy_watkow = [0.0] * LICZBA_WATKOW

    def praca(indeks, liczba_operacji):
        start_watku = time.perf_counter()
        try:
            for _ in range(liczba_operacji):
                bank.wplac(NUMER_KONTA, KWOTA_OBCIAZENIOWEJ_WPLATY)
        except Exception as e:
            bledy.append(e)
        czasy_watkow[indeks] = time.perf_counter() - start_watku

    start = time.perf_counter()
    watki = [
        threading.Thread(target=praca, args=(i, n))
        for i, n in enumerate(operacje_na_watek)
    ]
    for w in watki:
        w.start()
    for w in watki:
        w.join()
    czas = time.perf_counter() - start

    with capsys.disabled():
        print(
            f"\n[wplac rownolegle, {LICZBA_WATKOW} watkow] "
            f"{LICZBA_OPERACJI_OBCIAZENIOWYCH} operacji w {czas:.4f} s "
            f"({LICZBA_OPERACJI_OBCIAZENIOWYCH / czas:.0f} op/s)"
        )
        for i, (n, t) in enumerate(zip(operacje_na_watek, czasy_watkow)):
            print(
                f"  watek {i:2d}: {n} operacji w {t:.4f} s "
                f"({n / t:.0f} op/s)"
            )

    konto = bank.konta[NUMER_KONTA]
    oczekiwane = KWOTA_OBCIAZENIOWEJ_WPLATY * LICZBA_OPERACJI_OBCIAZENIOWYCH
    assert bledy == [], f"Watki zglosily wyjatki: {bledy}"
    assert konto.saldo == oczekiwane, (
        f"Saldo {konto.saldo}, oczekiwano {oczekiwane} "
        f"(zgubiono {oczekiwane - konto.saldo})"
    )
    assert len(konto.historia) == LICZBA_OPERACJI_OBCIAZENIOWYCH


def main():
    return pytest.main([__file__, *sys.argv[1:]])


if __name__ == "__main__":
    raise SystemExit(main())

