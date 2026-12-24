# Weryfikacja autentyczności podpisu siecią syjamską

Kod i praca inżynierska „Zastosowanie algorytmów sztucznej inteligencji do rozpoznawania autentyczności podpisu” (Politechnika Rzeszowska, WEII, promotor dr inż. Paweł Górka).

Sieć syjamska (splotowa sieć neuronowa trenowana funkcją straty kontrastowej) porównuje dwa zeskanowane podpisy i sprawdza, czy należą do tej samej osoby. Weryfikacja jest niezależna od autora: osoby testowe nie występują w treningu. Dane: zbiór CEDAR (55 osób, po 24 podpisy prawdziwe i 24 fałszerstwa wykwalifikowane).

Wynik końcowy (walidacja krzyżowa, 5 części × 3 ziarna, 50 epok): EER 19,4% ± 3,5 dla fałszerstw wykwalifikowanych i 12,0% ± 1,8 dla fałszerstw losowych (metoda porównawcza – korelacja pikseli: 39,0% i 32,7%).

## Struktura

```
data/          podział osób (writer_split.json), części walidacji krzyżowej (cv_folds.json), pary podpisów (*_pairs.csv)
data/signatures/   obrazy CEDAR (poza gitem, trzeba pobrać)
src/           kod: przygotowanie obrazów, zbiór danych, sieć, metryki, trening, mapa zasłaniania
notebooks/     01 analiza danych, 02 przygotowanie obrazów, 03 eksperymenty, 04 rysunki
notebooks/czcionki/   czcionka Latin Modern do rysunków (taka jak w pracy)
app/           aplikacja Streamlit, skrypt wyboru modelu i plik z progiem decyzji (model_aplikacji.json)
.streamlit/    wygląd aplikacji (kolory, czcionki)
results/       wyniki wszystkich treningów (experiments.csv) i przebiegi treningu (*_historia.json)
models/        zapisane wagi sieci (poza gitem)
docs/          dziennik decyzji, notatki o literaturze, zasady formatowania
praca/         tekst pracy w LaTeX (szablon WEII) i rysunki
```

## Instalacja

Wymagany Python 3.13. Do treningu zalecana jest karta graficzna NVIDIA (na procesorze trening działa, ale dużo wolniej).

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

`requirements.txt` zawiera adres repozytorium PyTorch z obsługą CUDA 12.8. Bez karty NVIDIA (także na Linuksie i macOS) zamiast ostatniego polecenia trzeba zainstalować wersję PyTorch na procesor i pozostałe biblioteki:

```
pip install torch==2.11.0 torchvision==0.26.0
pip install numpy==2.5.2 opencv-python==5.0.0.93 pillow==12.3.0 matplotlib==3.11.2 pandas==3.1.1 streamlit==1.67.0 ipykernel==7.3.0
```

Na Linuksie i macOS środowisko włącza się poleceniem `source venv/bin/activate`.

## Dane

1. Pobrać zbiór „CEDAR-Dataset” z Kaggle: https://www.kaggle.com/datasets/shreelakshmigp/cedardataset
2. Rozpakować tak, żeby obrazy były w `data/signatures/full_org/` (podpisy prawdziwe, `original_<osoba>_<nr>.png`) i `data/signatures/full_forg/` (fałszerstwa, `forgeries_<osoba>_<nr>.png`).

Podział osób, części walidacji krzyżowej i pary podpisów są już w repozytorium. Podział i pary tworzy od nowa notebook 01, a części walidacji krzyżowej notebook 03. Przy tych samych ziarnach wychodzą identyczne pliki.

## Uruchamianie

Notebooki uruchamia się z folderu `notebooks/` (ścieżki są względne), np. w VS Code z rozszerzeniem Jupyter albo w JupyterLab (`pip install jupyterlab`).

- `01_eksploracja_danych.ipynb` – sprawdzenie zbioru, różnica jasności tła, podział osób, pary, metoda porównawcza.
- `02_przygotowanie_obrazow.ipynb` – usuwanie tła, wyrównanie atramentu, wybór obszaru obrazu, sprawdzenie wycinania podpisu ze zdjęcia.
- `03_eksperymenty.ipynb` – wszystkie eksperymenty, walidacja krzyżowa, test na podpisach spoza CEDAR, test kilku wzorców z progiem dobieranym do wzorców i test wyłapywania fałszerstw w zbiorze podpisów.
- `04_rysunki.ipynb` – wszystkie rysunki do pracy, wybór przykładu (osoba 15), mapy cech i mapy zasłaniania. Potrzebuje modelu `models/cv50_fold4_seed1.pt`, a rysunki zapisuje w folderze `praca/figures/`.

W notebooku 03 treningi są wyłączone przełącznikiem `RUN_TRAINING = False` w pierwszej komórce, żeby przypadkowe „Run All” nie uruchomiło wielu godzin obliczeń. Komórki z podsumowaniami czytają gotowe wyniki z `results/`.

Pojedynczy trening z kodu:

```python
from src.train import run_experiment
result, history = run_experiment("nazwa", seed=1, fold=0, epochs=50)
```

Każdy trening dopisuje wiersz do `results/experiments.csv` i zapisuje najlepszy model w `models/`. Trening z tym samym ziarnem na tym samym komputerze daje identyczny wynik. Na innym sprzęcie albo przy innych wersjach bibliotek wyniki mogą się nieznacznie różnić.

## Praca

Tekst jest w `praca/Praca_inzynierska_Pereslucha.tex` (szablon WEII PRz, plik stylu `praca/weiiszablon.sty`). Kompilacja pdfLaTeX, np. rozszerzeniem LaTeX Workshop w VS Code. Rysunki w `praca/figures/` generuje notebook 04, poza zrzutami ekranu aplikacji (`aplikacja_*.png`), które zrobiono ręcznie.

## Aplikacja

Aplikacja ma dwa tryby. W porównaniu z wzorcami sprawdza, czy podpis został złożony przez tę samą osobę co podpisy wzorcowe. W sprawdzaniu zbioru podpisów wskazuje w zbiorze podpisów, które mają należeć do jednej osoby, te odstające od pozostałych (podejrzany jest podpis dalej od pozostałych niż próg i o ponad 20% dalej niż mediana zbioru, a przy progu dobieranym do wzorców o ponad 25% dalej niż mediana). Podpisy można wgrać z plików (zdjęcia albo skany, dowolna liczba wzorców) albo, po pobraniu zbioru CEDAR, wybrać z niego (tylko osoby testowe części 5 walidacji krzyżowej, których podpisy nie były używane podczas treningu modelu). Decyzja zależy od średniej odległości podpisu sprawdzanego od wzorców.

Do wyboru są trzy czułości (łagodna, zrównoważona, ostrożna) oraz próg dobierany do wzorców, przydatny dla zdjęć z innego źródła niż CEDAR. Wgrane zdjęcia są domyślnie przycinane do podpisu, z usunięciem linii formularza. W rozwijanej sekcji są odległości od każdego wzorca, etapy przygotowania obrazów, mapa zasłaniania i dane modelu.

Najlepsze wyniki daje podpis na gładkiej, białej kartce, sfotografowany z góry, przy dobrym świetle. Na kartce w kratkę linie kratki nie są w pełni usuwane i wynik nie jest wiarygodny.

### Uruchamianie

Z głównego folderu projektu (tam jest `.streamlit/config.toml`), po włączeniu środowiska:

```
venv\Scripts\activate
streamlit run app/app.py
```

W PowerShellu pierwsza linia to `.\venv\Scripts\Activate.ps1`. Aplikacja otwiera się w przeglądarce pod adresem http://localhost:8501, a zatrzymuje się ją klawiszami Ctrl+C w terminalu. Obliczenia wykonywane są na procesorze, karta graficzna nie jest potrzebna.

### Model

Aplikacja używa modelu `models/cv50_fold4_seed1.pt` (wynik najbliższy średniej z walidacji krzyżowej). Nazwa pliku, progi trzech czułości i ustawienia przygotowania obrazów są w `app/model_aplikacji.json`, który tworzy skrypt:

```
python app/przygotuj_model.py
```

Wagi sieci nie są w repozytorium. Model jest w archiwum ZIP dołączonym do pracy, wystarczy umieścić go w folderze `models/`. Można go też odtworzyć treningiem `cv50` z notebooka 03 (na tym samym sprzęcie trening jest powtarzalny).
