"""Run with python tests/smoke.py after installing scripts/requirements.txt."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import cv2 as cv
import numpy as np

scripts = Path(__file__).resolve().parents[1] / "blind-lip-reading" / "scripts"
sys.path.insert(0, str(scripts))
from visual import read_pairs, decode

with TemporaryDirectory() as folder:
    root = Path(folder)
    clip = root / "private-source.avi"
    writer = cv.VideoWriter(str(clip), cv.VideoWriter_fourcc(*"MJPG"), 20, (160,120))
    assert writer.isOpened()
    for i in range(40):
        frame = np.full((120,160,3),145,np.uint8)
        cv.ellipse(frame,(52+i,60),(22,2+i%9),0,0,360,(30,26,20),-1)
        writer.write(frame)
    writer.release()
    track = root/"track.csv"
    track.write_text("0,0.325,0.5\n39,0.57,0.5\n")
    notes = root/"notes.json"
    notes.write_text(json.dumps({"guess":"</script><b>test</b>","phrases":[{"start":8,"end":14,"text":"[unclear]"}]}))
    def run(name,*options):
        return subprocess.run([sys.executable,"-B",str(scripts/"review.py"),str(clip),str(root/name),*options],capture_output=True)
    assert run("overview","--overview").returncode == 0
    assert len(json.loads((root/"overview/frames.json").read_text())["frames"])==24
    assert run("detail","--start","0.25","--end","1.25","--crop",".1",".2",".6",".8",
               "--glass","--track",str(track),"--notes",str(notes)).returncode==0
    report = root/"detail"
    meta = json.loads((report/"frames.json").read_text())
    assert not meta["audio_used"] and not meta["audio_present"]
    text = (report/"review.html").read_text(encoding="utf-8")
    assert "</script><b>" not in text and clip.name not in text and str(root) not in text
    ids,images=read_pairs(report)
    assert list(ids[:,0])==list(range(5,25)) and len(images)==20
    assert images[0].shape==(72,160)
    assert (report/"sheet-001.jpg").exists() and (report/"filtered-001.jpg").exists()
    assert run("detail").returncode!=0
    assert run("invalid","--crop","0",".2","1.3","1").returncode!=0
    assert run("empty","--start","8").returncode!=0
    assert decode(np.eye(4)[[1,1,0,1,2,3]],["blank","A","B","EOS"],range(6))[0]=="AAB"
    print("Synthetic checks passed.")
