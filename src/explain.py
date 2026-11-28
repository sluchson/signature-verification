import cv2
import matplotlib
import numpy as np
import torch
import torch.nn.functional as F


@torch.no_grad()
def occlusion_map(model, fixed, occluded, patch=16, stride=8, batch_size=64):
    """Mapa zasłaniania: zasłania kolejne kwadraty obrazu `occluded` tłem i mierzy,
    jak zmienia się odległość od obrazu `fixed`.

    fixed, occluded: tensory 1×H×W (wejście sieci: tusz > 0, tło = 0).
    Zwraca mapę H×W: średnia zmiana odległości (zasłonięty − oryginał) ze wszystkich
    kwadratów, które zakrywały dany piksel. Dodatnia = fragment upodabniał podpisy,
    ujemna = fragment je odróżniał.
    """
    model.eval()
    _, h, w = occluded.shape
    fixed_embedding = model.embed(fixed.unsqueeze(0))
    base = F.pairwise_distance(fixed_embedding, model.embed(occluded.unsqueeze(0))).item()

    positions = [(y, x) for y in range(0, h - patch + 1, stride)
                 for x in range(0, w - patch + 1, stride)]
    total = torch.zeros(h, w)
    count = torch.zeros(h, w)
    for start in range(0, len(positions), batch_size):
        chunk = positions[start:start + batch_size]
        batch = occluded.unsqueeze(0).repeat(len(chunk), 1, 1, 1)
        for i, (y, x) in enumerate(chunk):
            batch[i, :, y:y + patch, x:x + patch] = 0
        distances = F.pairwise_distance(fixed_embedding.expand(len(chunk), -1), model.embed(batch))
        for i, (y, x) in enumerate(chunk):
            total[y:y + patch, x:x + patch] += distances[i] - base
            count[y:y + patch, x:x + patch] += 1
    return (total / count.clamp(min=1)).numpy()


def overlay(gray, heat, limit, scale=3, max_alpha=0.75):
    """Nakłada mapę na obraz w skali szarości: czerwony = wartości dodatnie,
    niebieski = ujemne, siła koloru proporcjonalna do |wartość| / limit."""
    h, w = gray.shape
    size = (w * scale, h * scale)
    base = cv2.resize(gray, size, interpolation=cv2.INTER_NEAREST).astype(np.float32) / 255
    heat = cv2.resize(heat.astype(np.float32), size, interpolation=cv2.INTER_LINEAR)
    value = np.clip(heat / limit, -1, 1)
    colors = matplotlib.colormaps["RdBu_r"]((value + 1) / 2)[..., :3]
    alpha = (np.abs(value) * max_alpha)[..., None]
    rgb = base[..., None] * (1 - alpha) + colors * alpha
    return (rgb * 255).astype(np.uint8)

def full_color(value, max_alpha=0.75):
    """Kolor, jakim overlay maluje białe tło przy najsilniejszej wartości (value = -1 lub 1)."""
    rgb = np.array(matplotlib.colormaps["RdBu_r"]((value + 1) / 2)[:3]) * max_alpha + (1 - max_alpha)
    return "#" + "".join(f"{round(c * 255):02x}" for c in rgb)

def grad_cam(model, reference, checked):
    """Grad-CAM ze znakiem dla pary obrazów (tensory 1×H×W).

    Zwraca mapy 8×16 dla obu obrazów: dodatnie = fragment zwiększa podobieństwo
    (minus odległość), ujemne = fragment zwiększa odległość.
    """
    model.eval()
    a = model.features(reference.unsqueeze(0)).detach().requires_grad_(True)
    b = model.features(checked.unsqueeze(0)).detach().requires_grad_(True)

    def head(x):
        x = model.pool(x).flatten(1)
        return F.normalize(model.fc(model.dropout(x)), dim=1)

    similarity = -F.pairwise_distance(head(a), head(b)).sum()
    grad_a, grad_b = torch.autograd.grad(similarity, (a, b))
    maps = []
    for activations, gradients in ((a, grad_a), (b, grad_b)):
        weights = gradients.mean(dim=(2, 3), keepdim=True)
        maps.append((weights * activations).sum(dim=1)[0].detach().numpy())
    return maps