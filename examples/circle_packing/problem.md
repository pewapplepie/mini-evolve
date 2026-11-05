Place 26 circles inside the unit square [0,1]x[0,1] so they do not overlap,
maximizing the sum of their radii. construct_packing() must return
(centers, radii): a list of 26 (x, y) tuples and a list of 26 positive floats.
Overlapping or out-of-bounds packings score 0. Circles may have different sizes.
Ideas: non-uniform sizes, hexagonal-ish layouts, optimizing positions/radii
numerically (e.g. iterative growth or scipy.optimize if available).
Runtime limit is about 50 seconds.
