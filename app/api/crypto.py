def bkn(p_skey: str) -> int:
    t = 5381
    for ch in p_skey:
        t += (t << 5) + ord(ch)
    return t & 2147483647


def ptqr_token(qrsig: str) -> int:
    e = 0
    for ch in qrsig:
        e += (e << 5) + ord(ch)
    return 2147483647 & e
