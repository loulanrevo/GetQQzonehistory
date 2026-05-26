def bkn(p_skey: str) -> int:
    if not isinstance(p_skey, str):
        p_skey = str(p_skey) if p_skey is not None else ""
    t = 5381
    for ch in p_skey:
        t += (t << 5) + ord(ch)
    return t & 2147483647


def ptqr_token(qrsig: str) -> int:
    if not isinstance(qrsig, str):
        qrsig = str(qrsig) if qrsig is not None else ""
    e = 0
    for ch in qrsig:
        e += (e << 5) + ord(ch)
    return 2147483647 & e
