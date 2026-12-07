// SPDX-License-Identifier: GPL-2.0-only
/* Engineering profile: WFI residency accounting, no firmware suspend calls. */
#include <linux/cpu.h>
#include <linux/cpuidle.h>
#include <linux/init.h>
#include <linux/module.h>
#include <linux/of.h>
#include <asm/cpuidle.h>

static int __cpuidle spyder_wfi_enter(struct cpuidle_device *dev,
                                    struct cpuidle_driver *drv, int index)
{
    cpu_do_idle();
    return index;
}

static struct cpuidle_driver spyder_wfi_driver = {
    .name = "spyder-wfi",
    .owner = THIS_MODULE,
    .state_count = 1,
    .safe_state_index = 0,
    .states = {{
        .enter = spyder_wfi_enter,
        .exit_latency = 1,
        .target_residency = 1,
        .power_usage = -1,
        .name = "WFI",
        .desc = "Architectural ARM WFI",
    }},
};

static int __init spyder_wfi_init(void)
{
    unsigned int cpu;
    if (!of_machine_is_compatible("samsung,starlte"))
        return -ENODEV;
    if (num_possible_cpus() > 4)
        return -ENODEV;
    for_each_possible_cpu(cpu) {
        struct device_node *node = of_cpu_device_node_get(cpu);
        bool ok = node && of_device_is_compatible(node, "arm,cortex-a55");
        of_node_put(node);
        if (!ok)
            return -ENODEV;
    }
    spyder_wfi_driver.cpumask = (struct cpumask *)cpu_possible_mask;
    return cpuidle_register(&spyder_wfi_driver, NULL);
}
device_initcall(spyder_wfi_init);
