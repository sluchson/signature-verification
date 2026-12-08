import cv2
import matplotlib
import numpy as np
import torch
import torch.nn.functional as F


# Mapa zasłaniania dla jednego podpisu
@torch.no_grad()
def occlusion_map(model, fixed, occluded, patch=16, stride=8,
                  batch_size=64):
    model.eval()
    _, h, w = occluded.shape
    # Wektor niezasłanianego podpisu liczony raz
    fixed_embedding = model.embed(fixed.unsqueeze(0))
    # Odległość bez zasłaniania
    base = F.pairwise_distance(fixed_embedding,
                               model.embed(occluded.unsqueeze(0))).item()

    # Wszystkie położenia kwadratu
    positions = [(y, x) for y in range(0, h - patch + 1, stride)
                 for x in range(0, w - patch + 1, stride)]
    # Suma zmian i liczba zakryć dla każdego piksela
    total = torch.zeros(h, w)
    count = torch.zeros(h, w)
    # Przetwarzanie w porcjach
    for start in range(0, len(positions), batch_size):
        chunk = positions[start:start + batch_size]
        batch = occluded.unsqueeze(0).repeat(len(chunk), 1, 1, 1)
        # Zasłonięcie kwadratu tłem
        for i, (y, x) in enumerate(chunk):
            batch[i, :, y:y + patch, x:x + patch] = 0
        # Odległości zasłoniętych kopii
        distances = F.pairwise_distance(
            fixed_embedding.expand(len(chunk), -1), model.embed(batch))
        # Dodanie zmiany odległości do pikseli kwadratu
        for i, (y, x) in enumerate(chunk):
            total[y:y + patch, x:x + patch] += distances[i] - base
            count[y:y + patch, x:x + patch] += 1
    # Średnia zmiana dla każdego piksela
    return (total / count.clamp(min=1)).numpy()


# Nałożenie kolorowej mapy na podpis
def overlay(gray, heat, limit, scale=3, max_alpha=0.75):
    h, w = gray.shape
    size = (w * scale, h * scale)
    # Powiększenie podpisu i mapy do wyświetlenia
    base = cv2.resize(gray, size, interpolation=cv2.INTER_NEAREST).astype(np.float32) / 255
    heat = cv2.resize(heat.astype(np.float32), size, interpolation=cv2.INTER_LINEAR)
    # Wspólna skala od minus 1 do 1
    value = np.clip(heat / limit, -1, 1)
    # Niebieski, biały i czerwony
    colors = matplotlib.colormaps["RdBu_r"]((value + 1) / 2)[..., :3]
    # Krycie zależne od wielkości zmiany
    alpha = (np.abs(value) * max_alpha)[..., None]
    rgb = base[..., None] * (1 - alpha) + colors * alpha
    return (rgb * 255).astype(np.uint8)


# Kolor do legendy w aplikacji
def full_color(value, max_alpha=0.75):
    rgb = np.array(matplotlib.colormaps["RdBu_r"]((value + 1) / 2)[:3]) * max_alpha + (1 - max_alpha)
    return "#" + "".join(f"{round(c * 255):02x}" for c in rgb)
