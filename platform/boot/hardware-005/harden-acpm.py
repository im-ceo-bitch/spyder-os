#!/usr/bin/env python3
"""Apply a reviewed, anchor-checked delta to the pinned donor in a disposable tree."""
import sys
from pathlib import Path

def replace(s, old, new):
    if s.count(old)!=1: raise ValueError('Donor anchor drift: '+old[:90])
    return s.replace(old,new)

def acpm(s):
    s=replace(s,'static int s9p_find_channel(u8 id, struct s9p_ch *ch)', '''/* Validate firmware-supplied SRAM offsets before any ring access. */
static bool s9p_sram_range(u32 off, u32 len)
{
	return !(off & 3) && off >= SRAM_MAP_OFF && off < SRAM_SIZE &&
	       len && len <= SRAM_SIZE - off;
}

static bool s9p_valid_channel(const struct s9p_ch *ch)
{
	u32 len;

	if (ch->q_len < 2 || ch->q_len > 256 || ch->q_elem_size < 16 ||
	    ch->q_elem_size > 256 || (ch->q_elem_size & 3))
		return false;
	len = ch->q_len * ch->q_elem_size;
	return s9p_sram_range(ch->tx_rear, 4) &&
	       s9p_sram_range(ch->tx_front, 4) &&
	       s9p_sram_range(ch->rx_rear, 4) &&
	       s9p_sram_range(ch->rx_front, 4) &&
	       s9p_sram_range(ch->tx_base, len) &&
	       s9p_sram_range(ch->rx_base, len);
}

static int s9p_find_channel(u8 id, struct s9p_ch *ch)''')
    s=replace(s,'\ttable = fw_ipc_channels;','''	table = fw_ipc_channels;
	if (!ap_max || ap_max > 256 || !s9p_sram_range(table, ap_max * CH_SIZE))
		return -EINVAL;''')
    s=replace(s,'\t\t\treturn 0;\n\t\t}\n\t}\n\treturn -ENODEV;','\t\t\treturn s9p_valid_channel(ch) ? 0 : -EINVAL;\n\t\t}\n\t}\n\treturn -ENODEV;')
    s=replace(s,'\tfor (i = rear; i != front; i = (i + 1) % mfd_ch.q_len) {','''	if (front >= mfd_ch.q_len || rear >= mfd_ch.q_len)
		return;
	for (i = rear; i != front; i = (i + 1) % mfd_ch.q_len) {''')
    s=replace(s,'\tfront = sram_read(mfd_ch.tx_front);\n\tnxt =', '''	front = sram_read(mfd_ch.tx_front);
	if (front >= mfd_ch.q_len || sram_read(mfd_ch.tx_rear) >= mfd_ch.q_len)
		return -EIO;
	nxt =''')
    s=replace(s,'\tacpm_ready = true;\n\tif (retval && func == FUNC_READ)', '''	/* An error reply is not proof that the PMIC is available. */
	if ((reply[1] >> 24) & 0xff)
		return -EIO;
	WRITE_ONCE(acpm_ready, true);
	if (retval && func == FUNC_READ)''')
    s=replace(s,'\treturn acpm_ready;', '\treturn READ_ONCE(acpm_ready);')
    start=s.index('static int s9p_touch_ldo_power_cycle(void)'); end=s.index('\nstatic int s9p_touch_match', start)
    s=s[:start]+'''static int s9p_touch_ldo_power_cycle(void)
{
	u8 io, avdd;
	int ret, restore_io, restore_avdd;

	/* Never turn a rail off before both original states were read. */
	ret = s9p_acpm_pmic_read(S2MPS18_L35CTRL, &io);
	if (ret)
		return ret;
	ret = s9p_acpm_pmic_read(S2MPS18_L43CTRL, &avdd);
	if (ret)
		return ret;
	ret = s9p_acpm_pmic_update(S2MPS18_L35CTRL, 0, LDO_ON_MODE);
	if (!ret)
		ret = s9p_acpm_pmic_update(S2MPS18_L43CTRL, 0, LDO_ON_MODE);
	if (!ret) {
		msleep(TOUCH_LDO_OFF_MS);
		ret = s9p_acpm_pmic_update(S2MPS18_L35CTRL, LDO_ON_MODE, LDO_ON_MODE);
		if (!ret)
			ret = s9p_acpm_pmic_update(S2MPS18_L43CTRL, LDO_ON_MODE, LDO_ON_MODE);
	}
	if (!ret)
		return 0;
	/* Try restoring BOTH rails after any partial/uncertain failure. */
	restore_io = s9p_acpm_pmic_update(S2MPS18_L35CTRL, io & LDO_ON_MODE, LDO_ON_MODE);
	restore_avdd = s9p_acpm_pmic_update(S2MPS18_L43CTRL, avdd & LDO_ON_MODE, LDO_ON_MODE);
	if (restore_io || restore_avdd) {
		pr_err("s9p-acpm: touch rail restore failed; stop cycling\\n");
		return -ESHUTDOWN;
	}
	return ret;
}
''' + s[end:]
    s=replace(s,'\tif (dev && dev->driver) {','''	if (!dev) {
		if (++apm_tries < TOUCH_APM_TRIES)
			goto again;
		goto out;
	}
	if (dev->driver) {
		u8 state;
		/* A bound touchscreen does not require a rail cycle. CPUFreq still
		 * needs an actual successful read handshake with the PMIC. */
		if (!s9p_acpm_is_ready() &&
		    s9p_acpm_pmic_read(S2MPS18_L35CTRL, &state) &&
		    ++apm_tries < TOUCH_APM_TRIES)
			goto again;''')
    s=replace(s,'\t\tif (ret) {\n\t\t\t/* the APM is not up yet, or busy: once a second */','''		if (ret) {
			if (ret == -ESHUTDOWN)
				goto out;
			/* the APM is not up yet, or busy: once a second */''')
    s=replace(s,'\tmbox = ioremap(MBOX_PHYS, 0x1000);','''	if (!of_machine_is_compatible("samsung,starlte"))
		return -ENODEV;
	mbox = ioremap(MBOX_PHYS, 0x1000);''')
    return s

def cpufreq(s):
    # GPU is intentionally disabled; don't map/read the GPU thermal island.
    s=replace(s,'\ttmu_g3d = devm_ioremap(&pdev->dev, TMU_G3D_PHYS, TMU_SIZE);\n\tif (!tmu_cpu || !tmu_g3d)\n\t\tdev_warn(&pdev->dev, "TMU not mapped, no thermal cap\\n");', '''	/* This isolated CPU profile never powers or samples the GPU domain. */
	tmu_g3d = NULL;
	if (!tmu_cpu)
		return -ENODEV;''')
    # Keep the unvalidated M3 idle-floor voltage out of the selectable table.
    s=replace(s,'\t{  400000, 200, 13, 0, 0x40 },\t/*  700 mV                                */\n','')
    s=replace(s,'\t{ .frequency = 400000 },\n','')
    s=replace(s,'\tif (temp == INT_MIN)\n\t\treturn cur;','\tif (temp == INT_MIN) {\n\t\t*changed = ktime_get();\n\t\treturn n - 1;\n\t}')
    s=replace(s,'\tif (lvl != gpu_lvl) {','\tif (tmu_g3d && lvl != gpu_lvl) {')
    s=replace(s,'\tret = freq_qos_add_request(&policy->constraints, &c->qos_thermal,\n\t\t\t\t   FREQ_QOS_MAX, FREQ_QOS_MAX_DEFAULT_VALUE);','\tc->thermal_lvl = c->nthermal - 1;\n\tc->thermal_changed = ktime_get();\n\tret = freq_qos_add_request(&policy->constraints, &c->qos_thermal,\n\t\t\t\t   FREQ_QOS_MAX, c->thermal[c->thermal_lvl].max_khz);')
    return s

if __name__=='__main__':
    a,b=map(Path,sys.argv[1:]); new_a,new_b=acpm(a.read_text()),cpufreq(b.read_text()); a.write_text(new_a); b.write_text(new_b)
