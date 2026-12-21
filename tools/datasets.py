"""One-time materialization from the publishers. No downloads at application start."""
from pathlib import Path
from urllib.request import urlopen
import csv, io, hashlib, zipfile, gzip, json
from concurrent.futures import ThreadPoolExecutor

OUT = Path(__file__).resolve().parents[1] / 'mlcourse' / 'data'
BASE = 'https://archive.ics.uci.edu/static/public/'
FILES = {
    'robot': ('194/wall+following+robot+navigation+data.zip', 'sensor_readings_{}.data'),
    'meter': ('433/ultrasonic+flowmeter+diagnostics.zip', 'Flowmeters/Meter D'),
    'ai4i': ('601/ai4i+2020+predictive+maintenance+dataset.zip', 'ai4i2020.csv'),
    'iot': ('https://www.kaggle.com/api/v1/datasets/download/datresearch/industrial-iot-fault-detection-dataset', 'industrial_fault_detection_data_1000.csv'),
    'power': ('294/combined+cycle+power+plant.zip','CCPP/Folds5x2_pp.xlsx')
}

def get(entry):
    key, (url, filename) = entry
    source = url if url.startswith('https') else BASE + url
    res = {}
    with urlopen(source,timeout=60) as request:
        archive = zipfile.ZipFile(io.BytesIO(request.read()))
    for suffix in ([2,4,24] if key == 'robot' else ['']):
        name = filename.format(suffix)
        raw = archive.read(name)
        if key == 'power':
            from openpyxl import load_workbook
            rows = load_workbook(io.BytesIO(raw), read_only=True, data_only=True).worksheets[0].values
            data = io.StringIO()
            csv.writer(data, lineterminator='\n').writerows(rows)
            raw = data.getvalue().encode()
        dst = OUT / (key+str(suffix)+'.csv.gz')
        dst.write_bytes(gzip.compress(raw, mtime=0))
        res[dst.name] = {'source':source,'file':name,'sha256_csv':hashlib.sha256(raw).hexdigest()}
    return res

def write_manifest(files):
    # Keep generated data identical to a Git checkout and the published wheel.
    (OUT / 'manifest.json').write_text(
        json.dumps(files, indent=2) + '\n', encoding='utf-8', newline='\r\n'
    )


if __name__ == '__main__':
    with ThreadPoolExecutor(max_workers=5) as pool:
        files = {k:v for m in pool.map(get, FILES.items()) for k,v in m.items()}
    write_manifest(files)
