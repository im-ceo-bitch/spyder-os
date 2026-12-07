#!/usr/bin/env python3
"""Isolate A55 and bound donor PLL transitions. Apply after harden-acpm.py."""
from pathlib import Path
import sys

def replace(s, old, new):
    if s.count(old) != 1:
        raise ValueError('CPU014 donor anchor drift: '+old[:90])
    return s.replace(old, new)

def harden(s):
    for rate in (1794000,1499333,349916):
        start=s.index('static const struct s9p_pll_step s9p_steps_little[]')
        end=s.index('\n};',start)
        import re
        block,n=re.subn(r'^[ \t]*\{\s*'+str(rate)+r',[^\n]*(?:\n|$)','',s[start:end],flags=re.M)
        if n!=1: raise ValueError('A55 OPP drift')
        s=s[:start]+block+s[end:]
        start=s.index('static struct cpufreq_frequency_table s9p_ftab_little[]')
        end=s.index('\n};',start)
        block,n=re.subn(r'^\s*\{ \.frequency = '+str(rate)+r' \},.*\n','\n',s[start:end]+'\n',flags=re.M)
        if n!=1: raise ValueError('A55 table drift')
        s=s[:start]+block.rstrip('\n')+s[end:]
    start=s.index('static const struct s9p_thermal_level s9p_thermal_little[]')
    end=s.index('\n};',start)
    s=s[:start]+'''static const struct s9p_thermal_level s9p_thermal_little[] = {
	{ 1150500, 0 },
	{  650000, 65 },'''+s[end:]
    s=replace(s,'.safe_max = 1499333','.safe_max = 1150500')
    # Read-only knobs: no way to enable donor boost/idle undervolt in this build.
    s=replace(s,'&s9p_boost, 0644','&s9p_boost, 0444')
    s=replace(s,'s9p_idle_floor_on, bool, 0644','s9p_idle_floor_on, bool, 0444')
    # Reject all M3 paths even if someone changes maxcpus at boot.
    s=replace(s,'if (!of_machine_is_compatible("samsung,exynos9810"))','if (!of_machine_is_compatible("samsung,starlte"))')
    s=replace(s,'\tint ret;\n\n\t/* Initial frequency validation', '''	int ret;
	unsigned int cpu;

	for_each_possible_cpu(cpu)
		if (s9p_cluster_of(cpu) != 0)
			return -ENODEV;
	/* Initial frequency validation''')
    start=s.index('\ts9p_clusters[1].pll_con0 = devm_platform_ioremap_resource')
    end=s.index('\ts9p_clusters[0].locktime =',start)
    s=s[:start]+s[end:]
    start=s.index('\ts9p_clusters[1].locktime = devm_platform_ioremap_resource')
    end=s.index('\n\ttmu_cpu =',start)
    s=s[:start]+s[end:]
    s=replace(s,'\t.flags = CPUFREQ_NEED_INITIAL_FREQ_CHECK,','\t/* Do not force the boot clock to a table entry during registration. */\n\t.flags = 0,')
    # Do not sample the offlined M3 cluster or its GPU domain.
    s=replace(s,'static const u8 s9p_tmu_big[] = { 1, 2, 3, 4, 6 };\n','')
    start=s.index('\t\tt_big = s9p_tmu_filtered(');end=s.index('\t\tt_little =',start)
    s=s[:start]+s[end:]
    s=replace(s,'static struct s9p_tmu_filter filter_big, filter_little, filter_gpu;','static struct s9p_tmu_filter filter_little, filter_gpu;')
    s=replace(s,'\tif (e2 > e1)\n\t\tt = (code - e1) * 60 / (e2 - e1) + 25;\n\telse\n\t\tt = code - e1 + 25;', '''	if (!code || !e1 || e2 <= e1)
		return INT_MIN;
	t = (code - e1) * 60 / (e2 - e1) + 25;''')
    # Never let a filtered reading hide an overtemperature or an invalid sample.
    start=s.index('\t\tt_little = s9p_tmu_filtered(');end=s.index('\n\t}',start)
    s=s[:start]+'''		int raw = s9p_tmu_max(tmu_cpu, s9p_tmu_little,
				      ARRAY_SIZE(s9p_tmu_little));
		t_little = raw == INT_MIN ? INT_MIN :
			max(raw, s9p_tmu_filtered(&filter_little, raw));'''+s[end:]
    # Replace clock operation, not donor register locations or OPP values.
    start=s.index('static int s9p_set_step(');end=s.index('\nstatic unsigned int s9p_big_busy_cores',start)
    s=s[:start]+'''/* 014: never change CPU rail voltage; use only existing donor A55
 * PLL points supported by the currently observed BUCK selector. */
static bool spyder_transitions_enabled;
module_param_named(transitions_enabled, spyder_transitions_enabled, bool, 0644);
static bool spyder_transition_fault;
module_param_named(transition_fault, spyder_transition_fault, bool, 0444);
static int s9p_set_step(struct s9p_cluster *c, const struct s9p_pll_step *step)
{
	u32 v, old, old_lock, next;
	u8 rail;
	int ret;

	mutex_lock(&s9p_clk_lock);
	if (!READ_ONCE(spyder_transitions_enabled)) {
		ret = -EAGAIN;
		goto out;
	}
	if (READ_ONCE(spyder_transition_fault) || c != &s9p_clusters[0] ||
	    (step->freq_khz != 650000 && step->freq_khz != 1150500)) {
		ret = -EIO;
		goto out;
	}
	ret = s9p_acpm_pmic_read(c->buck_reg, &rail);
	if (ret)
		goto out;
	if (rail < step->vsel) {
		ret = -EAGAIN;
		goto out;
	}
	old = readl(c->pll_con0);
	old_lock = readl(c->locktime);
	v = readl(c->mux);
	if ((v & (MUX_BUSY | 1)) || !(old & PLL_CON0_ENABLE) ||
	    !(old & PLL_CON0_STABLE) || !(old & PLL_CON0_MUX_SEL) ||
	    !s9p_current_khz(c)) {
		ret = -EIO;
		goto fault;
	}
	writel(1, c->mux);
	ret = readl_poll_timeout(c->mux, v, !(v & MUX_BUSY) && (v & 1), 5, 3000);
	if (ret)
		goto fault; /* Do not alter PLL if switch did not complete. */
	writel(150u * step->p, c->locktime);
	next = (old & ~(PLL_CON0_ENABLE | PLL_CON0_PMS_MASK)) |
	       ((u32)step->m << 16) | ((u32)step->p << 8) | step->s;
	writel(old & ~(PLL_CON0_ENABLE | PLL_CON0_PMS_MASK), c->pll_con0);
	writel(next, c->pll_con0);
	writel(next | PLL_CON0_ENABLE, c->pll_con0);
	ret = readl_poll_timeout(c->pll_con0, v, v & PLL_CON0_STABLE, 10, 3000);
	if (ret) {
		/* Keep the alternate clock selected while restoring the old PLL. */
		s9p_pll_lock_timeouts++;
		writel(old_lock, c->locktime);
		writel(old & ~PLL_CON0_ENABLE, c->pll_con0);
		writel(old, c->pll_con0);
		if (readl_poll_timeout(c->pll_con0, v, v & PLL_CON0_STABLE, 10, 3000))
			goto fault;
		writel(0, c->mux);
		if (readl_poll_timeout(c->mux, v, !(v & (MUX_BUSY | 1)), 5, 3000))
			goto fault;
		goto fault; /* Restored clock; still prohibit retries. */
	}
	writel(0, c->mux);
	ret = readl_poll_timeout(c->mux, v, !(v & (MUX_BUSY | 1)), 5, 3000);
	if (ret || s9p_current_khz(c) != step->freq_khz)
		goto fault;
	ret = 0;
	goto out;
fault:
	WRITE_ONCE(spyder_transition_fault, true);
	pr_err("spyder-cpu014: clock transition unverified; further transitions blocked\\n");
	ret = -EIO;
out:
	mutex_unlock(&s9p_clk_lock);
	return ret;
}
''' + s[end:]
    s=replace(s,'\tif (c == &s9p_clusters[1])\n\t\tmaximum =', '''	if (!READ_ONCE(spyder_transitions_enabled) || READ_ONCE(spyder_transition_fault))
		return -EAGAIN;
	if (c == &s9p_clusters[1])
		maximum =''')
    # Guard against stale STABLE from the prior PLL settings. Hardware
    # readback still needs validation; the candidate never claims a fix.
    s=replace(s,'\twritel(next, c->pll_con0);\n\twritel(next | PLL_CON0_ENABLE, c->pll_con0);','''	writel(next, c->pll_con0);
	ret = readl_poll_timeout(c->pll_con0, v, !(v & PLL_CON0_STABLE), 5, 3000);
	if (ret) {
		writel(old_lock, c->locktime);
		writel(old, c->pll_con0);
		/* Uncertain status: do not select this PLL again. */
		goto fault;
	}
	writel(next | PLL_CON0_ENABLE, c->pll_con0);''')
    return s

if __name__ == '__main__':
    path=Path(sys.argv[1]); path.write_text(harden(path.read_text()))
