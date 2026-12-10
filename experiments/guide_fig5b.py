"""Learning-guide example (docs/learning_guide.md §6): the four Fig. 5B presets, seed 1.

Usage: uv run python experiments/guide_fig5b.py
"""

from archosaur.analysis.growth_metrics import summarize_growth
from archosaur.models.growth_presets import get_growth_preset
from archosaur.numerics.growth import simulate_growth

for name in ["fig5b_reference", "fig5b_faster_growth", "fig5b_longer_duration", "fig5b_shorter_wavelength"]:
    s = summarize_growth(simulate_growth(get_growth_preset(name)))
    print(f"{name:26} bands={s.band_count} committed={s.committed_band_count} "
          f"spacing={s.spacing_median:.1f} length={s.final_length:.1f} onsets={[round(t) for t in s.onset_times]}")
