/* SPDX-License-Identifier: MIT */
#ifndef SPYDER_ROOT_ARG_H
#define SPYDER_ROOT_ARG_H
static int prefix(const char *s, const char *p) {
    while (*p) if (*s++ != *p++) return 0;
    return 1;
}
static int same(const char *s, const char *p) {
    return prefix(s,p) && prefix(p,s);
}
static int digit(char c) { return c >= '0' && c <= '9'; }
static int partition_path(const char *s) {
    if (prefix(s,"/dev/mmcblk")) {
        s += 11;
        if (!digit(*s)) return 0;
        while (digit(*s)) ++s;
        if (*s++ != 'p') return 0;
    } else if (prefix(s,"/dev/sd")) {
        s += 7;
        if (*s < 'a' || *s > 'z') return 0;
        ++s;
    } else return 0;
    if (*s < '1' || *s > '9') return 0;
    while (digit(*s)) ++s;
    return *s == 0;
}
static int parse_root_arg(char *buf, char *path, unsigned long cap) {
    if (cap < 2) return -1;
    int found = 0;
    for (char *s = buf; *s;) {
        while (*s == ' ' || *s == '\n' || *s == '\t') ++s;
        if (!*s) break;
        char *end = s;
        while (*end && *end != ' ' && *end != '\n' && *end != '\t') ++end;
        char delimiter = *end; *end = 0;
        if (prefix(s,"spyder.root=")) {
            if (found++) return -1;
            s += 12;
            unsigned long i = 0;
            while (*s && i+1 < cap) path[i++] = *s++;
            if (*s || !i) return -1;
            path[i] = 0;
            if (!partition_path(path)) return -1;
        }
        if (!delimiter) break;
        s = end+1;
    }
    return found;
}
#endif
