"""Package the course SVG as the native Windows multi-resolution icon."""
from pathlib import Path
import struct
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1] / 'mlcourse'
sizes = [16,20,24,32,40,48,64,128,256]
index = struct.pack('<HHH',0,1,len(sizes))
images = bytearray()
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={'width':256,'height':256})
    page.set_content('<style>body{margin:0}</style>'+(root/'ui/mark.svg').read_text(encoding='utf-8'))
    for size in sizes:
        page.set_viewport_size(dict(width=size,height=size))
        blob = page.screenshot(omit_background=True)
        index += struct.pack('<BBBBHHII',size%256,size%256,0,0,1,32,len(blob),6+16*len(sizes)+len(images))
        images.extend(blob)
    browser.close()
(root/'windows/app.ico').write_bytes(index+images)
