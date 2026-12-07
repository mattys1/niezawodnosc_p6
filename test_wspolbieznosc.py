from decimal import Decimal
import threading
import time

import pytest

from zespol_H import BankSystem


NUMER_KONTA = "1234567895"
NUMER_ODBIORCY = "1111111119"
LICZBA_WATKOW = 12
LICZBA_OPERACJI_OBCIAZENIOWYCH = 10_000
KWOTA_OBCIAZENIOWEJ_WPLATY = Decimal("10")


# Wynik zalezy od przeplotu watkow, wiec strict=False: test raz przechodzi,
# raz nie, i w obu przypadkach nie psuje CI. Prawdziwy wynik: --runxfail.
@pytest.mark.xfail(
    strict=False,
    raises=AssertionError,
    reason="Znany blad SUT: przelew nie uzywa _lock i gubi aktualizacje salda",
)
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
