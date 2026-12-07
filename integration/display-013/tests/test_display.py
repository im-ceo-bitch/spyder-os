import importlib.util, os, re, subprocess, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
PATCH=ROOT/'platform/boot/display-013/harden-decon.py'
sp=importlib.util.spec_from_file_location('decon013',PATCH);h=importlib.util.module_from_spec(sp);sp.loader.exec_module(h)
DONOR=(ROOT/'third_party/exynos9810/src/gpu/drm/s9p/s9p-decon.c').read_text()
SRC=h.harden(DONOR)
class DisplayTests(unittest.TestCase):
 def test_reproducible_and_drift(self):
  self.assertEqual(SRC,h.harden(DONOR))
  with self.assertRaises(ValueError):h.harden(DONOR.replace('static bool s9p_panel_sleep = true;', 'static bool s9p_panel_sleep = false;'))
 def test_no_sleep_commands(self):
  self.assertNotIn('s9p_decon_dcs(priv, MIPI_DCS_ENTER_SLEEP_MODE)',SRC)
  self.assertNotIn('s9p_decon_dcs(priv, MIPI_DCS_EXIT_SLEEP_MODE)',SRC)
  self.assertIn('s9p_decon_dcs(priv, MIPI_DCS_SET_DISPLAY_OFF)',SRC)
  self.assertIn('s9p_decon_dcs(priv, MIPI_DCS_SET_DISPLAY_ON)',SRC)
 def test_no_unknown_channel(self):
  self.assertNotIn('s9p_chan_regs(priv, chmap_chan)',SRC)
  self.assertIn('candidates[] = { 0 }',SRC)
 def test_scanout_guard(self):
  for token in ('dma_set_mask_and_coherent','fb->pitches[0] != PANEL_W * 4','fb->modifier != DRM_FORMAT_MOD_LINEAR','drm_framebuffer_get(fb)','drm_framebuffer_put(priv->live_fb)','priv->pending_scanout = true','s9p_scanout(priv, NULL, priv->black_dma)'):
   self.assertIn(token,SRC)
  self.assertLess(SRC.index('drm_vblank_init(drm, 1)'),SRC.index('devm_request_irq(&pdev->dev, irqs[i]'))
  self.assertLess(SRC.index('devm_request_irq(&pdev->dev, irqs[i]'),SRC.index('ret = aperture_remove_conflicting_devices'))
 def test_fifo_is_evidence_only(self):
  self.assertIn('DEVICE_ATTR_RO(spyder_panel_state)',SRC)
  self.assertNotIn('DEVICE_ATTR_RW(spyder_panel_state)',SRC)
  self.assertIn('return ret;',SRC[SRC.index('static int s9p_decon_dcs'):SRC.index('static void s9p_panel_down')])
  self.assertIn('SPYDER_PANEL_FAILED : SPYDER_PANEL_OFF_FIFO',SRC)
 def test_isolation(self):
  profile=ROOT/'platform/boot/hardware-005/profile.py'
  for variant in ('005','006','007','013'):
   env=dict(os.environ,SPYDER_HW_VARIANT=variant)
   req=subprocess.check_output([sys.executable,str(profile),'required'],env=env,text=True).split()
   dis=subprocess.check_output([sys.executable,str(profile),'disabled'],env=env,text=True).split()
   self.assertEqual('DRM_S9P_DECON' in req,variant=='013')
   self.assertIn('CPU_IDLE',dis); self.assertFalse(set(req)&set(dis))
   if variant=='013': self.assertIn('DRM_PANFROST',dis); self.assertIn('CPU_FREQ',dis)
 def test_integration(self):
  for f in ('tools/ci/build-arm64.sh','tools/ci/build-hardware-005.sh','tools/ci/verify-artifact.py','updates/release-009/release.py'):
   self.assertIn('013',(ROOT/f).read_text())
  rust=(ROOT/'core/activation-002/src/display.rs').read_text()
  self.assertIn('driver.file_name()',rust); self.assertIn('DECON FIFO completion not observed',rust)
  main=(ROOT/'core/activation-002/src/main.rs').read_text()
  self.assertIn('fn deep_allowed()->bool{false}',main)
 def test_report_snapshot(self):
  p=subprocess.run(['sh',str(ROOT/'integration/activation-002/overlay/usb-diagnostics-report.sh'),'snapshot'],capture_output=True,text=True,check=True,timeout=15)
  tokens=[line for line in p.stdout.splitlines() if line.startswith('panel_fifo=')]
  self.assertEqual(len(tokens),1);self.assertIn(tokens[0].split('=')[1],('missing','unknown','unobserved','on-fifo-complete','off-fifo-complete','command-failed'))
if __name__=='__main__':unittest.main()
