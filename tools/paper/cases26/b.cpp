#include "Types.hpp"
// One serialized driver. ids[2] stores the last accepted wire number.
enum Flag : UInt8 { Written=1, Stopped=2, Returned=4, Notified=8, Canceled=16 };
extern "C" int dispatch26(UInt16 *ids, UInt8 *flags, UInt8 *buf,
                          UInt8 op, UInt16 id, UInt8 v) {
    if (!id) return -1;
    if (op==1) {
        if (v>=2 || ids[v] || id!=ids[2]+1) return -1;
        ids[v]=ids[2]=id;
        flags[v]=0;
        return 0;
    }
    int i = ids[0]==id ? 0 : 1;
    if (ids[i]!=id) return -1;
    auto &f=flags[i];
    if ((f & Returned) && (f & Notified)) {
        if (op==7) return buf[i];
        if (op!=8) return -1;
        ids[i]=0;
        return 0;
    }
    switch(op) {
    case 2:
        if ((f & (Written|Stopped)) || v>125) return -1;
        buf[i]=v;
        f|=Written;
        break;
    case 3:
        if ((f & Stopped) || !(f & (Written|Canceled))) return -1;
        f|=Stopped;
        break;
    case 4:
        if (!(f & Stopped) || (f & Returned)) return -1;
        f|=Returned;
        break;
    case 5:
        if (!(f & Written) || (f & Notified)) return -1;
        f|=Notified;
        break;
    case 6:
        if (f & Canceled) return -1;
        f|=Canceled;
        break;
    default: return -1;
    }
    if ((f & Returned) && (f & Canceled)) ids[i]=0;
    return 0;
}
