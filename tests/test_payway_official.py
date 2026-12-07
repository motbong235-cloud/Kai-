import base64, hashlib, hmac, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from unittest import mock
import payway_official as pw

KEY = "testkey"

def b64(s): return base64.b64encode(hmac.new(KEY.encode(), s.encode(), hashlib.sha512).digest()).decode()

def test_sign_generate_qr_order():
    p = {"req_time":"20261207000000","merchant_id":"m1","tran_id":"T1","amount":1.5,
         "payment_option":"abapay_khqr","currency":"USD","lifetime":5,"qr_image_template":"t"}
    assert pw.sign_generate_qr(p, KEY) == b64("20261207000000m1T11.5abapay_khqrUSD5t")

def test_sign_check():
    assert pw.sign_check("20261207000000","m1","T1",KEY) == b64("20261207000000m1T1")

def test_tran_id_len():
    assert len(pw.new_tran_id(5560123456)) <= 20

class R:
    def __init__(s, j): s._j=j; s.content=b"x"; s.status_code=200
    def json(s): return s._j

def test_create_and_check(monkeypatch=None):
    os.environ.update(PAYWAY_MERCHANT_ID="m1", PAYWAY_API_KEY=KEY)
    ok = {"status":{"code":"0","message":"Success","trace_id":"x"},"qrString":"000201","qrImage":"data:image/png;base64,AA==","abapay_deeplink":"abamobilebank://x","amount":1.5}
    with mock.patch("requests.post", return_value=R(ok)) as m:
        r = pw.create_qr(1, 1.5)
        body = m.call_args.kwargs["json"]
        assert body["hash"] == pw.sign_generate_qr(body, KEY) and r["qr_string"] == "000201"
        assert m.call_args.args[0].endswith("/generate-qr")
    bad = {"status":{"code":"5","message":"invalid hash"}}
    with mock.patch("requests.post", return_value=R(bad)):
        assert pw.create_qr(1, 1) is None and "invalid hash" in pw.last_error
    paid = {"data":{"payment_status_code":0,"payment_status":"APPROVED","payment_amount":1.5}}
    with mock.patch("requests.post", return_value=R(paid)):
        assert pw.check_detail("T1")["paid"] and pw.check_detail("T1")["amount"] == 1.5
    pend = {"data":{"payment_status_code":2,"payment_status":"PENDING"}}
    with mock.patch("requests.post", return_value=R(pend)):
        assert not pw.check("T1")
    pre = {"data":{"payment_status_code":0,"payment_status":"PRE-AUTH"}}
    with mock.patch("requests.post", return_value=R(pre)):
        assert not pw.check("T1")

if __name__ == "__main__":
    for n,f in list(globals().items()):
        if n.startswith("test_"): f(); print("ok", n)
