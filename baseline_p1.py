from niezawodnosc_logger import niezawodnosc_logger
from zespol_H import BankSystem, ZewnetrznyProcesor

system = BankSystem()

@niezawodnosc_logger()
def poprawne_utworzenie_konta():
    system.utworz_konto("1234567895", "Jan Kowalski", 10000)
    print("1. konto utworzone, saldo:", system.konta["1234567895"].saldo)


@niezawodnosc_logger()
def nieprawidlowa_suma_kontrolna_ValueError():
    print("2. proba utworzenia konta z bledna suma kontrolna")
    system.utworz_konto("1234567890", "Zla Suma")


@niezawodnosc_logger()
def duplikat_numeru_konta_ValueError():
    print("3. proba utworzenia duplikatu konta")
    system.utworz_konto("1234567895", "Jan Kowalski")


@niezawodnosc_logger()
def poprawna_wplata():
    print("4. wplata 500, saldo:", system.wplac("1234567895", 500))


@niezawodnosc_logger()
def wplata_zerowa_ValueError():
    print("5. proba wplaty zerowej")
    system.wplac("1234567895", 0)


@niezawodnosc_logger()
def wplata_nieliczbowa_TypeError():
    print("6. proba wplaty tekstowej")
    system.wplac("1234567895", "sto zlotych")


@niezawodnosc_logger()
def wyplata_powyzej_salda_ValueError():
    print("7. proba wyplaty powyzej salda")
    system.wyplac("1234567895", 100000)


@niezawodnosc_logger()
def wyplata_powyzej_dziennego_limitu_5000_ValueError():
    print("8. proba wyplaty powyzej dziennego limitu")
    system.wyplac("1234567895", 6000)


@niezawodnosc_logger()
def operacja_na_zablokowanym_koncie_KontoZablokowane():
    system.zablokuj_konto("1234567895")
    print("9. proba wyplaty z zablokowanego konta")
    system.wyplac("1234567895", 100)


@niezawodnosc_logger(False)
def odblokowanie_konta_przywracanie_stanu():
    system.odblokuj_konto("1234567895")


def przygotuj_konta():
    system.utworz_konto("1111111119", "Anna Nowak", 0)
    system.utworz_konto("2468135795", "Bogaty Klient", 2_000_000)


@niezawodnosc_logger()
def przelew_na_nieistniejace_konto_KontoNieIstnieje():
    print("10. proba przelewu na nieistniejace konto")
    system.przelew("1234567895", "0000000000", 100)


@niezawodnosc_logger()
def przelew_powyzej_limitu_systemowego_1000000_ValueError():
    print("11. proba przelewu powyzej limitu systemowego")
    system.przelew("2468135795", "1111111119", 1_000_001)


@niezawodnosc_logger()
def poprawny_przelew_z_kwota_zmiennoprzecinkowa_float_Decimal():
    print("12. przelew 250.75, saldo zrodla:",
          system.przelew("1234567895", "1111111119", 250.75))


@niezawodnosc_logger()
def odsetki_miesiace_1_off_by_one(): #nalicz_odsetki nalicza w petli do miesiace - 1, wiec nie naliczy dla 1 miesiaca
    saldo_przed = system.konta["1234567895"].saldo
    system.nalicz_odsetki("1234567895", roczna_stopa_procentowa=12, miesiace=1)
    print("13. odsetki, miesiace=1:", saldo_przed, "->",
          system.konta["1234567895"].saldo)


@niezawodnosc_logger()
def przelew_zewnetrzny_awaryjny_procesor_ProcesorNiedostepny():
    print("14. przelew zewnetrzny, saldo przed:",
          system.konta["1234567895"].saldo)
    awaryjny = ZewnetrznyProcesor(prawdopodobienstwo_awarii=1.0)
    system.przelew_zewnetrzny("1234567895", "PL1234567890", 50, procesor=awaryjny)


@niezawodnosc_logger()
def przelew_zewnetrzny_zawsze_dostepny_procesor_sukces():
    niezawodny = ZewnetrznyProcesor(prawdopodobienstwo_awarii=0.0)
    wynik = system.przelew_zewnetrzny("1234567895", "PL1234567890", 50,
                                      procesor=niezawodny)
    print("15. przelew zewnetrzny ok ->", wynik,
          "| saldo:", system.konta["1234567895"].saldo)

@niezawodnosc_logger()
def przypadek_16():
    pass


@niezawodnosc_logger(False)
def main():
    poprawne_utworzenie_konta()
    nieprawidlowa_suma_kontrolna_ValueError()
    duplikat_numeru_konta_ValueError()
    poprawna_wplata()
    wplata_zerowa_ValueError()
    wplata_nieliczbowa_TypeError()
    wyplata_powyzej_salda_ValueError()
    wyplata_powyzej_dziennego_limitu_5000_ValueError()
    operacja_na_zablokowanym_koncie_KontoZablokowane()
    odblokowanie_konta_przywracanie_stanu()
    przygotuj_konta()
    przelew_na_nieistniejace_konto_KontoNieIstnieje()
    przelew_powyzej_limitu_systemowego_1000000_ValueError()
    poprawny_przelew_z_kwota_zmiennoprzecinkowa_float_Decimal()
    odsetki_miesiace_1_off_by_one()
    przelew_zewnetrzny_awaryjny_procesor_ProcesorNiedostepny()
    przelew_zewnetrzny_zawsze_dostepny_procesor_sukces()


if __name__ == "__main__":
    main()
