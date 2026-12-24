import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import streamlit as st
import torch

# Folder projektu, żeby działały importy z src
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.dataset import DATA_DIR, SIGNATURES_DIR, image_path, to_tensor
from src.explain import full_color, occlusion_map, overlay
from src.model import SignatureNet
from src.preprocessing import extract_signature, load_gray, normalize_ink, preprocess, remove_background

# Pliki modelu i obliczenia na procesorze
INFO_FILE = ROOT / "app" / "model_aplikacji.json"
MODELS_DIR = ROOT / "models"
DEVICE = torch.device("cpu")
# Napisy w interfejsie
MY_FILES = "Moje pliki"
EXAMPLE = "Przykład ze zbioru CEDAR"
COMPARE = "Porównanie z wzorcami"
SET_CHECK = "Sprawdzenie zbioru podpisów"
GENUINE = "prawdziwy"
FORGERY = "fałszerstwo"
# Dozwolone formaty obrazów
IMAGE_TYPES = ["png", "jpg", "jpeg", "bmp", "tif", "tiff"]
# Nazwy i opisy trzech czułości
LEVELS = {
    "lagodny": ("Łagodna", "Rzadziej odrzuca prawdziwe podpisy, ale częściej przepuszcza podróbki."),
    "zrownowazony": ("Zrównoważona", "Równowaga między odrzucaniem prawdziwych podpisów a przepuszczaniem podróbek."),
    "ostrozny": ("Ostrożna", "Rzadziej przepuszcza podróbki, ale częściej odrzuca prawdziwe podpisy."),
}
# Najmniej wzorców do progu dobieranego
MIN_PERSONAL = 3
# Sprawdzanie zbioru, współczynniki z notebooka 03, sekcja 13: podpis podejrzany, gdy jest dalej
# od pozostałych niż próg i o ponad 20% dalej niż mediana zbioru, a przy progu dobieranym
# do wzorców, dla zdjęć spoza CEDAR, gdy jest o ponad 25% dalej niż mediana
SET_RATIO = 1.20
SET_RATIO_PERSONAL = 1.25
# Najmniej podpisów w sprawdzanym zbiorze
MIN_SET = 4
# Rozmiary podglądów
THUMB_SIZE = (110, 275)
STEP_SIZE = (130, 325)


# Procent z przecinkiem
def pct(x):
    return f"{x * 100:.1f}".replace(".", ",") + "%"


# Liczba z przecinkiem
def num(x):
    return f"{x:.3f}".replace(".", ",")


# Model wczytywany tylko raz
@st.cache_resource
def load_model():
    with open(INFO_FILE, encoding="utf-8") as f:
        info = json.load(f)
    model = SignatureNet(info["embedding_dim"], info["dropout"])
    model.load_state_dict(torch.load(MODELS_DIR / info["model"], map_location=DEVICE))
    model.eval()
    return model, info


# Osoby testowe z części modelu
@st.cache_data
def test_writers(fold):
    with open(DATA_DIR / "cv_folds.json") as f:
        return json.load(f)[fold]["test"]


# Wektory cech zapamiętane dla tych samych obrazów
@st.cache_data(show_spinner=False)
def embeddings(_model, inputs):
    batch = torch.stack([to_tensor(img) for img in inputs])
    with torch.no_grad():
        return _model.embed(batch).numpy()


# Mapy zasłaniania zapamiętane dla tej samej pary
@st.cache_data(show_spinner=False)
def occlusion_maps(_model, ref_input, test_input):
    ref, test = to_tensor(ref_input), to_tensor(test_input)
    ref_map = occlusion_map(_model, fixed=test, occluded=ref)
    test_map = occlusion_map(_model, fixed=ref, occluded=test)
    return ref_map, test_map


# Ustawienia przygotowania obrazów
def prep_settings(info):
    p = info["przygotowanie"]
    return {"background": p["background"], "ink": p["ink"], "crop": p["crop"], "size": tuple(p["size"])}


# Wczytanie obrazu, plik czytany od początku
def read_image(source):
    if hasattr(source, "seek"):
        source.seek(0)
    return load_gray(source)


# Ostrzeżenia o jakości zdjęcia
def quality_warnings(img):
    warnings = []
    h, w = img.shape
    # Za mała rozdzielczość
    if min(h, w) < 100:
        warnings.append(f"obraz ma małą rozdzielczość ({w}×{h} pikseli), więc szczegóły podpisu mogą być nieczytelne")
    # Ciemne tło
    threshold, _ = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    background = img[img > threshold]
    if background.size and np.median(background) < 170:
        warnings.append("tło jest ciemne albo nierówno oświetlone")
    # Za mało albo za dużo atramentu
    ink_share = np.mean(img <= threshold)
    if ink_share < 0.002:
        warnings.append("na obrazie prawie nie ma atramentu")
    elif ink_share > 0.4:
        warnings.append("duża część obrazu jest ciemna, możliwe, że oprócz podpisu widać cień albo inne obiekty")
    return warnings


# Wczytanie i przygotowanie jednego podpisu z etapami do podglądu
def load_signature(source, name, prep, extract):
    original = read_image(source)
    warnings = quality_warnings(original)
    image = original
    steps = [("Oryginał", original)]
    # Opcjonalne wycięcie podpisu ze zdjęcia
    if extract:
        cut = extract_signature(original)
        if cut is None:
            warnings.append("nie udało się automatycznie wyciąć podpisu, użyto całego obrazu")
        else:
            image = cut
            steps.append(("Wycięty podpis", cut))
    # Etapy przygotowania do podglądu
    clean, _ = remove_background(image)
    steps.append(("Po usunięciu tła", clean))
    if prep["ink"]:
        steps.append(("Po wyrównaniu atramentu", normalize_ink(clean)))
    # Obraz dla sieci
    network_input = preprocess(image, **prep)
    h, w = prep["size"]
    steps.append((f"Wejście sieci {h}×{w}", network_input))
    return {"name": name, "input": network_input, "steps": steps, "warnings": warnings, "preview": image}


# Obraz dopasowany do podglądu bez rozciągania
def display_image(img, size):
    target_h, target_w = size
    h, w = img.shape
    scale = min(target_h / h, target_w / w)
    new_h, new_w = max(1, round(h * scale)), max(1, round(w * scale))
    interpolation = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
    resized = cv2.resize(img, (new_w, new_h), interpolation=interpolation)
    canvas = np.full((target_h, target_w), int(np.median(img)), dtype=np.uint8)
    top, left = (target_h - new_h) // 2, (target_w - new_w) // 2
    canvas[top:top + new_h, left:left + new_w] = resized
    return canvas


# Miniatury podpisów w kolumnach
def show_thumbnails(signatures, columns=4):
    for start in range(0, len(signatures), columns):
        cols = st.columns(columns)
        for col, sig in zip(cols, signatures[start:start + columns]):
            col.image(display_image(sig["preview"], THUMB_SIZE), caption=sig["name"])


# Wszystkie ostrzeżenia w jednej ramce
def show_warnings(signatures):
    lines = [f"- {sig['name']}: {warning}" for sig in signatures for warning in sig["warnings"]]
    if lines:
        st.warning("Uwagi do wgranych obrazów:\n" + "\n".join(lines))


# Słowny opis podobieństwa zależny od stosunku odległości do progu
def similarity_label(distance, threshold):
    ratio = distance / threshold
    if ratio < 0.6:
        return "bardzo podobny do wzorców"
    if ratio < 0.9:
        return "podobny do wzorców"
    if ratio <= 1.1:
        return "na granicy, warto porównać podpisy samodzielnie"
    if ratio <= 1.5:
        return "wyraźnie różny od wzorców"
    return "bardzo różny od wzorców"


# Pasek z granicą decyzji i położeniem wyniku
def distance_bar(distance, threshold):
    scale = max(2 * threshold, distance * 1.1)
    marker = min(distance / scale, 1) * 100
    limit = threshold / scale * 100
    st.html(
        '<div style="position:relative; height:18px; border-radius:9px; margin:0.5rem 0 0.25rem 0; '
        f'background:linear-gradient(to right, #2ea043 0%, #2ea043 {limit:.1f}%, #d1242f {limit:.1f}%, #d1242f 100%); '
        'opacity:0.85">'
        f'<div style="position:absolute; left:{limit:.1f}%; top:-4px; width:2px; height:26px; background:#555"></div>'
        f'<div style="position:absolute; left:calc({marker:.1f}% - 8px); top:-3px; width:16px; height:24px; '
        'border-radius:4px; background:#fff; border:2px solid #222"></div></div>'
        '<div style="display:flex; justify-content:space-between; font-size:0.8rem; opacity:0.7">'
        '<span>podpisy podobne</span><span>granica decyzji</span><span>podpisy różne</span></div>'
    )


# Legenda kolorów mapy zasłaniania
def legend(left, right, note=""):
    st.html(
        '<div style="display:flex; align-items:center; gap:0.75rem; font-size:0.875rem">'
        f'<span>{left}</span>'
        f'<div style="width:240px; height:12px; border-radius:3px; '
        f'background:linear-gradient(to right, {full_color(-1)}, #ffffff, {full_color(1)})"></div>'
        f'<span>{right}</span>'
        f'<span style="opacity:0.6">{note}</span></div>'
    )


# Wybór osoby i podpisów w trybie przykładów
def choose_examples(writers):
    col_writer, col_count = st.columns(2)
    writer = col_writer.selectbox("Osoba", writers)
    count = col_count.slider("Liczba podpisów wzorcowych", 1, 10, 5)
    col_kind, col_number = st.columns(2)
    kind = col_kind.selectbox("Podpis do sprawdzenia", [GENUINE, FORGERY])
    # Podpis prawdziwy spoza wzorców
    first = count + 1 if kind == GENUINE else 1
    number = col_number.number_input("Numer podpisu do sprawdzenia", first, 24, max(first, 12))
    references = [f"original_{writer}_{i}.png" for i in range(1, count + 1)]
    checked = f"{'original' if kind == GENUINE else 'forgeries'}_{writer}_{number}.png"
    return [(image_path(n), n) for n in references], (image_path(checked), checked), kind == GENUINE


# Wybór osoby oraz liczby podpisów prawdziwych i fałszerstw w zbiorze
def choose_example_set(writers):
    col_writer, col_genuine, col_forgery = st.columns(3)
    writer = col_writer.selectbox("Osoba", writers, key="set_writer")
    n_genuine = col_genuine.slider("Liczba podpisów prawdziwych", 3, 24, 10)
    n_forgery = col_forgery.slider("Liczba fałszerstw", 0, 5, 2)
    names = ([f"original_{writer}_{i}.png" for i in range(1, n_genuine + 1)]
             + [f"forgeries_{writer}_{i}.png" for i in range(1, n_forgery + 1)])
    # Stała kolejność wymieszanych podpisów
    order = np.random.default_rng(0).permutation(len(names))
    names = [names[i] for i in order]
    return [(image_path(n), n) for n in names], [n.startswith("original") for n in names]


# Etapy przygotowania wybranego podpisu
def show_steps(signatures):
    options = [sig["name"] for sig in signatures]
    chosen = st.selectbox("Podpis", options, index=len(options) - 1)
    sig = signatures[options.index(chosen)]
    for col, (caption, img) in zip(st.columns(len(sig["steps"])), sig["steps"]):
        col.image(display_image(img, STEP_SIZE), caption=caption)


# Wyszukanie podpisów odstających od pozostałych w zbiorze
def check_set(signatures, threshold, threshold_note, personal, truth=None):
    vectors = embeddings(model, tuple(sig["input"] for sig in signatures))
    pairwise = np.linalg.norm(vectors[:, None] - vectors[None], axis=2)
    # Średnia odległość każdego podpisu od pozostałych
    scores = pairwise.sum(axis=1) / (len(signatures) - 1)
    median = float(np.median(scores))
    # Przy zdjęciach spoza CEDAR sam warunek względny, bo stały próg jest dla nich za łagodny
    if personal:
        ratio = SET_RATIO_PERSONAL
        suspicious = scores > ratio * median
        rule = f"jest o ponad {round((ratio - 1) * 100)}% większa od mediany w zbiorze ({num(median)})"
    else:
        ratio = SET_RATIO
        suspicious = (scores > threshold) & (scores > ratio * median)
        rule = (f"jest większa od granicy {num(threshold)} ({threshold_note}) i jednocześnie o ponad "
                f"{round((ratio - 1) * 100)}% większa od mediany w zbiorze ({num(median)})")

    st.divider()
    if suspicious.any():
        k = int(suspicious.sum())
        verb = "odstają" if k % 10 in (2, 3, 4) and k % 100 not in (12, 13, 14) else "odstaje"
        st.error(f"### Znaleziono podejrzane podpisy\n{k} z {len(signatures)} podpisów wyraźnie {verb} od pozostałych.")
        st.write("Podejrzane podpisy:")
        show_thumbnails([sig for sig, flag in zip(signatures, suspicious) if flag], columns=6)
    else:
        st.success("### Brak podejrzanych podpisów\nŻaden podpis nie odstaje wyraźnie od pozostałych.")
    st.caption(f"Podpis jest podejrzany, gdy jego średnia odległość od pozostałych podpisów {rule}. "
               "Wynik jest wiarygodny tylko wtedy, gdy większość podpisów w zbiorze jest prawdziwa.")
    # Dla przykładów porównanie z prawdziwym rodzajem podpisów
    if truth is not None:
        truth = np.array(truth)
        n_forgery = int((~truth).sum())
        found = int((suspicious & ~truth).sum())
        false_alarms = int((suspicious & truth).sum())
        forgery_text = f"Wykryto {found} z {n_forgery} fałszerstw, a " if n_forgery else "W zbiorze nie ma fałszerstw, a "
        st.write(f"{forgery_text}błędnie oznaczono {false_alarms} z {int(truth.sum())} podpisów prawdziwych.")

    # Tabela od najbardziej odstającego podpisu
    order = np.argsort(-scores)
    table = {"podpis": [signatures[i]["name"] for i in order],
             "średnia odległość od pozostałych": [num(scores[i]) for i in order],
             "względem mediany": [f"{scores[i] / median:.2f}".replace(".", ",") + " ×" for i in order],
             "ocena": ["podejrzany" if suspicious[i] else "zgodny z pozostałymi" for i in order]}
    if truth is not None:
        table["w zbiorze CEDAR"] = [GENUINE if truth[i] else FORGERY for i in order]
    st.dataframe(pd.DataFrame(table), hide_index=True)

    with st.expander("Szczegóły dla zaawansowanych"):
        tab_pairs, tab_steps = st.tabs(["Odległości między podpisami", "Przygotowanie obrazów"])
        with tab_pairs:
            names = [sig["name"] for sig in signatures]
            st.dataframe(pd.DataFrame([["–" if i == j else num(v) for j, v in enumerate(row)]
                                       for i, row in enumerate(pairwise)], index=names, columns=names))
        with tab_steps:
            show_steps(signatures)


# Ustawienia strony i ukrycie paska narzędzi obrazów
st.set_page_config(page_title="Weryfikacja podpisu", layout="wide")
st.html('<style>[data-testid="stElementToolbar"] { display: none !important; }</style>')
# Model, progi i osoby testowe
model, info = load_model()
prep = prep_settings(info)
levels = info["poziomy"]
writers = test_writers(info["czesc"])

# Panel boczny ze wskazówkami i ustawieniami
with st.sidebar:
    st.header("Jak przygotować zdjęcie")
    st.markdown(
        "- podpis na czystej, białej kartce, najlepiej bez linii i kratki,\n"
        "- zdjęcie z góry, przy dobrym świetle i bez cienia,\n"
        "- na jednym zdjęciu tylko jeden podpis,\n"
        "- kilka podpisów wzorcowych daje pewniejszy wynik niż jeden."
    )
    st.header("Ustawienia")
    # Wybór czułości
    level = st.radio("Czułość", list(LEVELS), index=1, format_func=lambda key: LEVELS[key][0])
    st.caption(LEVELS[level][1])
    # Przełącznik progu dobieranego
    personal = st.toggle("Dobierz próg do moich wzorców",
                         help=f"Wymaga co najmniej {MIN_PERSONAL} podpisów wzorcowych. Granica decyzji jest wtedy "
                              "ustalana na podstawie tego, jak bardzo różnią się między sobą Twoje wzorce. "
                              "Przydaje się dla zdjęć i skanów z innego źródła niż zbiór CEDAR, na którym "
                              "trenowano sieć. Dla podobnych skanów lepiej działa stały próg. Przy sprawdzaniu zbioru "
                              "podpis jest wtedy oceniany tylko względem pozostałych podpisów zbioru.")
    # Przełącznik wycinania podpisu
    extract = st.toggle("Automatycznie wycinaj podpis ze zdjęcia", value=True,
                        help="Usuwa linie formularza i puste tło wokół podpisu. Dotyczy tylko wgranych plików.")
    st.divider()
    # Zastrzeżenie
    st.caption("Wynik jest pomocą przy ocenie podpisu i nie zastępuje opinii biegłego z zakresu badania pisma. "
               "Sieć trenowano na skanach podpisów ze zbioru CEDAR, dla zdjęć z telefonu wynik może być mniej pewny.")

# Tytuł i opis
st.title("Weryfikacja autentyczności podpisu")
st.write("Aplikacja porównuje podpis sprawdzany z podpisami wzorcowymi i ocenia, czy złożyła go ta sama osoba, "
         "albo wskazuje w zbiorze podpisów jednej osoby te, które odstają od pozostałych.")

# Porównanie z wzorcami albo sprawdzenie całego zbioru
task = st.radio("Zadanie", [COMPARE, SET_CHECK], horizontal=True, label_visibility="collapsed")

# Tryb przykładów tylko gdy jest zbiór CEDAR
sources = [MY_FILES, EXAMPLE] if (SIGNATURES_DIR / "full_org").exists() else [MY_FILES]
source = st.radio("Źródło podpisów", sources, horizontal=True, label_visibility="collapsed")

# Sprawdzenie zbioru podpisów bez osobnych wzorców
if task == SET_CHECK:
    set_truth = None
    if source == MY_FILES:
        set_files = st.file_uploader(f"Podpisy, które mają należeć do jednej osoby (co najmniej {MIN_SET})",
                                     type=IMAGE_TYPES, accept_multiple_files=True, key="set") or []
        set_signatures = [load_signature(f, f.name, prep, extract) for f in set_files]
    else:
        st.caption("Przykłady pochodzą od osób testowych, których podpisy nie były używane podczas treningu sieci.")
        set_sources, set_truth = choose_example_set(writers)
        set_signatures = [load_signature(path, name, prep, False) for path, name in set_sources]
    if set_signatures:
        show_thumbnails(set_signatures, columns=6)
    show_warnings(set_signatures)
    if len(set_signatures) < MIN_SET:
        st.info(f"Dodaj co najmniej {MIN_SET} podpisy, które mają należeć do jednej osoby.")
        st.stop()
    check_set(set_signatures, levels[level]["prog"], f"czułość: {LEVELS[level][0].lower()}", personal, set_truth)
    st.stop()

truth = None
# Wgrywanie własnych plików
if source == MY_FILES:
    col_ref, col_test = st.columns(2, gap="large")
    with col_ref:
        st.subheader("1. Podpisy wzorcowe")
        ref_files = st.file_uploader("Twoje prawdziwe podpisy (można kilka naraz)", type=IMAGE_TYPES,
                                     accept_multiple_files=True, key="refs") or []
    with col_test:
        st.subheader("2. Podpis do sprawdzenia")
        test_file = st.file_uploader("Podpis, który chcesz sprawdzić", type=IMAGE_TYPES, key="test")
    references = [load_signature(f, f.name, prep, extract) for f in ref_files]
    checked = load_signature(test_file, test_file.name, prep, extract) if test_file else None
# Przykład ze zbioru CEDAR, bez wycinania
else:
    st.caption("Przykłady pochodzą od osób testowych, których podpisy nie były używane podczas treningu sieci.")
    ref_sources, test_source, truth = choose_examples(writers)
    references = [load_signature(path, name, prep, False) for path, name in ref_sources]
    checked = load_signature(test_source[0], test_source[1], prep, False)

# Miniatury wzorców i podpisu sprawdzanego
col_ref, col_test = st.columns(2, gap="large")
with col_ref:
    if references:
        show_thumbnails(references, columns=3)
with col_test:
    if checked:
        show_thumbnails([checked], columns=2)
show_warnings(references + ([checked] if checked else []))

# Bez obu podpisów nie ma czego porównać
if not references or checked is None:
    st.info("Dodaj co najmniej jeden podpis wzorcowy i podpis do sprawdzenia.")
    st.stop()

# Wektory cech i średnia odległość od wzorców
vectors = embeddings(model, tuple(sig["input"] for sig in references + [checked]))
ref_vectors, test_vector = vectors[:-1], vectors[-1]
distances = np.linalg.norm(ref_vectors - test_vector, axis=1)
distance = float(distances.mean())
# Odległości między samymi wzorcami
pairwise = np.linalg.norm(ref_vectors[:, None] - ref_vectors[None], axis=2)

# Próg z wybranej czułości
threshold = levels[level]["prog"]
threshold_note = f"czułość: {LEVELS[level][0].lower()}"
# Próg dobierany do wzorców
if personal:
    if len(references) < MIN_PERSONAL:
        st.warning(f"Do dobrania progu potrzeba co najmniej {MIN_PERSONAL} podpisów wzorcowych, "
                   f"użyto progu dla czułości „{LEVELS[level][0].lower()}”.")
    else:
        # Średnia odległość każdego wzorca od pozostałych, próg to największa z nich
        leave_one_out = pairwise.sum(axis=1) / (len(references) - 1)
        threshold = float(leave_one_out.max())
        threshold_note = "próg dobrany do Twoich wzorców"
# Decyzja
accepted = distance <= threshold

# Wynik w zielonej albo czerwonej ramce
st.divider()
col_result, col_numbers = st.columns([3, 2], gap="large")
with col_result:
    if accepted:
        st.success(f"### Podpis zgodny ze wzorcami\nPodpis jest {similarity_label(distance, threshold)}.")
    else:
        st.error(f"### Podpis niezgodny ze wzorcami\nPodpis jest {similarity_label(distance, threshold)}.")
    distance_bar(distance, threshold)
    # Dla przykładów porównanie z prawdziwym rodzajem podpisu
    if truth is not None:
        correct = truth == accepted
        st.write(f"W zbiorze CEDAR jest to **{'podpis prawdziwy' if truth else 'fałszerstwo'}**, "
                 f"więc decyzja aplikacji jest **{'poprawna' if correct else 'błędna'}**.")
# Liczby obok wyniku
with col_numbers:
    st.metric("Średnia odległość od wzorców", num(distance))
    st.metric("Granica decyzji", num(threshold), help=threshold_note)
    st.caption(f"Porównano z {len(references)} {'wzorcem' if len(references) == 1 else 'wzorcami'}, {threshold_note}.")

# Szczegóły w zakładkach
with st.expander("Szczegóły dla zaawansowanych"):
    tab_refs, tab_steps, tab_map, tab_model = st.tabs(
        ["Odległości", "Przygotowanie obrazów", "Mapa zasłaniania", "Model"])
    # Odległości od każdego wzorca i między wzorcami
    with tab_refs:
        table = pd.DataFrame({"podpis wzorcowy": [sig["name"] for sig in references],
                              "odległość": [num(d) for d in distances],
                              "decyzja dla tej pary": ["zgodny" if d <= threshold else "niezgodny" for d in distances]})
        st.dataframe(table, hide_index=True)
        st.caption("Decyzja zależy od średniej odległości od wszystkich wzorców. Wektory cech mają długość 1, "
                   "więc odległość mieści się w przedziale od 0 do 2.")
        if len(references) >= 2:
            names = [sig["name"] for sig in references]
            st.write("Odległości między podpisami wzorcowymi:")
            st.dataframe(pd.DataFrame([["–" if i == j else num(v) for j, v in enumerate(row)]
                                       for i, row in enumerate(pairwise)],
                                      index=names, columns=names))
    # Etapy przygotowania wybranego podpisu
    with tab_steps:
        show_steps(references + [checked])
    # Mapa zasłaniania liczona dopiero po włączeniu
    with tab_map:
        st.caption("Mapa pokazuje, jak zmienia się odległość po zasłonięciu kolejnych fragmentów obrazu. "
                   "Kolor czerwony oznacza, że po zasłonięciu fragmentu odległość rośnie, a niebieski, że maleje.")
        # Domyślnie najbliższy wzorzec
        nearest = int(np.argmin(distances))
        ref_name = st.selectbox("Podpis wzorcowy do porównania", [sig["name"] for sig in references], index=nearest)
        reference = references[[sig["name"] for sig in references].index(ref_name)]
        if st.toggle("Oblicz mapę", key="occlusion"):
            with st.spinner("Obliczanie…"):
                ref_map, test_map = occlusion_maps(model, reference["input"], checked["input"])
            # Wspólna skala obu map
            limit = max(np.abs(ref_map).max(), np.abs(test_map).max(), 1e-6)
            col_a, col_b = st.columns(2, gap="large")
            col_a.image(overlay(reference["input"], ref_map, limit), caption="Podpis wzorcowy")
            col_b.image(overlay(checked["input"], test_map, limit), caption="Podpis sprawdzany")
            legend(f"−{num(limit)}", f"+{num(limit)}", "zmiana odległości po zasłonięciu fragmentu")
    # Model i błędy trzech czułości
    with tab_model:
        st.write(f"Plik modelu: `{info['model']}` (część {info['czesc'] + 1} walidacji krzyżowej, ziarno {info['ziarno']})")
        rows = [{"czułość": LEVELS[key][0], "próg": num(v["prog"]),
                 "przepuszczone fałszerstwa wykwalifikowane (FAR)": pct(v["far_wykwalifikowane"]),
                 "odrzucone podpisy prawdziwe (FRR)": pct(v["frr"]),
                 "przepuszczone podpisy innych osób": pct(v["far_losowe"])} for key, v in levels.items()]
        st.dataframe(pd.DataFrame(rows), hide_index=True)
        st.caption("Wartości zmierzone na zbiorze testowym CEDAR dla par z jednym podpisem wzorcowym. "
                   "Progi wyznaczono na zbiorze walidacyjnym.")
