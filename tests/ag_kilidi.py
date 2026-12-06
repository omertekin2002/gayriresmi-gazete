"""Sınamalar için ağ kilidi. `kur()` sonrasında `urllib.request.urlopen` ya da bir soket bağlantısı denenirse `AgaCikildi`
yükselir. `AgaCikildi` bir `Exception` değil `BaseException` alt sınıfıdır; böylece `yerel_tamamla.istek()` içindeki
`except Exception` onu yutup yeniden denemeye geçemez, sınama hata verir.

Sınamaların başlattığı Python alt süreçleri (ör. `yaz_ciktilar()`ın çalıştırdığı `render_readme.py`) de kilitlidir:
`ortak.gecici_depo()` PYTHONPATH'e `tests/alt_surec/` ekler, oradaki `sitecustomize.py` bu kilidi kurar."""
import socket, urllib.request


class AgaCikildi(BaseException):
    """Sınamalar ağa çıkmaz; beklenmedik bir bağlantı denemesi bunu yükseltir."""


def _ag_yasak(*a, **kw):
    raise AgaCikildi(f'sınama ağa çıkmaya çalıştı: {a[:1]!r}')


def kur():
    urllib.request.urlopen = _ag_yasak
    socket.socket.connect = _ag_yasak
    socket.socket.connect_ex = _ag_yasak
    socket.create_connection = _ag_yasak
