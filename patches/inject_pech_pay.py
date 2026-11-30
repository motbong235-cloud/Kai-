#!/usr/bin/env python3
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
BOT = ROOT / "kaijaklike_bot.py"
HELPERS = (ROOT / "patches" / "pech_helpers_snippet.py").read_text(encoding="utf-8")

def main():
    src = BOT.read_text(encoding="utf-8")
    if "def _send_deposit_qr_pech(" in src:
        print("[inject_pech] already")
        return
    if '"rielpay_enabled": True}' in src and "pech_enabled" not in src:
        src = src.replace('"rielpay_enabled": True}', '"rielpay_enabled": True, "pech_enabled": True}', 1)
        print("[inject_pech] toggle")
    old_lab = 'PAY_METHOD_LABELS = {"aba": "💳 ABA PayWay (KS)", "khpay": "💠 KHPAY", "rielpay": "💳 ABA PayWay"}  # rielpay = user-facing ABA'
    new_lab = 'PAY_METHOD_LABELS = {"aba": "💳 ABA PayWay (KS)", "khpay": "💠 KHPAY", "rielpay": "💳 ABA PayWay", "pech": "💠 Pech ABA KHQR"}  # pech'
    if old_lab in src:
        src = src.replace(old_lab, new_lab, 1)
        print("[inject_pech] labels")
    old_st = (
        '        elif method == "rielpay":\n'
        '            configured = has_rielpay()\n'
        '        else:\n'
        '            configured = has_khpay()'
    )
    new_st = (
        '        elif method == "rielpay":\n'
        '            configured = has_rielpay()\n'
        '        elif method == "pech":\n'
        '            configured = has_pech()\n'
        '        else:\n'
        '            configured = has_khpay()'
    )
    if old_st in src:
        src = src.replace(old_st, new_st, 1)
        print("[inject_pech] status")
    if '_last_rielpay_error = ""' in src:
        src = src.replace('_last_rielpay_error = ""', HELPERS.rstrip() + '\n\n_last_rielpay_error = ""', 1)
        print("[inject_pech] helpers")
    riel_ok = 'rielpay_ok  = has_rielpay() and is_pay_method_enabled("rielpay")'
    if riel_ok in src and "pech_ok" not in src:
        src = src.replace(riel_ok, riel_ok + '\n    pech_ok     = has_pech() and is_pech_enabled()', 1)
        print("[inject_pech] pech_ok")
    needle = 'if rielpay_ok:  available.append(("rielpay", "💳 ABA PayWay · Auto QR", "primary"))'
    if needle in src and '("pech"' not in src[src.find(needle):src.find(needle)+250]:
        src = src.replace(
            needle,
            needle + '\n        if pech_ok:    available.append(("pech", "💠 Pech ABA KHQR · Auto", "primary"))',
            1,
        )
        print("[inject_pech] list")
    marker = '    if method == "rielpay":\n        _send_deposit_qr_rielpay'
    # only in deposit process - first occurrence after cooldown is fine
    if marker in src:
        # avoid double
        if 'if method == "pech":\n        _send_deposit_qr_pech' not in src:
            src = src.replace(
                marker,
                '    if method == "pech":\n'
                '        _send_deposit_qr_pech(uid, amount, promo_code_name=promo_code_name, bonus=bonus,\n'
                '                              promo_bonus=promo_bonus, auto_bonus=auto_bonus)\n'
                '        return\n' + marker,
                1,
            )
            print("[inject_pech] route")
    if '"camrapid": "CamRapidPay KHQR",' in src and '"pech": "Pech ABA KHQR"' not in src:
        src = src.replace(
            '"camrapid": "CamRapidPay KHQR",',
            '"camrapid": "CamRapidPay KHQR",\n                "pech": "Pech ABA KHQR",',
            1,
        )
    BOT.write_text(src, encoding="utf-8")
    print("[inject_pech] done")

if __name__ == "__main__":
    main()
