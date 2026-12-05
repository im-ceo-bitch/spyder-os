"""Read-only kernel pressure and suspend counters. Missing is not zero."""
import math

def pressure(raw):
    out={}
    for line in (raw or '').splitlines():
        parts=line.split()
        if not parts or parts[0] not in ('some','full'):continue
        fields={}
        for field in parts[1:]:
            k,sep,v=field.partition('=')
            if not sep:continue
            try:
                if k=='total' and v.isdecimal(): fields[k]=int(v)
                elif k in ('avg10','avg60','avg300'):
                    n=float(v)
                    if math.isfinite(n) and 0<=n<=100:fields[k]=n
            except ValueError:pass
        if fields:out[parts[0]]=fields
    return out

def snapshot(device):
    psi={k:pressure(device.read('/proc/pressure/'+k)) for k in ('cpu','memory','io')}
    stats={k:device.number('/sys/power/suspend_stats/'+k) for k in ('success','fail')}
    stats={k:v if v is not None and v>=0 else None for k,v in stats.items()}
    return {'pressure':psi,'suspend':stats,'sleep_modes':device.read('/sys/power/mem_sleep')}
