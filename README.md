# Niezawodność systemów informatycznych: projekt, zespół H

Autorzy: Dawid Szołdra, Mateusz Stanek

Testowany system (SUT) to prosty system bankowy w `zespol_H.py`. Zawiera celowo
wstrzyknięte usterki, których nie naprawiamy: testy je wykrywają i dokumentują.

## Uruchomienie

Wymagane: Python 3.14 i [uv](https://docs.astral.sh/uv/).

```bash
uv sync --locked
uv run pytest                         # wszystkie testy
uv run pytest --cov=zespol_H --cov=odpornosc --cov-branch --cov-report=term-missing
uv run pytest --gremlins              # testy mutacyjne
uv run python baseline_p1.py          # scenariusze z loggerem, dopisuje do awarie.jsonl
uv run python model_niezawodnosci.py  # model Goel-Okumoto, nadpisuje wykres SVG
./race_z2.sh                          # 20 prób testu wyścigu w przelewie
```

## Zawartość

| Zajęcia | Pliki |
|---|---|
| 1: baseline, MTTF | `baseline_p1.py`, `niezawodnosc_logger.py`, `awarie_p1.jsonl` (log do sprawozdania) |
| 2–3: pokrycie i testy mutacyjne | `main.py` |
| 4: klasy równoważności, granice, tablica decyzyjna | `test_p4.py` |
| 5: współbieżność i obciążenie | `test_wspolbieznosc.py`, `race_z2.sh`, test sekwencyjny w `main.py` |
| 6: analiza statyczna | bez osobnego kodu, analizowany plik to `zespol_H.py` |
| 7: CI | `.github/workflows/tests.yml` |
| 8: model niezawodności i odporność | `model_niezawodnosci.py`, `usterki_historyczne.csv`, `wykres_niezawodnosci.svg`, `odpornosc.py`, `test_odpornosc.py` |

## Znane usterki SUT (`xfail`)

- `nalicz_odsetki` pomija jeden miesiąc,
- `historia_w_okresie` nie uwzględnia dat granicznych,
- `wyplac` nie odrzuca kwot nieliczbowych wyjątkiem `TypeError`,
- `przelew` nie używa blokady i przy wielu wątkach gubi aktualizacje salda.

Wynik ostatniego testu zależy od przeplotu wątków, dlatego ma `xfail(strict=False)`:
pytest pokazuje `XFAIL` albo `XPASS`, a CI przechodzi w obu przypadkach.
`race_z2.sh` używa `--runxfail`, więc liczy rzeczywiste niepowodzenia.

## CI

GitHub Actions przy każdym pushu na `main` i w pull requestach uruchamia testy
i mierzy pokrycie. Raport trafia do podsumowania przebiegu i do artefaktu `coverage-xml`.
