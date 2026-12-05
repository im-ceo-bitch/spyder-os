#!/usr/bin/env python3
"""Build an SM-G960F review candidate from GPL/BSD S9+ DTS. No hardware access."""
import argparse
from pathlib import Path


def derive(text, profile='hardware'):
    if profile not in ('hardware', 'framebuffer'):
        raise ValueError('Unknown BSP profile')
    def edit(old, new, count=1):
        nonlocal text
        if text.count(old) != count:
            raise ValueError(f'DTS anchor drift: {old!r}; expected {count}')
        text = text.replace(old, new)
    edit('model = "Samsung Galaxy S9+ (SM-G965F)";', 'model = "Samsung Galaxy S9 (SM-G960F)";')
    edit('compatible = "samsung,star2lte", "samsung,exynos9810";', 'compatible = "samsung,starlte", "samsung,exynos9810";')
    # 4 GB board: remove extra S9+ 2 GiB bank. Remaining physical map and
    # reserved regions are inherited hypotheses, NOT verified on G960F.
    edit('<0x8 0x80000000 0x80000000>,\n\t\t      <0x9 0x00000000 0x80000000>;', '<0x8 0x80000000 0x80000000>;')
    for key, old, new in (
        ('energy-full-design-microwatt-hours',13480000,11550000),
        ('charge-full-design-microamp-hours',3500000,3000000),
        ('voltage-max-design-microvolt',4400000,4350000),
        ('constant-charge-current-max-microamp',2150000,1500000),
        ('constant-charge-voltage-max-microvolt',4400000,4350000),
    ):
        edit(f'{key} = <{old}>;', f'{key} = <{new}>;')
    if profile == 'hardware':
        for marker, count in (('UFS',2),('GPU',1),('DECON',1)):
            edit(f'status = "disabled"; /* {marker}-STATUS */', f'status = "okay"; /* {marker}-STATUS */',count)
    else:
        # Keep hardware probes gated at the DT level for a separate review profile.
        for anchor in ('label = "G3D";', 'clock-output-names = "g3d";', 'touchscreen-size-y = <4096>;'):
            edit(anchor, anchor+'\n\t\tstatus = "disabled";')
        for anchor in ('interrupt-controller;\n\t\t\t#interrupt-cells = <1>;', 'interrupt-parent = <&max77705>;\n\t\t\tinterrupts = <0>;', 'interrupt-parent = <&max77705>;\n\t\t\tinterrupts = <2>;'):
            edit(anchor,anchor+'\n\t\t\tstatus = "disabled";')
    # Wi-Fi is deliberately disabled in both DTs, even though its driver is built.
    if text.count('status = "disabled"; /* WLAN-STATUS */') != 1:
        raise ValueError('WLAN must remain disabled until firmware review')
    return text.replace('/dts-v1/;', '/* Spyder review-only candidate; inherited address map is not hardware validated. */\n/dts-v1/;',1)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('source',type=Path); p.add_argument('output',type=Path); p.add_argument('--profile',choices=['hardware','framebuffer'],default='hardware'); a=p.parse_args()
    with a.output.open('x') as f: f.write(derive(a.source.read_text(),a.profile))
