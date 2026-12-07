#!/usr/bin/env bash

passes=0
failures=0

for ((i = 1; i <= 20; i++)); do
  if uv run pytest test_wspolbieznosc.py --runxfail \
	  -k test_wspolbiezne_przelewy_nie_gubia_aktualizacji_salda &> /dev/null; then
    ((passes++))
  else
    ((failures++))
  fi
done

echo "Zaliczono=$passes Blad=$failures z 20 prob"
