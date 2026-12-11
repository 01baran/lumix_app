import io
import socket
import threading
import urllib.request

from kivy.app import App
from kivy.clock import Clock
from kivy.core.image import Image as CoreImage
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.floatlayout import FloatLayout

CAM_IP = "192.168.54.1"
UDP_PORT = 49199


def bind_to_wifi():
    """Android'in kamera Wi-Fi'ini (internetsiz) kullanmasini zorla."""
    try:
        from jnius import autoclass
        Context = autoclass("android.content.Context")
        Activity = autoclass("org.kivy.android.PythonActivity")
        NC = autoclass("android.net.NetworkCapabilities")
        cm = Activity.mActivity.getSystemService(Context.CONNECTIVITY_SERVICE)
        for n in cm.getAllNetworks():
            caps = cm.getNetworkCapabilities(n)
            if caps and caps.hasTransport(NC.TRANSPORT_WIFI):
                cm.bindProcessToNetwork(n)
                return "wifi baglandi"
    except Exception as e:
        return "bind yok: %s" % e
    return "wifi bulunamadi"


def cam(path):
    url = "http://%s/cam.cgi?%s" % (CAM_IP, path)
    try:
        with urllib.request.urlopen(url, timeout=4) as r:
            return "OK " + r.read().decode(errors="ignore")[:40]
    except Exception as e:
        return "HATA %s" % e


class Viewer(FloatLayout):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.img = Image(allow_stretch=True, keep_ratio=True)
        self.add_widget(self.img)
        self.info = Label(text="Basliyor...", size_hint=(1, None), height=40,
                          pos_hint={"top": 1}, color=(1, 1, 0, 1))
        self.add_widget(self.info)
        self.frame = None
        self.packets = 0
        self.frames = 0
        self.status = ""
        threading.Thread(target=self.start, daemon=True).start()
        Clock.schedule_interval(self.update, 1 / 25.0)

    def start(self):
        self.status = bind_to_wifi()
        cam("mode=accctrl&type=req_acc&value=4D454930-0100-1000-8000-0010DE000001&value2=AndroidMonitor")
        cam("mode=camcmd&value=recmode")
        self.status += " | " + cam("mode=startstream&value=%d" % UDP_PORT)
        self.receive()

    def receive(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("0.0.0.0", UDP_PORT))
        sock.settimeout(2)
        buf = b""
        while True:
            try:
                data, _ = sock.recvfrom(65535)
            except socket.timeout:
                continue
            self.packets += 1
            soi = data.find(b"\xff\xd8", 0, 400)
            if soi != -1:
                if buf:
                    self.frame = buf
                    self.frames += 1
                buf = data[soi:]
            else:
                buf += data[32:]

    def update(self, dt):
        self.info.text = "%s | paket %d kare %d" % (self.status, self.packets, self.frames)
        if self.frame:
            f, self.frame = self.frame, None
            try:
                tex = CoreImage(io.BytesIO(f), ext="jpg").texture
                self.img.texture = tex
            except Exception:
                pass


class LumixApp(App):
    def build(self):
        Window.clearcolor = (0, 0, 0, 1)
        return Viewer()


LumixApp().run()
