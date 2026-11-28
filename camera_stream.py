#!/usr/bin/env python3
"""Live MJPEG camera stream for the robot. Open http://<pi-ip>:8000 in a browser."""
import io
import socketserver
from http import server
from threading import Condition

from picamera2 import Picamera2
from picamera2.encoders import JpegEncoder
from picamera2.outputs import FileOutput

PAGE = """<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Robot Camera</title><style>
body{margin:0;background:#111;color:#eee;font-family:sans-serif;text-align:center}
#wrap{display:flex;justify-content:center;align-items:center;height:85vh;overflow:hidden}
img{max-width:100%;max-height:85vh;transition:transform .2s}
button{margin:8px;padding:10px 18px;font-size:16px}
</style></head><body>
<div id="wrap"><img id="cam" src="stream.mjpg"></div>
<button onclick="rot(-90)">&#8634; Rotate left</button><button onclick="rot(90)">Rotate right &#8635;</button>
<script>
let r=0;try{r=+localStorage.getItem('rot')||0}catch(e){}
const img=document.getElementById('cam');
function apply(){img.style.transform='rotate('+r+'deg)'}
function rot(d){r=(r+d)%360;try{localStorage.setItem('rot',r)}catch(e){}apply()}
apply();
</script></body></html>"""


class StreamingOutput(io.BufferedIOBase):
    def __init__(self):
        self.frame = None
        self.condition = Condition()

    def write(self, buf):
        with self.condition:
            self.frame = buf
            self.condition.notify_all()


class StreamingHandler(server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            content = PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", len(content))
            self.end_headers()
            self.wfile.write(content)
        elif self.path == "/stream.mjpg":
            self.send_response(200)
            self.send_header("Cache-Control", "no-cache, private")
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=FRAME")
            self.end_headers()
            try:
                while True:
                    with output.condition:
                        output.condition.wait()
                        frame = output.frame
                    self.wfile.write(b"--FRAME\r\n")
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Content-Length", len(frame))
                    self.end_headers()
                    self.wfile.write(frame)
                    self.wfile.write(b"\r\n")
            except (BrokenPipeError, ConnectionResetError):
                pass
        else:
            self.send_error(404)

    def log_message(self, *args):
        pass


class StreamingServer(socketserver.ThreadingMixIn, server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True


picam2 = Picamera2()
picam2.configure(picam2.create_video_configuration(main={"size": (640, 480)}))
output = StreamingOutput()
picam2.start_recording(JpegEncoder(), FileOutput(output))
try:
    print("Streaming on port 8000", flush=True)
    StreamingServer(("", 8000), StreamingHandler).serve_forever()
finally:
    picam2.stop_recording()
