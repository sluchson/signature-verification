"""Aplikacja do porównywania dwóch podpisów siecią syjamską.

Uruchamianie z głównego folderu projektu:
    streamlit run app/app.py
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import streamlit as st
import torch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.dataset import DATA_DIR, SIGNATURES_DIR, image_path, to_tensor
from src.model import SignatureNet
from src.preprocessing import load_gray, normalize_ink, preprocess, remove_background
from src.explain import full_color, occlusion_map, overlay

INFO_FILE = ROOT / "app" / "model_aplikacji.json"
MODELS_DIR = ROOT / "models"
DEVICE = torch.device("cpu")
UPLOAD = "Wgraj plik"
EXAMPLE = "Przykład z CEDAR"
GENUINE = "prawdziwy"
FORGERY = "fałszerstwo wykwalifikowane"
PREVIEW_SIZE = (180, 450)
STEP_SIZE = (130, 325)


def pct(x):
    return f"{x * 100:.1f}".replace(".", ",") + "%"


def num(x):
    return f"{x:.3f}".replace(".", ",")


@st.cache_resource
def load_model():
    with open(INFO_FILE, encoding="utf-8") as f:
        info = json.load(f)
    model = SignatureNet(info["embedding_dim"], info["dropout"])
    model.load_state_dict(torch.load(MODELS_DIR / info["model"], map_location=DEVICE))
    model.eval()
    return model, info


@st.cache_data
def test_writers(fold):
    with open(DATA_DIR / "cv_folds.json") as f:
        return json.load(f)[fold]["test"]

@st.cache_data(show_spinner=False)
def occlusion_maps(_model, ref_input, test_input):
    ref, test = to_tensor(ref_input), to_tensor(test_input)
    ref_map = occlusion_map(_model, fixed=test, occluded=ref)
    test_map = occlusion_map(_model, fixed=ref, occluded=test)
    return ref_map, test_map


def legend(left, right, note=""):
    st.html(
        '<div style="display:flex; align-items:center; gap:0.75rem; font-size:0.875rem">'
        f'<span>{left}</span>'
        f'<div style="width:240px; height:12px; border-radius:3px; '
        f'background:linear-gradient(to right, {full_color(-1)}, #ffffff, {full_color(1)})"></div>'
        f'<span>{right}</span>'
        f'<span style="opacity:0.6">{note}</span></div>'
    )

def prep_settings(info):
    p = info["przygotowanie"]
    return {"background": p["background"], "ink": p["ink"], "crop": p["crop"], "size": tuple(p["size"])}


def open_gray(source):
    if hasattr(source, "seek"):
        source.seek(0)
    return load_gray(source)


def preparation_steps(source, prep):
    original = open_gray(source)
    if hasattr(source, "seek"):
        source.seek(0)
    network_input = preprocess(source, **prep)
    clean, _ = remove_background(original)
    steps = [("Oryginał", original), ("Po usunięciu tła", clean)]
    if prep["ink"]:
        steps.append(("Po wyrównaniu atramentu", normalize_ink(clean)))
    h, w = prep["size"]
    steps.append((f"Wejście sieci {h}×{w}", network_input))
    return steps, network_input


def display_image(img, size):
    """Obraz tylko do pokazania na ekranie (nie trafia do sieci): stały rozmiar,
    zachowane proporcje, wolne miejsce wypełnione kolorem tła obrazu."""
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


@st.dialog("Podgląd podpisu", width="large")
def show_signature(name, steps):
    st.image(steps[0][1], caption=f"{name} – oryginał")
    for col, (caption, img) in zip(st.columns(len(steps) - 1), steps[1:]):
        col.image(display_image(img, (160, 400)), caption=caption)


def choose_signature(title, key, writers, allow_forgery):
    st.subheader(title)
    sources = [UPLOAD, EXAMPLE] if (SIGNATURES_DIR / "full_org").exists() else [UPLOAD]
    source = st.radio("Źródło", sources, key=f"{key}_source", horizontal=True)

    if source == UPLOAD:
        file = st.file_uploader("Obraz podpisu", type=["png", "jpg", "jpeg", "bmp", "tif", "tiff"],
                                key=f"{key}_file")
        return (file, file.name, None) if file else (None, None, None)

    col_writer, col_kind, col_number = st.columns([1, 2, 1])
    writer = col_writer.selectbox("Osoba", writers, key=f"{key}_writer")
    if allow_forgery:
        kind = col_kind.selectbox("Rodzaj", [GENUINE, FORGERY], key=f"{key}_kind")
    else:
        kind = col_kind.selectbox("Rodzaj", [GENUINE], key=f"{key}_kind", disabled=True,
                                  help="Podpis wzorcowy jest zawsze prawdziwy.")
    number = col_number.number_input("Numer", 1, 24, 1, key=f"{key}_number")
    prefix = "original" if kind == GENUINE else "forgeries"
    name = f"{prefix}_{writer}_{number}.png"
    return image_path(name), name, {"writer": writer, "kind": kind}


st.set_page_config(page_title="Weryfikacja podpisu", layout="wide")
st.html('<style>[data-testid="stElementToolbar"] { display: none !important; }</style>')
model, info = load_model()
prep = prep_settings(info)
threshold = info["prog_odleglosci"]
writers = test_writers(info["czesc"])

with st.sidebar:
    st.header("Model")
    st.write(f"Plik: `{info['model']}`")
    st.write(f"Próg odległości: **{num(threshold)}**")
    t = info["test"]
    st.write("Skuteczność na zbiorze testowym:")
    st.write(f"- fałszerstwa wykwalifikowane: FAR {pct(t['far_wykwalifikowane'])}, "
             f"FRR {pct(t['frr_wykwalifikowane'])}")
    st.write(f"- fałszerstwa losowe: FAR {pct(t['far_losowe'])}, FRR {pct(t['frr_losowe'])}")
    st.caption("Przykłady z CEDAR pochodzą od osób testowych, których podpisów sieć "
               "nie widziała podczas treningu.")

st.title("Weryfikacja autentyczności podpisu")
st.write("Sieć syjamska porównuje podpis sprawdzany z podpisem wzorcowym i ocenia, "
         "czy oba złożyła ta sama osoba.")

# 1. Wybór podpisów
left, right = st.columns(2, gap="large")
with left:
    ref_source, ref_name, ref_meta = choose_signature("Podpis wzorcowy", "wzor", writers, allow_forgery=False)
with right:
    test_source, test_name, test_meta = choose_signature("Podpis sprawdzany", "test", writers, allow_forgery=True)

if ref_source is None or test_source is None:
    st.info("Wybierz oba podpisy, żeby je porównać.")
    st.stop()

ref_steps, ref_input = preparation_steps(ref_source, prep)
test_steps, test_input = preparation_steps(test_source, prep)

# 2. Podglądy w osobnym rzędzie, zawsze tej samej wielkości
left, right = st.columns(2, gap="large")
with left:
    st.image(display_image(ref_steps[0][1], PREVIEW_SIZE), caption=ref_name)
    if st.button("Powiększ", key="zoom_ref", icon=":material/zoom_in:"):
        show_signature(ref_name, ref_steps)
with right:
    st.image(display_image(test_steps[0][1], PREVIEW_SIZE), caption=test_name)
    if st.button("Powiększ", key="zoom_test", icon=":material/zoom_in:"):
        show_signature(test_name, test_steps)

# 3. Wynik
with torch.no_grad():
    distance = model(to_tensor(ref_input).unsqueeze(0), to_tensor(test_input).unsqueeze(0)).item()
accepted = distance <= threshold

st.divider()
col_distance, col_threshold, col_verdict = st.columns([1, 1, 2], gap="large")
col_distance.metric("Odległość między podpisami", num(distance))
col_threshold.metric("Próg", num(threshold))
with col_verdict:
    if accepted:
        st.success("Podpis uznany za **prawdziwy** – odległość nie przekracza progu.")
    else:
        st.error("Podpis uznany za **fałszerstwo** – odległość jest większa od progu.")
    if ref_meta and test_meta:
        same_person = ref_meta["writer"] == test_meta["writer"] and test_meta["kind"] == GENUINE
        truth = "podpis prawdziwy" if same_person else "fałszerstwo"
        verdict = "zgodna z rzeczywistością" if same_person == accepted else "błędna"
        st.write(f"Rzeczywistość (według zbioru CEDAR): **{truth}** – decyzja sieci jest {verdict}.")

st.caption("Wektory cech mają długość 1, więc odległość mieści się w przedziale od 0 do 2. "
           "Sieć trenowano na skanach podpisów ze zbioru CEDAR, dla innych obrazów "
           "(np. zdjęć z telefonu) wynik może być mniej wiarygodny.")

# 4. Etapy przygotowania
with st.expander("Etapy przygotowania obrazów"):
    for title, steps in [("Podpis wzorcowy", ref_steps), ("Podpis sprawdzany", test_steps)]:
        st.markdown(f"**{title}**")
        for col, (caption, img) in zip(st.columns(len(steps)), steps):
            col.image(display_image(img, STEP_SIZE), caption=caption)

# 5. Mapa zasłaniania
with st.expander("Mapa zasłaniania"):
    if st.toggle("Pokaż", key="occlusion"):
        with st.spinner("Obliczanie…"):
            ref_map, test_map = occlusion_maps(model, ref_input, test_input)
        limit = max(np.abs(ref_map).max(), np.abs(test_map).max(), 1e-6)
        col_ref, col_test = st.columns(2, gap="large")
        col_ref.image(overlay(ref_input, ref_map, limit), caption="Podpis wzorcowy")
        col_test.image(overlay(test_input, test_map, limit), caption="Podpis sprawdzany")
        legend(f"−{num(limit)}", f"+{num(limit)}", "zmiana odległości po zasłonięciu fragmentu")
