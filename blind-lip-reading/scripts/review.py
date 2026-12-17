"""Build a local video-only contact sheet and a portable paired-frame review."""
from __future__ import annotations

import argparse
import base64
import csv
import json
import math
from pathlib import Path

import av
import cv2 as cv
import numpy as np


def parse():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("clip", type=Path)
    p.add_argument("out", type=Path, help="A new, private directory")
    p.add_argument("--overview", action="store_true", help="Sample up to 24 frames")
    p.add_argument("--start", type=float, default=0.)
    p.add_argument("--end", type=float, default=math.inf)
    p.add_argument("--crop", nargs=4, type=float, default=(0., 0., 1., 1.),
                   metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"))
    p.add_argument("--track", type=Path, help="CSV rows: source frame, center x, center y")
    p.add_argument("--glass", action="store_true", help="Reduce stationary fine detail on fixed glass")
    p.add_argument("--notes", type=Path, help="Local JSON first guess and phrase intervals")
    a = p.parse_args()
    l, t, r, b = a.crop
    if not (0 <= l < r <= 1 and 0 <= t < b <= 1):
        p.error("Crop needs ordered fractional edges inside [0, 1].")
    if not (0 <= a.start < a.end):
        p.error("Check start and end seconds.")
    if not a.clip.is_file() or a.out.exists() or a.out.is_symlink():
        p.error("Use a local video and a fresh output directory.")
    if a.overview and (a.notes or a.glass):
        p.error("Use glass or notes only in dense review mode.")
    return a


def decode(path):
    # Open a file handle and select the video stream explicitly. No audio frames.
    with path.open("rb") as src, av.open(src, options={"protocol_whitelist": "file"}) as media:
        if not media.streams.video:
            raise ValueError("No video stream.")
        stream = media.streams.video[0]
        rate = float(stream.average_rate or 0)
        origin = prev = None
        for i, frame in enumerate(media.decode(stream)):
            stamp = frame.time
            if stamp is not None and origin is None:
                origin = stamp - (i / rate if i and rate else 0)
            ts = stamp - origin if stamp is not None else None
            inferred = ts is None or (prev is not None and ts <= prev)
            if inferred:
                if not rate:
                    raise ValueError("No usable frame time or frame rate.")
                ts = 0. if prev is None else prev + 1 / rate
            prev = ts
            yield i, round(ts, 6), inferred, frame, bool(media.streams.audio)


def read_track(path):
    if not path:
        return None
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = [
            (int(row[0]), float(row[1]), float(row[2])) for row in csv.reader(f) if row]
    if not rows or any(n < 0 or not (0 <= x <= 1 and 0 <= y <= 1) for n, x, y in rows):
        raise ValueError("Expected frame,x,y with normalized coordinates.")
    if any(a[0] >= b[0] for a, b in zip(rows, rows[1:])):
        raise ValueError("Track frame numbers must increase.")
    return np.asarray(rows).T


def rect(crop, track, i, w, h):
    l, t, r, b = crop
    cw, ch = round((r-l)*w), round((b-t)*h)
    if min(cw, ch) < 4:
        raise ValueError("Crop too small.")
    if track is not None:
        l = np.interp(i, track[0], track[1]) - (r-l)/2
        t = np.interp(i, track[0], track[2]) - (b-t)/2
    x, y = max(0, min(w-cw, round(l*w))), max(0, min(h-ch, round(t*h)))
    return x, y, x+cw, y+ch


def collect(a):
    track = read_track(a.track)
    picked = None
    if a.overview:
        valid = [i for i, t, *_ in decode(a.clip) if a.start <= t < a.end]
        if not valid:
            raise ValueError("No frames in that interval.")
        picked = {valid[j] for j in np.linspace(0, len(valid)-1, min(24, len(valid)), dtype=int)}
    frames, records, shape = [], [], None
    for i, ts, estimate, frame, audio in decode(a.clip):
        if ts >= a.end:
            break
        if ts < a.start or (picked is not None and i not in picked):
            continue
        if len(frames) >= 900:
            raise ValueError("Over 900 frames. Split on a pause and use --start and --end.")
        image = frame.to_ndarray(format="bgr24")
        turn = int(getattr(frame, "rotation", 0))
        image = np.rot90(image, round(turn/90) % 4)
        h, w = image.shape[:2]
        if shape and shape != (h, w):
            raise ValueError("Image size changed. Split this take at the change.")
        shape = h, w
        x, y, r, b = rect(a.crop, track, i, w, h)
        roi = np.ascontiguousarray(image[y:b, x:r])
        scale = min(1., (440 if a.overview else 360)/max(roi.shape[:2]))
        if scale < 1.:
            roi = cv.resize(roi, (max(1, round((r-x)*scale)), max(1, round((b-y)*scale))),
                            interpolation=cv.INTER_AREA)
        frames.append(roi.copy())
        records.append(dict(frame=i, time=ts, estimated=estimate, crop=[x,y,r,b]))
    if not frames:
        raise ValueError("No frames in that interval.")
    meta = dict(width=w, height=h, audio_present=audio, audio_used=False, mode="overview" if a.overview else "every frame",
                glass=a.glass, frames=records)
    return frames, meta


def enhance(frames, meta):
    """Estimate fine stationary texture in camera coordinates, before any center motion."""
    gray = [cv.cvtColor(x, cv.COLOR_BGR2GRAY) for x in frames]
    field = None
    if meta["glass"]:
        if len(frames) < 12:
            raise ValueError("Glass mode needs at least 12 frames and a fixed camera.")
        boxes = np.array([r["crop"] for r in meta["frames"]])
        left, top = boxes[:, :2].min(axis=0)
        h, w = gray[0].shape
        sx, sy = w/(boxes[0,2]-boxes[0,0]), h/(boxes[0,3]-boxes[0,1])
        offsets = np.rint((boxes[:,:2] - [left, top])*[sx,sy]).astype(int)
        ow, oh = offsets.max(axis=0) + [w,h]
        if ow*oh > 700_000:
            raise ValueError("Track moves too far for glass mode. Use shorter windows.")
        ids = np.linspace(0, len(gray)-1, min(len(gray),29), dtype=int)
        buf = np.zeros((len(ids),oh,ow), np.float32)
        for j, i in enumerate(ids):
            x, y = offsets[i]
            g = gray[i].astype(np.float32)
            buf[j,y:y+h,x:x+w] = g - cv.GaussianBlur(g,(0,0),2.1)
        field = np.clip(np.median(buf,axis=0),-32,32)
        del buf
    # Keep the same gain for the entire interval to avoid pumping on lip openings.
    proxy = np.stack([g[::4,::4] for g in gray])
    lo,mid,hi = np.percentile(proxy,[3,50,97])
    gain = float(np.clip(196 / max(1, hi-lo),1,2))
    for j, g in enumerate(gray):
        if field is not None:
            x,y = offsets[j]
            grain = field[y:y+h,x:x+w]
            raw = g.astype(np.float32)
            detail = raw-cv.GaussianBlur(raw,(0,0),2.1)
            corr = cv.GaussianBlur(detail*grain,(0,0),5)
            power = cv.GaussianBlur(grain*grain,(0,0),5)
            strength = np.clip(corr/(power+4),0,1.25)
            g = np.clip(raw-strength*grain,0,255).astype(np.uint8)
        # Per-frame processing only. Preserve unmodified, matched crops.
        cleaned = cv.bilateralFilter(g,5,12,1.5)
        yield np.clip((cleaned.astype(np.float32)-float(mid))*gain+126,0,255).astype(np.uint8)


def sheets(frames, meta, out, prefix="sheet"):
    cols = 4 if meta["mode"] == "overview" else 5
    tw = 218 if cols == 4 else 184
    th = min(340, max(96, round(tw*frames[0].shape[0]/frames[0].shape[1])))
    count = cols * (6 if cols==4 else 8)
    for k in range(0,len(frames),count):
        batch = frames[k:k+count]
        canvas = np.full((math.ceil(len(batch)/cols)*(th+26),cols*tw,3),22,np.uint8)
        for j,f in enumerate(batch):
            x, y = (j%cols)*tw, (j//cols)*(th+26)
            h,w = f.shape[:2]
            ratio = min((tw-2)/w,th/h)
            rw,rh = max(1,round(w*ratio)),max(1,round(h*ratio))
            xx,yy=x+(tw-rw)//2,y+(th-rh)//2
            canvas[yy:yy+rh,xx:xx+rw] = cv.resize(f,(rw,rh),interpolation=cv.INTER_AREA if ratio<1 else cv.INTER_CUBIC)
            r = meta["frames"][k+j]
            cv.putText(canvas,f"#{r['frame']}   {r['time']:.3f}s",(x+5,y+th+18),cv.FONT_HERSHEY_SIMPLEX,.44,(194,225,155),1,cv.LINE_AA)
        (out/f"{prefix}-{k//count+1:03}.jpg").write_bytes(cv.imencode(".jpg",canvas,[cv.IMWRITE_JPEG_QUALITY,95])[1].tobytes())


def notes(path, meta):
    if not path:
        return {"guess":"", "phrases":[]}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    ids = {f["frame"] for f in meta["frames"]}
    guess = data.get("guess","")
    if not isinstance(guess,str) or not guess.strip():
        raise ValueError("Supply the original guess as text.")
    result = []
    for row in data.get("phrases",[]):
        a,b = row["start"],row["end"]
        if a not in ids or b not in ids or a>b or not isinstance(row["text"],str):
            raise ValueError("Use inclusive frame numbers from the selected window and a text label.")
        result.append(dict(start=int(a),end=int(b),text=row["text"],note=str(row.get("note",""))))
    return {"guess":guess,"phrases":result}


def main():
    a = parse()
    frames,meta = collect(a)
    detail = None
    if not a.overview:
        info = notes(a.notes,meta)
        pairs = []
        filtered = [cv.cvtColor(im,cv.COLOR_GRAY2BGR) for im in enhance(frames,meta)]
        for orig,filt in zip(frames,filtered):
            pair = np.hstack([orig,filt])
            pairs.append(base64.b64encode(cv.imencode(".png",pair)[1]).decode("ascii"))
        payload = dict(frames=[[f["frame"],f["time"]] for f in meta["frames"]], images=pairs,
                       estimate=any(f["estimated"] for f in meta["frames"]), glass=a.glass, **info)
        safe = json.dumps(payload,ensure_ascii=True,separators=(",",":")).replace("<","\\u003c")
        detail = Path(__file__).with_name("viewer.html").read_text(encoding="utf-8").replace("/*DATA*/",safe)
    a.out.mkdir(parents=True,exist_ok=False)
    sheets(frames,meta,a.out)
    (a.out/"frames.json").write_text(json.dumps(meta,indent=1),encoding="utf-8")
    if detail:
        sheets(filtered,meta,a.out,"filtered")
        (a.out/"review.html").write_text(detail,encoding="utf-8")
    print(f"{len(frames)} frames in {a.out}. Audio present: {meta['audio_present']}. Audio decoded: no.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, IndexError, OSError, cv.error) as e:
        raise SystemExit(f"Review failed: {e}") from None
