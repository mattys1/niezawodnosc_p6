import random
import unittest
from decimal import Decimal
from unittest.mock import call, patch

from odpornosc import CircuitBreaker, przelew_z_ponawianiem
from zespol_H import BankSystem, ProcesorNiedostepny, ZewnetrznyProcesor


class TestOdpornosci(unittest.TestCase):
    def setUp(self):
        self.bank = BankSystem()
        self.konto = self.bank.utworz_konto("1234567895", "Jan Kowalski", 1000)
        self.numer_docelowy = "PL1234567890"

    @patch("odpornosc.time.sleep")
    def test_retry_po_dwoch_awariach(self, sleep):
        procesor = ZewnetrznyProcesor(0.3, generator=random.Random(4))

        wynik = przelew_z_ponawianiem(
            self.bank, self.konto.numer, self.numer_docelowy, 50, procesor
        )

        self.assertEqual(wynik["numer_referencyjny"], "REF000003")
        self.assertEqual(procesor.licznik_wywolan, 3)
        self.assertEqual(sleep.call_args_list, [call(1), call(2)])
        self.assertEqual(self.konto.saldo, Decimal("950"))
        self.assertEqual(len(self.konto.historia), 1)

    @patch("odpornosc.time.sleep")
    def test_retry_po_wyczerpaniu_prob(self, sleep):
        procesor = ZewnetrznyProcesor(1.0)

        with self.assertRaises(ProcesorNiedostepny):
            przelew_z_ponawianiem(
                self.bank, self.konto.numer, self.numer_docelowy, 50, procesor
            )

        self.assertEqual(procesor.licznik_wywolan, 3)
        self.assertEqual(sleep.call_args_list, [call(1), call(2)])
        self.assertEqual(self.konto.saldo, Decimal("1000"))
        self.assertEqual(self.konto.historia, [])

    @patch("odpornosc.time.sleep")
    def test_retry_nie_ponawia_bledu_danych(self, sleep):
        procesor = ZewnetrznyProcesor(0.0)

        with self.assertRaises(ValueError):
            przelew_z_ponawianiem(
                self.bank, self.konto.numer, self.numer_docelowy, 0, procesor
            )

        self.assertEqual(procesor.licznik_wywolan, 0)
        sleep.assert_not_called()

    @patch("odpornosc.time.monotonic")
    def test_circuit_breaker_blokuje_i_wznawia(self, zegar):
        zegar.return_value = 100
        procesor = ZewnetrznyProcesor(0.3, generator=random.Random(4))
        breaker = CircuitBreaker(procesor, limit_bledow=2, czas_przerwy=30)

        for _ in range(2):
            with self.assertRaises(ProcesorNiedostepny):
                self.bank.przelew_zewnetrzny(
                    self.konto.numer, self.numer_docelowy, 50, procesor=breaker
                )
        with self.assertRaisesRegex(ProcesorNiedostepny, "otwarty"):
            self.bank.przelew_zewnetrzny(
                self.konto.numer, self.numer_docelowy, 50, procesor=breaker
            )
        self.assertEqual(procesor.licznik_wywolan, 2)
        self.assertEqual(self.konto.saldo, Decimal("1000"))

        zegar.return_value = 130
        wynik = self.bank.przelew_zewnetrzny(
            self.konto.numer, self.numer_docelowy, 50, procesor=breaker
        )
        self.assertEqual(wynik["numer_referencyjny"], "REF000003")
        self.assertEqual(breaker.liczba_bledow, 0)
        self.assertEqual(self.konto.saldo, Decimal("950"))
        self.assertEqual(len(self.konto.historia), 1)


if __name__ == "__main__":
    unittest.main()
