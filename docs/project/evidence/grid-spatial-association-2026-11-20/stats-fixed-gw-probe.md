# stats-fixed-gw-probe

The in-memory probe for `statistical-review.md` used no file writes, installs, or production imports. It defined two docstring-bearing functions:

- `energy_distance(x, wx, y, wy)` for the half-energy distance of finite weighted Euclidean measures;
- `fixed_anchored_gw(points, cells, shares, cell_mass)` for the bounded scene fit.

The irregular-cell probe returned:

```text
baseline                 0.8641414092451981
translation +0.8 x      0.862185670272515
translation +2.0 x      0.8441329779615716
group permutation        0.8641414092451981
collapsed support       0.895508889648811
one group               0.9399729200382625
```

The collapsed-support comparison is retained as a warning: replacing a multimodal `Q_g` by one barycentric cell changes the estimand and can raise the fit spuriously. The production representation must retain the complete nonzero overlap-share measure; the one-group value is never published because the SPACE-wide gate requires intergroup layout (`N >= 2`).

A random finite-matrix check for `N=2..7` and five irregular cells verified `0 <= Delta <= L` for 30 seeded draws, so the declared `1 - Delta/L` bound is algebraic rather than a calibrated range claim.
