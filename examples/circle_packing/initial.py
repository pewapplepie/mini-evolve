import math

N = 26

# EVOLVE-BLOCK-START
def construct_packing():
    """Return (centers, radii) for N circles inside the unit square.
    Baseline: a simple grid with equal radii."""
    cols = 6
    rows = math.ceil(N / cols)
    spacing = 1.0 / cols
    r = 0.0700
    centers, radii = [], []
    for i in range(N):
        cx = (i % cols + 0.5) * spacing
        cy = (i // cols + 0.5) * (1.0 / rows)
        centers.append((cx, cy))
        radii.append(r)
    return centers, radii
# EVOLVE-BLOCK-END
