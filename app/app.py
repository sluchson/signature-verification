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


# Progi czułości z pliku albo jeden próg ze starszej wersji
def levels_of(info):
    if "poziomy" in info:
        return {key: info["poziomy"][key] for key in LEVELS if key in info["poziomy"]}
    t = info["test"]
    return {"zrownowazony": {"prog": info["prog_odleglosci"], "far_wykwalifikowane": t["far_wykwalifikowane"],
                             "frr": t["frr_wykwalifikowane"], "far_losowe": t["far_losowe"]}}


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


# Ustawienia strony i ukrycie paska narzędzi obrazów
st.set_page_config(page_title="Weryfikacja podpisu", layout="wide")
st.html('<style>[data-testid="stElementToolbar"] { display: none !important; }</style>')
# Model, progi i osoby testowe
model, info = load_model()
prep = prep_settings(info)
levels = levels_of(info)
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
    level = st.radio("Czułość", list(levels), index=list(levels).index("zrownowazony") if "zrownowazony" in levels else 0,
                     format_func=lambda key: LEVELS[key][0])
    st.caption(LEVELS[level][1])
    # Przełącznik progu dobieranego
    personal = st.toggle("Dobierz próg do moich wzorców",
                         help=f"Wymaga co najmniej {MIN_PERSONAL} podpisów wzorcowych. Granica decyzji jest wtedy "
                              "ustalana na podstawie tego, jak bardzo różnią się między sobą Twoje wzorce. "
                              "Przydaje się dla zdjęć i skanów z innego źródła niż zbiór CEDAR, na którym "
                              "trenowano sieć. Dla podobnych skanów lepiej działa stały próg.")
    # Przełącznik wycinania podpisu
    extract = st.toggle("Automatycznie wycinaj podpis ze zdjęcia", value=True,
                        help="Usuwa linie formularza i puste tło wokół podpisu. Dotyczy tylko wgranych plików.")
    st.divider()
    # Zastrzeżenie
    st.caption("Wynik jest pomocą przy ocenie podpisu i nie zastępuje opinii biegłego z zakresu badania pisma. "
               "Sieć trenowano na skanach podpisów ze zbioru CEDAR, dla zdjęć z telefonu wynik może być mniej pewny.")

# Tytuł i opis
st.title("Weryfikacja autentyczności podpisu")
st.write("Aplikacja porównuje podpis sprawdzany z podpisami wzorcowymi i ocenia, czy złożyła go ta sama osoba. "
         "Najlepiej dodać kilka prawdziwych podpisów jako wzorce.")

# Tryb przykładów tylko gdy jest zbiór CEDAR
sources = [MY_FILES, EXAMPLE] if (SIGNATURES_DIR / "full_org").exists() else [MY_FILES]
source = st.radio("Źródło podpisów", sources, horizontal=True, label_visibility="collapsed")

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
        pairwise = np.linalg.norm(ref_vectors[:, None] - ref_vectors[None], axis=2)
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
    st.metric("Granica decyzji", num(threshold), help=threshold_note, delta=None)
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
            pairwise = np.linalg.norm(ref_vectors[:, None] - ref_vectors[None], axis=2)
            np.fill_diagonal(pairwise, np.nan)
            names = [sig["name"] for sig in references]
            st.write("Odległości między podpisami wzorcowymi:")
            st.dataframe(pd.DataFrame([["–" if np.isnan(v) else num(v) for v in row] for row in pairwise],
                                      index=names, columns=names))
    # Etapy przygotowania wybranego podpisu
    with tab_steps:
        options = [sig["name"] for sig in references + [checked]]
        chosen = st.selectbox("Podpis", options, index=len(options) - 1)
        sig = (references + [checked])[options.index(chosen)]
        for col, (caption, img) in zip(st.columns(len(sig["steps"])), sig["steps"]):
            col.image(display_image(img, STEP_SIZE), caption=caption)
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
