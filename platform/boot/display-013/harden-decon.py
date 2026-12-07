#!/usr/bin/env python3
"""Patch pinned donor DECON in a disposable worktree; no vendor inventory changes."""
import sys
from pathlib import Path


def harden(s):
    def edit(old,new):
        nonlocal s
        if s.count(old)!=1:
            raise ValueError(f'DECON anchor drift: {old[:100]!r}')
        s=s.replace(old,new)
    edit('#include <linux/aperture.h>', '#include <linux/aperture.h>\n#include <linux/device.h>\n#include <linux/compiler.h>')
    edit('static bool s9p_panel_sleep = true;', 'static bool s9p_panel_sleep = false;')
    edit('module_param_named(panel_sleep, s9p_panel_sleep, bool, 0644);', 'module_param_named(panel_sleep, s9p_panel_sleep, bool, 0444);')
    # Kernel command line may set even a read-only module parameter; disallow sleep entirely in 013.
    edit('static bool s9p_panel_sleep = false;\nmodule_param_named(panel_sleep, s9p_panel_sleep, bool, 0444);\nMODULE_PARM_DESC(panel_sleep, "also put the panel into sleep mode when blanking");', '/* 013: panel sleep is not approved; no sleep-in/out commands. */')
    edit('module_param_named(panel_dcs, s9p_panel_dcs, bool, 0644);', 'module_param_named(panel_dcs, s9p_panel_dcs, bool, 0444);')
    edit('struct s9p_decon {', '''enum spyder_panel_state {
 SPYDER_PANEL_UNOBSERVED, SPYDER_PANEL_ON_FIFO, SPYDER_PANEL_OFF_FIFO,
 SPYDER_PANEL_FAILED,
};

struct s9p_decon {\n enum spyder_panel_state panel_state;''')
    edit('#define to_s9p_decon(x) container_of(x, struct s9p_decon, drm)', '''#define to_s9p_decon(x) container_of(x, struct s9p_decon, drm)

/* FIFO completion is NOT optical readback or regulator power verification. */
static ssize_t spyder_panel_state_show(struct device *dev,
                                      struct device_attribute *attr, char *buf)
{
 struct s9p_decon *priv = dev_get_drvdata(dev);
 const char *value = "unobserved";
 if (!priv)
  return sysfs_emit(buf, "%s\\n", value);
 switch (READ_ONCE(priv->panel_state)) {
 case SPYDER_PANEL_ON_FIFO: value = "on-fifo-complete"; break;
 case SPYDER_PANEL_OFF_FIFO: value = "off-fifo-complete"; break;
 case SPYDER_PANEL_FAILED: value = "command-failed"; break;
 default: break;
 }
 return sysfs_emit(buf, "%s\\n", value);
}
static DEVICE_ATTR_RO(spyder_panel_state);
static struct attribute *spyder_panel_attrs[] = {
 &dev_attr_spyder_panel_state.attr, NULL,
};
static const struct attribute_group spyder_panel_group = {
 .attrs = spyder_panel_attrs,
};''')
    start=s.index('static void s9p_decon_dcs(')
    end=s.index('/* ----------------------------------------------------------------- pipe */',start)
    s=s[:start]+'''static int s9p_decon_dcs(struct s9p_decon *priv, u8 command)
{
 u32 v;
 int ret;
 if (!priv->dsim || !s9p_panel_dcs)
  return -EOPNOTSUPP;
 writel_relaxed(DSIM_INTSRC_PH_FIFO_EMPTY, priv->dsim + DSIM_INTSRC);
 writel_relaxed(DSIM_PKTHDR_ID(MIPI_DCS_SHORT_WRITE) |
                DSIM_PKTHDR_DATA0(command) | DSIM_PKTHDR_DATA1(0),
                priv->dsim + DSIM_PKTHDR);
 ret = readl_poll_timeout(priv->dsim + DSIM_INTSRC, v,
                          v & DSIM_INTSRC_PH_FIFO_EMPTY, 100, 20000);
 if (ret)
  dev_warn_ratelimited(priv->drm.dev, "Spyder DCS %02x timeout\\n", command);
 return ret;
}

static void s9p_panel_down(struct s9p_decon *priv)
{
 int ret = s9p_decon_dcs(priv, MIPI_DCS_SET_DISPLAY_OFF);
 WRITE_ONCE(priv->panel_state, ret ? SPYDER_PANEL_FAILED : SPYDER_PANEL_OFF_FIFO);
}

static void s9p_panel_up(struct s9p_decon *priv)
{
 int ret;
 /* Initial scanout inherits the running panel. No redundant DCS write. */
 if (READ_ONCE(priv->panel_state) == SPYDER_PANEL_UNOBSERVED ||
     READ_ONCE(priv->panel_state) == SPYDER_PANEL_ON_FIFO)
  return;
 ret = s9p_decon_dcs(priv, MIPI_DCS_SET_DISPLAY_ON);
 WRITE_ONCE(priv->panel_state, ret ? SPYDER_PANEL_FAILED : SPYDER_PANEL_ON_FIFO);
}

'''+s[end:]
    start=s.index('static void s9p_decon_blank(')
    end=s.index('static void s9p_decon_pipe_disable(', start)
    s=s[:start]+'''static void s9p_decon_blank(struct s9p_decon *priv)
{
 if (!priv->black_cpu || s9p_wait_shadow_idle(priv)) {
  WRITE_ONCE(priv->panel_state, SPYDER_PANEL_FAILED);
  return;
 }
 s9p_decon_program_address(priv, priv->black_dma);
 if (s9p_wait_shadow_idle(priv)) {
  WRITE_ONCE(priv->panel_state, SPYDER_PANEL_FAILED);
  return;
 }
 msleep(PANEL_FRAME_DELAY_MS);
 /* Keep the owned black buffer as scanout until a new enable/flip.
  * Never restore a client buffer that DRM may release on disable. */
 s9p_panel_down(priv);
}

'''+s[end:]
    edit('drm = &priv->drm;\n\n\tpriv->decon', '''drm = &priv->drm;
 /* IDMA address registers are 32-bit. Do not truncate high DMA addresses. */
 ret = dma_set_mask_and_coherent(&pdev->dev, DMA_BIT_MASK(32));
 if (ret)
  return ret;

\tpriv->decon''')
    start=s.index('\t\tif (!found && chmap_chan < DECON_MAX_WIN &&')
    end=s.index('\t\tif (!found) {',start)
    s=s[:start]+'''\t\t/* 013: do not probe a CHMAP-derived, potentially clock-gated channel. */
'''+s[end:]
    edit('else\n\t\tdev_warn(&pdev->dev, "no black frame: display-off keeps the last image\\n");', 'else\n\t\treturn -ENOMEM;')
    # Delay the irreversible aperture handoff until DRM configuration is ready.
    old='\taperture_remove_conflicting_devices(S9P_SBOOT_FB_BASE,\n\t\t\t\t\t    PANEL_W * PANEL_H * 4, DRIVER_NAME);\n\n'
    edit(old,'')
    # Do not request IRQs before CRTC/vblank initialized; frame-start is required.
    start=s.index('\t/* Enable only our observation interrupt, read-modify-write. */')
    end=s.index('\t/*\n\t * Take the display away',start)
    s=s[:start]+s[end:]
    edit('int ret, i, nirq = 0;', 'int ret, i, nirq = 0, irqs[3];')
    edit('\tret = drm_dev_register(drm, 0);', ''' /* Register IRQs only after the DRM CRTC/vblank exists. */
 s9p_frame_start_irq_set(priv, false);
 for (i = 0; i < 3; i++) {
  ret = platform_get_irq(pdev, i);
  if (ret < 0)
   goto err_irq;
  irqs[i] = ret;
  if (i == 0)
   priv->irq_frame_start = ret;
  ret = devm_request_irq(&pdev->dev, irqs[i], s9p_decon_irq,
                         0, "s9p-decon", priv);
  if (ret)
   goto err_irq;
  nirq++;
 }
 ret = aperture_remove_conflicting_devices(S9P_SBOOT_FB_BASE,
                                          PANEL_W * PANEL_H * 4, DRIVER_NAME);
 if (ret)
  goto err_irq;
\tret = drm_dev_register(drm, 0);''')
    edit('if (ret)\n\t\tgoto err_config;\n\n\tdrm_client_setup_with_fourcc', '''if (ret)
  goto err_irq;
 platform_set_drvdata(pdev, priv);
 ret = devm_device_add_group(&pdev->dev, &spyder_panel_group);
 if (ret)
  dev_warn(&pdev->dev, "Spyder panel evidence unavailable: %d\\n", ret);
\n\tdrm_client_setup_with_fourcc''')
    edit('err_config:\n\tdrm_mode_config_cleanup(drm);', '''err_irq:
 while (nirq)\n  devm_free_irq(&pdev->dev, irqs[--nirq], priv);
err_config:
\tdrm_mode_config_cleanup(drm);
 dma_free_wc(&pdev->dev, PANEL_W * PANEL_H * 4, priv->black_cpu, priv->black_dma);''')
    # A late flip must not let DRM free either DMA buffer while hardware may fetch it.
    edit('enum spyder_panel_state panel_state;', 'enum spyder_panel_state panel_state;\n struct drm_framebuffer *live_fb, *pending_fb;\n bool pending_scanout;')
    edit('static void s9p_decon_pipe_enable(', """static int s9p_settle_scanout(struct s9p_decon *priv)
{
 int ret = s9p_wait_shadow_idle(priv);
 if (!ret && priv->pending_scanout) {
  if (priv->live_fb)
   drm_framebuffer_put(priv->live_fb);
  priv->live_fb = priv->pending_fb;
  priv->pending_fb = NULL;
  priv->pending_scanout = false;
 }
 return ret;
}

static int s9p_scanout(struct s9p_decon *priv, struct drm_framebuffer *fb,
                       dma_addr_t addr)
{
 int ret = s9p_settle_scanout(priv);
 if (ret)
  return ret;
 if (fb)
  drm_framebuffer_get(fb);
 priv->pending_fb = fb;
 priv->pending_scanout = true;
 s9p_decon_program_address(priv, addr);
 return s9p_settle_scanout(priv);
}

static int s9p_decon_pipe_check(struct drm_simple_display_pipe *pipe,
                                struct drm_plane_state *plane_state,
                                struct drm_crtc_state *crtc_state)
{
 struct drm_framebuffer *fb = plane_state->fb;
 struct drm_gem_dma_object *obj;
 if (!fb || !plane_state->visible)
  return 0;
 if (fb->format->format != DRM_FORMAT_XRGB8888 ||
     fb->modifier != DRM_FORMAT_MOD_LINEAR || fb->offsets[0] ||
     fb->pitches[0] != PANEL_W * 4 || fb->width != PANEL_W ||
     fb->height < PANEL_H || plane_state->src_x || plane_state->src_y ||
     plane_state->src_w != (PANEL_W << 16) ||
     plane_state->src_h != (PANEL_H << 16))
  return -EINVAL;
 obj = to_drm_gem_dma_obj(fb->obj[0]);
 if (obj->dma_addr > DMA_BIT_MASK(32) - (PANEL_W * PANEL_H * 4 - 1))
  return -ERANGE;
 return 0;
}

static void s9p_decon_pipe_enable(""")
    edit('\ts9p_wait_shadow_idle(priv);\n\ts9p_decon_program_address(priv, obj->dma_addr);', ' if (s9p_scanout(priv, plane_state->fb, obj->dma_addr))\n  WRITE_ONCE(priv->panel_state, SPYDER_PANEL_FAILED);')
    edit(' if (!priv->black_cpu || s9p_wait_shadow_idle(priv)) {\n  WRITE_ONCE(priv->panel_state, SPYDER_PANEL_FAILED);\n  return;\n }\n s9p_decon_program_address(priv, priv->black_dma);\n if (s9p_wait_shadow_idle(priv)) {', ' if (READ_ONCE(priv->panel_state) == SPYDER_PANEL_OFF_FIFO)\n  return;\n if (!priv->black_cpu || s9p_scanout(priv, NULL, priv->black_dma)) {')
    start=s.index('\tif (fb && priv->enabled) {')
    end=s.index('\n\tif (crtc->state->event)',start)
    s=s[:start]+""" if (fb && priv->enabled) {
  obj = to_drm_gem_dma_obj(fb->obj[0]);
  if (s9p_scanout(priv, fb, obj->dma_addr)) {
   WRITE_ONCE(priv->panel_state, SPYDER_PANEL_FAILED);
   drm_err_ratelimited(&priv->drm, "Spyder scanout did not latch\\n");
  }
 }
"""+s[end:]
    edit('\t.enable = s9p_decon_pipe_enable,','\t.check = s9p_decon_pipe_check,\n\t.enable = s9p_decon_pipe_enable,')
    edit('\t\t.name = "s9p-decon",','\t\t.name = "s9p-decon",\n\t\t.suppress_bind_attrs = true,')
    start=s.index('/*\n * Turning the display off is three steps,')
    end=s.index('static void s9p_decon_blank(',start)
    s=s[:start]+"/* 013: park scanout on black, then request DCS emission off only. */\n"+s[end:]
    # Refuse mismatched bootloader scanout geometry before any takeover.
    edit('\tpriv->command_mode = true;', ' if (src != ((PANEL_H << 16) | PANEL_W) ||\n     img != ((PANEL_H << 16) | PANEL_W))\n  return -ENODEV;\n\tpriv->command_mode = true;')
    edit('\t\t\tpriv->win = i;', '   if (priv->win != DECON_MAX_WIN)\n    return -ENODEV;\n\t\t\tpriv->win = i;')
    # physical dimensions are not verified: don't advertise S9+ measurements for S9.
    edit('connector->display_info.width_mm = 68;\n\tconnector->display_info.height_mm = 140;', '/* Physical dimensions require starlte-specific panel identification. */')
    return s

if __name__=='__main__':
    p=Path(sys.argv[1]);p.write_text(harden(p.read_text()))
