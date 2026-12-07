#!/usr/bin/env python3
"""Review profile only. Keep donor rail settings; cap clock requests at lowest donor OPP."""
from pathlib import Path
import sys

def restrict(s):
    for name in ('g3d_req_khz','g3d_thermal_khz','g3d_max_khz'):
        old=f'static unsigned int {name} = 572000;'
        if s.count(old)!=1: raise ValueError('GPU default anchor drift: '+name)
        s=s.replace(old,f'static unsigned int {name} = 260000;')
    old='g3d_max_khz = s9p_g3d_step_below(khz)->khz;'
    if s.count(old)!=1: raise ValueError('GPU ceiling setter drift')
    return s.replace(old,'g3d_max_khz = s9p_g3d_step_below(min(khz, 260000U))->khz;')
if __name__=='__main__':
    p=Path(sys.argv[1]);p.write_text(restrict(p.read_text()))
