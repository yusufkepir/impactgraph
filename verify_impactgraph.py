"""Small regression checks for ImpactGraph Pro. Run: python verify_impactgraph.py"""
from pathlib import Path
import numpy as np
from impactgraph_core import (from_text,from_excel_book,suggest_window,integrate,parameters,
                              draw_figure,export_xlsx,chart_data,labtalk_file)
folder=Path(__file__).parent
assert abs(parameters('mass_energy',2,6)[2]-np.sqrt(6))<1e-12
assert abs(parameters('mass_speed',2,3)[1]-9)<1e-12
assert abs(parameters('energy_speed',6,2)[0]-3)<1e-12
sample=from_text(folder/'H-35-6J.txt');assert len(sample.time_ms)==13458
assert abs(sample.force_N.max()-949.46)<1e-6
warnings=suggest_window(sample);assert any('OUTSIDE' in w for w in warnings)
assert sample.end_ms<20
r=integrate(sample)
assert r['rebound_J'] is None # do not invent rebound while contact separation unverified
assert r['energy_residual_error_J']<1e-9
assert 1<r['net_work_J']<6
print('Physics and CSV checks: PASS')
workbook=folder/'MSc-Low-Velocity-Impact.xlsx'
if workbook.exists():
    tests=from_excel_book(workbook);assert len(tests)==17
    comparison=next(x for x in tests if x.name=='H-35-6J')
    assert np.allclose(comparison.time_ms,sample.time_ms)
    assert np.allclose(comparison.force_N,sample.force_N)
    print('17 Excel sheets and TXT cross-check: PASS')
print('All tests passed')
