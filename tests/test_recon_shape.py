"""The shape limit (afterframe/recon/shape.py): CPU only."""
import math

import torch

from afterframe.recon.shape import BIG_SHARE, NEEDLE_RATIO, SHORT_SHARE, allowed_longest, needle_loss, over_limit, trim

SS = 8.0  # scene scale: short = 0.08, big = 0.4


def L(*rows):
    return torch.tensor(rows, dtype=torch.float32).log()


def test_flat_patches_and_short_strokes_are_within_the_limit():
    s = L([0.001, 0.3, 0.3],      # a flat wall patch, two long axes
          [0.0001, 0.0002, 0.07],  # a very thin stroke, but shorter than SHORT_SHARE x scene scale
          [0.01, 0.02, 0.19])      # long, and under NEEDLE_RATIO x its middle axis
    assert torch.equal(over_limit(s, SS), torch.zeros(3))
    assert float(needle_loss(s, SS)) == 0.0
    out, n = trim(s, SS)
    assert n == 0 and torch.equal(out, s)


def test_a_long_needle_is_cut_to_ratio_times_its_middle_axis():
    s = L([0.002, 0.019, 78.0])
    lim = allowed_longest(s, SS)
    assert math.isclose(float(lim.exp()), NEEDLE_RATIO * 0.019, rel_tol=1e-5)
    out, n = trim(s, SS)
    assert n == 1
    assert torch.allclose(out.exp(), torch.tensor([[0.002, 0.019, 0.19]]), rtol=1e-5)
    assert float(needle_loss(s, SS)) > 5.0  # log(78 / 0.19) = 6.0


def test_a_thin_long_splat_keeps_at_least_the_short_length():
    s = L([0.0001, 0.0005, 2.0])  # ratio x middle = 0.005, under the short length 0.08
    out, n = trim(s, SS)
    assert n == 1 and math.isclose(float(out.exp().max()), SHORT_SHARE * SS, rel_tol=1e-5)


def test_an_oversized_flat_splat_is_cut_to_the_big_share():
    s = L([0.01, 1.5, 3.0])
    out, n = trim(s, SS)
    assert n == 1 and torch.allclose(out.exp(), torch.tensor([[0.01, BIG_SHARE * SS, BIG_SHARE * SS]]), rtol=1e-5)
    assert float(over_limit(out, SS)) == 0.0


def test_trim_leaves_nothing_over_the_limit_and_is_idempotent():
    g = torch.Generator().manual_seed(0)
    s = torch.randn(5000, 3, generator=g) * 3.0 - 3.0
    out, n = trim(s, SS)
    assert 0 < n < 5000
    assert float(over_limit(out, SS).max()) < 1e-5
    again, n2 = trim(out, SS)
    assert torch.allclose(again, out, atol=1e-5)
    kept = over_limit(s, SS) == 0
    assert torch.equal(out[kept], s[kept])


def test_the_longest_axis_may_sit_in_any_column_and_the_gradient_shortens_it():
    s = L([5.0, 0.002, 0.02]).requires_grad_(True)
    needle_loss(s, SS).backward()
    g = s.grad[0]
    assert g[0] > 0 and g[2] < 0 and g[1] == 0  # shorten the longest, the middle may grow, the shortest is left alone
    out, n = trim(s.detach(), SS)
    assert n == 1 and int(out.argmax()) == 0 and math.isclose(float(out.exp()[0, 0]), 0.2, rel_tol=1e-5)
