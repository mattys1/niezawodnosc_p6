import csv
import math
from pathlib import Path


KATALOG = Path(__file__).resolve().parent


def model(t, n, b):
    return n * (1 - math.exp(-b * t))


def dopasuj(czasy):
    def blad(b):
        wartosci = [1 - math.exp(-b * t) for t in czasy]
        n = sum(i * wartosc for i, wartosc in enumerate(wartosci, 1)) / sum(
            wartosc ** 2 for wartosc in wartosci
        )
        suma = sum((i - n * wartosc) ** 2 for i, wartosc in enumerate(wartosci, 1))
        return suma, n

    lewa, prawa = 0.000001, 1.0
    proporcja = (math.sqrt(5) - 1) / 2
    for _ in range(100):
        b1 = prawa - proporcja * (prawa - lewa)
        b2 = lewa + proporcja * (prawa - lewa)
        if blad(b1)[0] < blad(b2)[0]:
            prawa = b2
        else:
            lewa = b1
    b = (lewa + prawa) / 2
    return blad(b)[1], b


def rysuj_wykres(czasy, n, b):
    szerokosc, wysokosc = 800, 500
    x0, y0, x1, y1 = 75, 430, 760, 45
    maks_czas = math.ceil(max(czasy) / 10) * 10
    maks_usterek = math.ceil(max(n, len(czasy)) / 10) * 10

    def x(t):
        return x0 + t / maks_czas * (x1 - x0)

    def y(liczba):
        return y0 - liczba / maks_usterek * (y0 - y1)

    elementy = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{szerokosc}" height="{wysokosc}" viewBox="0 0 {szerokosc} {wysokosc}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="Arial, sans-serif" font-size="14" fill="#222">',
        '<text x="400" y="25" text-anchor="middle" font-size="19">Model Goel-Okumoto</text>',
        f'<path d="M{x0},{y1} V{y0} H{x1}" fill="none" stroke="#333"/>',
        '<text x="420" y="485" text-anchor="middle">Czas testowania [h]</text>',
        '<text x="18" y="235" text-anchor="middle" transform="rotate(-90 18 235)">Skumulowana liczba usterek</text>',
    ]
    for t in range(0, maks_czas + 1, 10):
        elementy.append(f'<text x="{x(t):.1f}" y="450" text-anchor="middle">{t}</text>')
    for liczba in range(0, maks_usterek + 1, 10):
        elementy.append(f'<text x="65" y="{y(liczba) + 5:.1f}" text-anchor="end">{liczba}</text>')
        elementy.append(f'<path d="M{x0},{y(liczba):.1f} H{x1}" stroke="#ddd"/>')

    krzywa = " ".join(f'{x(t):.1f},{y(model(t, n, b)):.1f}' for t in [maks_czas * i / 200 for i in range(201)])
    elementy.append(f'<polyline points="{krzywa}" fill="none" stroke="#d14938" stroke-width="2.5"/>')
    for i, t in enumerate(czasy, 1):
        elementy.append(f'<circle cx="{x(t):.1f}" cy="{y(i):.1f}" r="3.5" fill="#2463a0"/>')
    elementy.extend([
        '<circle cx="520" cy="65" r="4" fill="#2463a0"/><text x="532" y="70">Dane historyczne</text>',
        '<path d="M510,87 H530" stroke="#d14938" stroke-width="2.5"/><text x="536" y="92">Model</text>',
        '</g></svg>',
    ])
    (KATALOG / "wykres_niezawodnosci.svg").write_text("\n".join(elementy), encoding="utf-8")


def main():
    with (KATALOG / "usterki_historyczne.csv").open(encoding="utf-8", newline="") as plik:
        czasy = sorted(float(wiersz["czas_wykrycia_h"]) for wiersz in csv.DictReader(plik))
    n, b = dopasuj(czasy)
    rysuj_wykres(czasy, n, b)
    print(f"Liczba wykrytych usterek: {len(czasy)}")
    print(f"N = {n:.2f}, b = {b:.5f} 1/h")
    print(f"Szacowana liczba pozostałych usterek: {n - len(czasy):.2f}")
    print("Wykres zapisano w pliku wykres_niezawodnosci.svg")


if __name__ == "__main__":
    main()
