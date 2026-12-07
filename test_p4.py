from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

import pytest

import zespol_H
from zespol_H import BankSystem, KontoNieIstnieje, KontoZablokowane


NUMER = "1234567895"
ODBIORCA = "1111111119"
NIEISTNIEJACY = "0000000000"
DZIS = date(2026, 10, 26)
OD = date(2026, 4, 1)
DO = date(2026, 4, 30)


class StalaData(date):
    @classmethod
    def today(cls):
        return DZIS


class WczorajszaData(date):
    @classmethod
    def today(cls):
        return DZIS - timedelta(days=1)


@pytest.fixture(autouse=True)
def staly_zegar(monkeypatch):
    monkeypatch.setattr(zespol_H, "date", StalaData)


def przygotuj_bank(saldo="10000"):
    bank = BankSystem()
    bank.utworz_konto(NUMER, "Jan Kowalski", Decimal(saldo))
    bank.utworz_konto(ODBIORCA, "Anna Nowak", 0)
    return bank


def stan_banku(bank):
    return {
        numer: (konto.saldo, list(konto.historia), konto.status)
        for numer, konto in bank.konta.items()
    }


def sprawdz_wyplate(bank, kwota, oczekiwany_blad=None):
    stan_przed = stan_banku(bank)
    if oczekiwany_blad is not None:
        with pytest.raises(oczekiwany_blad):
            bank.wyplac(NUMER, kwota)
        assert stan_banku(bank) == stan_przed
        return

    wynik = bank.wyplac(NUMER, kwota)

    saldo_przed, historia_przed, status = stan_przed[NUMER]
    kwota_decimal = Decimal(str(kwota))
    oczekiwane_saldo = saldo_przed - kwota_decimal
    oczekiwany_stan = dict(stan_przed)
    oczekiwany_stan[NUMER] = (
        oczekiwane_saldo,
        historia_przed + [(DZIS, "wyplata", kwota_decimal)],
        status,
    )
    assert isinstance(wynik, Decimal)
    assert wynik == oczekiwane_saldo
    assert stan_banku(bank) == oczekiwany_stan


@pytest.mark.parametrize(
    "saldo,kwota,blad",
    [
        pytest.param("1000", "-100", ValueError, id="W-K1-ujemna"),
        pytest.param("1000", "-0.01", ValueError, id="W-B1-tuz-ponizej-zera"),
        pytest.param("1000", "0", ValueError, id="W-B2-zero"),
        pytest.param("1000", "100", None, id="W-K2-dodatnia"),
        pytest.param("1000", "0.01", None, id="W-B3-tuz-powyzej-zera"),
        pytest.param("1000", "999.99", None, id="W-B4-ponizej-salda"),
        pytest.param("1000", "1000", None, id="W-B5-rowna-saldu"),
        pytest.param("1000", "1000.01", ValueError, id="W-B6-powyzej-salda"),
        pytest.param("1000", "2000", ValueError, id="W-K3-brak-srodkow"),
        pytest.param("10000", "4999.99", None, id="W-B7-ponizej-limitu"),
        pytest.param("10000", "5000", None, id="W-B8-rowna-limitowi"),
        pytest.param("10000", "5000.01", ValueError, id="W-B9-powyzej-limitu"),
        pytest.param("10000", "6000", ValueError, id="W-K4-przekroczony-limit"),
        pytest.param("0", "0.01", ValueError, id="W-B10-puste-konto"),
    ],
)
def test_wyplac_klasy_i_granice(saldo, kwota, blad):
    sprawdz_wyplate(przygotuj_bank(saldo), Decimal(kwota), blad)


@pytest.mark.parametrize(
    "kwota",
    [
        pytest.param(100, id="W-T1-int"),
        pytest.param(100.25, id="W-T2-float"),
        pytest.param(Decimal("100.25"), id="W-T3-Decimal"),
    ],
)
def test_wyplac_dozwolone_typy_kwoty(kwota):
    sprawdz_wyplate(przygotuj_bank(), kwota)


@pytest.mark.parametrize(
    "kwota",
    [
        pytest.param(
            "100",
            id="W-T4-tekst-liczbowy",
            marks=pytest.mark.xfail(
                strict=True,
                raises=pytest.fail.Exception,
            ),
        ),
        pytest.param(
            "abc",
            id="W-T5-tekst-nieliczbowy",
            marks=pytest.mark.xfail(
                strict=True,
                raises=InvalidOperation,
            ),
        ),
        pytest.param(
            None,
            id="W-T6-None",
            marks=pytest.mark.xfail(
                strict=True,
                raises=InvalidOperation,
            ),
        ),
    ],
)
def test_wyplac_odrzuca_nieliczbowa_kwote(kwota):
    bank = przygotuj_bank()
    stan_przed = stan_banku(bank)
    with pytest.raises(TypeError):
        bank.wyplac(NUMER, kwota)
    assert stan_banku(bank) == stan_przed


@pytest.mark.parametrize(
    "rodzaj,kwota,blad",
    [
        pytest.param("wyplata", "1999.99", None, id="W-L1-wyplata-ponizej"),
        pytest.param("wyplata", "2000", None, id="W-L2-wyplata-rowno"),
        pytest.param("wyplata", "2000.01", ValueError, id="W-L3-wyplata-powyzej"),
        pytest.param("przelew", "1999.99", None, id="W-L4-przelew-ponizej"),
        pytest.param("przelew", "2000", None, id="W-L5-przelew-rowno"),
        pytest.param("przelew", "2000.01", ValueError, id="W-L6-przelew-powyzej"),
        pytest.param("mieszane", "1999.99", None, id="W-L7-mieszane-ponizej"),
        pytest.param("mieszane", "2000", None, id="W-L8-mieszane-rowno"),
        pytest.param("mieszane", "2000.01", ValueError, id="W-L9-mieszane-powyzej"),
    ],
)
def test_wyplac_sumuje_dzisiejsze_obciazenia(rodzaj, kwota, blad):
    bank = przygotuj_bank("20000")
    if rodzaj == "wyplata":
        bank.wyplac(NUMER, 3000)
    elif rodzaj == "przelew":
        bank.przelew(NUMER, ODBIORCA, 3000)
    else:
        bank.wyplac(NUMER, 1000)
        bank.przelew(NUMER, ODBIORCA, 2000)

    sprawdz_wyplate(bank, Decimal(kwota), blad)


@pytest.mark.parametrize(
    "rodzaj",
    [
        pytest.param("wyplata", id="W-L10-wczorajsza-wyplata"),
        pytest.param("przelew", id="W-L11-wczorajszy-przelew"),
        pytest.param("mieszane", id="W-L12-wczorajsze-mieszane"),
    ],
)
def test_wyplac_pomija_obciazenia_z_poprzedniego_dnia(rodzaj, monkeypatch):
    bank = przygotuj_bank("20000")
    with monkeypatch.context() as zegar:
        zegar.setattr(zespol_H, "date", WczorajszaData)
        if rodzaj == "wyplata":
            bank.wyplac(NUMER, 5000)
        elif rodzaj == "przelew":
            bank.przelew(NUMER, ODBIORCA, 5000)
        else:
            bank.wyplac(NUMER, 2000)
            bank.przelew(NUMER, ODBIORCA, 3000)

    assert all(wpis[0] == DZIS - timedelta(days=1) for wpis in bank.konta[NUMER].historia)
    sprawdz_wyplate(bank, Decimal("5000"))


def test_wyplac_wyczerpany_limit_W_L13():
    bank = przygotuj_bank()
    bank.wyplac(NUMER, 5000)
    sprawdz_wyplate(bank, Decimal("0.01"), ValueError)


def test_wyplac_wplata_nie_odnawia_limitu_W_L14():
    bank = przygotuj_bank()
    bank.wyplac(NUMER, 3000)
    bank.wplac(NUMER, 1000)
    sprawdz_wyplate(bank, Decimal("2000.01"), ValueError)


@pytest.mark.parametrize(
    "zablokowane,saldo,kwota,blad",
    [
        pytest.param(True, "1000", "100", KontoZablokowane, id="D1-blokada"),
        pytest.param(False, "1000", "0", ValueError, id="D2-niedodatnia-kwota"),
        pytest.param(False, "50", "100", ValueError, id="D3-brak-srodkow"),
        pytest.param(False, "10000", "6000", ValueError, id="D4-brak-limitu"),
        pytest.param(False, "1000", "100", None, id="D5-sukces"),
    ],
)
def test_wyplac_tablica_decyzyjna(zablokowane, saldo, kwota, blad):
    bank = przygotuj_bank(saldo)
    if zablokowane:
        bank.zablokuj_konto(NUMER)
    sprawdz_wyplate(bank, Decimal(kwota), blad)


def test_wyplac_nieistniejace_konto_W_S1():
    bank = przygotuj_bank()
    stan_przed = stan_banku(bank)
    with pytest.raises(KontoNieIstnieje):
        bank.wyplac(NIEISTNIEJACY, 100)
    assert stan_banku(bank) == stan_przed


def sprawdz_historie(bank, od, do, oczekiwane_wpisy):
    stan_przed = stan_banku(bank)
    wynik = bank.historia_w_okresie(NUMER, od, do)
    assert wynik == oczekiwane_wpisy
    assert stan_banku(bank) == stan_przed


@pytest.mark.parametrize(
    "data_wpisu,uwzgledniony",
    [
        pytest.param(date(2026, 3, 31), False, id="H-B1-przed-poczatkiem"),
        pytest.param(
            OD,
            True,
            id="H-B2-dokladnie-poczatek",
            marks=pytest.mark.xfail(
                strict=True,
                raises=AssertionError,
            ),
        ),
        pytest.param(date(2026, 4, 2), True, id="H-B3-po-poczatku"),
        pytest.param(date(2026, 4, 15), True, id="H-K1-srodek"),
        pytest.param(date(2026, 4, 29), True, id="H-B4-przed-koncem"),
        pytest.param(
            DO,
            True,
            id="H-B5-dokladnie-koniec",
            marks=pytest.mark.xfail(
                strict=True,
                raises=AssertionError,
            ),
        ),
        pytest.param(date(2026, 5, 1), False, id="H-B6-po-koncu"),
    ],
)
def test_historia_klasy_i_granice(data_wpisu, uwzgledniony):
    bank = przygotuj_bank()
    wpis = (data_wpisu, "wplata", Decimal("100"))
    bank.konta[NUMER].historia.append(wpis)
    sprawdz_historie(bank, OD, DO, [wpis] if uwzgledniony else [])


def test_historia_pusta_H_K2():
    sprawdz_historie(przygotuj_bank(), OD, DO, [])


def test_historia_brak_wpisow_w_okresie_H_K3():
    bank = przygotuj_bank()
    bank.konta[NUMER].historia.extend(
        [
            (date(2026, 3, 31), "wplata", Decimal("100")),
            (date(2026, 5, 1), "wyplata", Decimal("50")),
        ]
    )
    sprawdz_historie(bank, OD, DO, [])


def test_historia_mieszane_daty_H_K4():
    bank = przygotuj_bank()
    wpisy = [
        (date(2026, 3, 31), "wplata", Decimal("100")),
        (date(2026, 4, 10), "wplata", Decimal("200")),
        (date(2026, 4, 20), "wyplata", Decimal("50")),
        (date(2026, 5, 1), "wyplata", Decimal("25")),
    ]
    bank.konta[NUMER].historia.extend(wpisy)
    sprawdz_historie(bank, OD, DO, wpisy[1:3])


def test_historia_rozne_typy_operacji_H_K5():
    bank = przygotuj_bank()
    wpisy = [
        (date(2026, 4, 10), "wplata", Decimal("100")),
        (date(2026, 4, 11), "wyplata", Decimal("20")),
        (date(2026, 4, 12), "przelew_wychodzacy", Decimal("30")),
        (date(2026, 4, 13), "przelew_przychodzacy", Decimal("40")),
        (date(2026, 4, 14), "odsetki", Decimal("1")),
    ]
    bank.konta[NUMER].historia.extend(wpisy)
    sprawdz_historie(bank, OD, DO, wpisy)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
)
def test_historia_jeden_dzien_z_wpisem_H_B7():
    bank = przygotuj_bank()
    dzien = date(2026, 4, 15)
    wpis = (dzien, "wplata", Decimal("100"))
    bank.konta[NUMER].historia.append(wpis)
    sprawdz_historie(bank, dzien, dzien, [wpis])


def test_historia_jeden_dzien_bez_wpisu_H_B8():
    bank = przygotuj_bank()
    bank.konta[NUMER].historia.append((OD, "wplata", Decimal("100")))
    sprawdz_historie(bank, date(2026, 4, 15), date(2026, 4, 15), [])


def test_historia_nieistniejace_konto_H_S1():
    bank = przygotuj_bank()
    stan_przed = stan_banku(bank)
    with pytest.raises(KontoNieIstnieje):
        bank.historia_w_okresie(NIEISTNIEJACY, OD, DO)
    assert stan_banku(bank) == stan_przed
