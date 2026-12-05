# Dane

- `signatures/` – obrazy zbioru CEDAR (poza gitem, instrukcja pobrania w głównym README): `full_org/` podpisy prawdziwe, `full_forg/` fałszerstwa wykwalifikowane
- `writer_split.json` – podział 55 osób na zbiory treningowy (35), walidacyjny (10) i testowy (10)
- `cv_folds.json` – 5 części walidacji krzyżowej (34 / 10 / 11 osób)
- `genuine_pairs.csv`, `skilled_forgery_pairs.csv`, `random_forgery_pairs.csv` – pary podpisów dla podziału stałego
- `wlasne_podpisy/` – 11 podpisów prawdziwych autora pracy (`prawdziwy_01`–`11`) i 11 fałszerstw wykonanych przez 11 różnych osób (`falszerstwo_01`–`11`), wycięte z jednego zdjęcia kartki; poza gitem, używane w teście na własnych podpisach (notebook 03, sekcja 12, i rysunek w notebooku 04)

Pliki JSON i CSV tworzy notebook `01_eksploracja_danych.ipynb` (podział i pary) oraz `03_eksperymenty.ipynb` (części walidacji krzyżowej).
