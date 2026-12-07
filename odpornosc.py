import time

from zespol_H import ProcesorNiedostepny


def przelew_z_ponawianiem(bank, numer_z, numer_docelowy, kwota, procesor=None, maks_prob=3):
    if maks_prob < 1:
        raise ValueError("Liczba prób musi być dodatnia")

    for proba in range(1, maks_prob + 1):
        try:
            return bank.przelew_zewnetrzny(numer_z, numer_docelowy, kwota, procesor=procesor)
        except ProcesorNiedostepny:
            if proba == maks_prob:
                raise
            time.sleep(2 ** (proba - 1))


class CircuitBreaker:
    def __init__(self, procesor, limit_bledow=3, czas_przerwy=30):
        if limit_bledow < 1 or czas_przerwy < 0:
            raise ValueError("Nieprawidłowe ustawienia circuit breakera")
        self.procesor = procesor
        self.limit_bledow = limit_bledow
        self.czas_przerwy = czas_przerwy
        self.liczba_bledow = 0
        self.otwarty_do = 0

    def wyslij_przelew(self, numer_docelowy, kwota):
        if self.otwarty_do and time.monotonic() < self.otwarty_do:
            raise ProcesorNiedostepny("Circuit breaker jest otwarty")

        try:
            wynik = self.procesor.wyslij_przelew(numer_docelowy, kwota)
        except ProcesorNiedostepny:
            self.liczba_bledow += 1
            if self.liczba_bledow >= self.limit_bledow:
                self.otwarty_do = time.monotonic() + self.czas_przerwy
            raise

        self.liczba_bledow = 0
        self.otwarty_do = 0
        return wynik
