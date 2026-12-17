"""Optional local visual-only cross-check with a compatible English CTC export.

Use trusted, previously installed weights only. Requires onnxruntime, plus the
review dependencies. Expected input is normalized grayscale [1,1,T,88,88],
nominally 25 fps. Output is [T,V] or [1,T,V] logits. Supply a JSON list of
SentencePiece tokens in the model's order with blank at 0 and EOS last.
No model, tokenizer, downloads or network calls are included.

python visual.py review-dir model.onnx tokens.json

Start from a tightly centered, tracked mouth crop produced by review.py. Set
--width to the fraction of the crop width occupied by the desired square.
These views are related readings, not independent votes. Greedy token
emission frames are approximate anchors, not phoneme boundaries.
"""
import argparse
import json
from pathlib import Path

import cv2 as cv
import numpy as np


def read_pairs(path):
    doc = (path / "review.html").read_text(encoding="utf-8")
    key = "const data="
    if key not in doc:
        raise ValueError("Expected a review.html built by this skill.")
    # Read only the data object. Never execute markup or expose the stored guess.
    data, _ = json.JSONDecoder().raw_decode(doc,doc.index(key)+len(key))
    from base64 import b64decode
    images = []
    for content in data["images"]:
        im = cv.imdecode(np.frombuffer(b64decode(content, validate=True),np.uint8), cv.IMREAD_GRAYSCALE)
        if im is None or im.shape[1] % 2:
            raise ValueError("Invalid paired image.")
        images.append(im)
    return np.array(data["frames"]),images


def sample(times,fps):
    if len(times)<2 or np.any(np.diff(times)<=0):
        raise ValueError("Need increasing timestamps and two or more frames.")
    targets=np.arange(times[0],times[-1]+0.00001,1/fps)
    indices=np.searchsorted(times,targets).clip(1,len(times)-1)
    earlier=(targets-times[indices-1] <= times[indices]-targets)
    return indices-earlier.astype(int)


def decode(scores,tokens,ids):
    if scores.ndim==3 and scores.shape[0]==1:
        scores=scores[0]
    if scores.shape!=(len(ids),len(tokens)) or not np.isfinite(scores).all():
        raise ValueError("Check the output dimensions, frame rate and tokenizer.")
    units=[]
    previous=None
    for src,k in zip(ids,scores.argmax(-1)):
        if k!=previous and k not in (0,len(tokens)-1):
            units.append((int(src),tokens[k].replace("▁"," ")))
        previous=k
    return "".join(t for _,t in units).strip(),units


def run():
    import onnxruntime as ort
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("model",type=Path)
    p.add_argument("tokens",type=Path)
    p.add_argument("--width",type=float,default=.60)
    p.add_argument("--fps",type=float,default=25)
    a=p.parse_args()
    if not (.1<=a.width<=1 and 1<=a.fps<=120):
        p.error("Expected width 0.1 to 1 and fps 1 to 120.")
    vocab=json.loads(a.tokens.read_text(encoding="utf-8-sig"))
    if not isinstance(vocab,list) or not all(isinstance(t,str) for t in vocab):
        p.error("Expected an ordered list of token strings.")
    frames,imgs=read_pairs(a.folder)
    ix=sample(frames[:,1],a.fps)
    cfg=ort.SessionOptions()
    cfg.intra_op_num_threads=4
    model=ort.InferenceSession(str(a.model),cfg,providers=["CPUExecutionProvider"])
    inp=model.get_inputs()[0]
    height,width=imgs[0].shape
    base=min(round(width/2*a.width),round(height/1.12),round(width/2/1.12))
    if base < 8:
        p.error("Mouth crop is too small for two distinct passes.")
    for mode,view,scale in [("original",0,1),("filtered",1,1),("wider",0,1.12),("filtered-wide",1,1.12),("filtered-mirrored",1,1)]:
        patches=[]
        for i in ix:
            img=np.hsplit(imgs[i],2)[view]
            if mode=="filtered-mirrored": img = cv.flip(img,1)
            h,w=img.shape
            side=min(h,w,round(base*scale))
            x,y=(w-side)//2,(h-side)//2
            patches.append(cv.resize(img[y:y+side,x:x+side],(88,88),interpolation=cv.INTER_CUBIC))
        inputs=(np.asarray(patches,dtype=np.float32)/255.-.421)/.165
        out=model.run(None,{inp.name:inputs[None,None]})[0]
        text,anchors=decode(out,vocab,frames[ix,0])
        print(json.dumps(dict(view=mode,reading=text,emissions=anchors),ensure_ascii=True),flush=True)


if __name__=="__main__":
    run()
