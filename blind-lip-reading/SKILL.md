---
name: blind-lip-reading
description: "Read a consenting speaker's silent test clip using visual evidence only. Use for read my lips, guess what I said, decode my muted video, a silent phrase challenge, or a frame-by-frame mouth viewer. Give one time-linked best reading before the reveal, mark ambiguous words, and compare it with the answer afterward."
---

# Blind Lip Reading

Give the participant a fair first guess and a way to inspect it. Use a short clip of the person asking or a willing participant. Keep private material, credentials and bystanders out of the exercise. Use the supplied environment. Never upload a clip, frame, or answer to an outside service. Keep working files outside the skill.

## Make the first pass blind

1. If a clip is attached, start there. If missing, ask only for the clip. For a fresh round, suggest a made-up sentence, a neutral filename and a new chat. Let the speaker keep the answer until the guess is recorded. Accept natural angles, including a profile.
2. **Use the picture alone.** Muted playback can still have a full audio stream. Decode only video. Skip subtitles, filenames, transcripts, articles, search and prior quotes. If text overlays give away the answer, crop them out before inspecting the movement. If the answer was already exposed, label the result assisted.
3. When the host offers visual-only video inspection, sample the full timeline, then request dense windows across the speaking interval. Page through the results. For a local file, use the helpers below. If you have neither frames nor access to a local decoder, say what is missing. Never claim frame-by-frame review after seeing only a thumbnail or overview.

## Follow one mouth

- Orient the image and locate the speaker in a wide view. Split at camera cuts. Mark the last resting frame before speech, the first movement, pauses, obstructions and return to rest. Leave a little context on each side. A smile or turn alone is weak evidence.
- Make a close crop with both lips, a little cheek and the chin. Anchor it to the nose and jaw, then compare an independently chosen wider crop. If the head moves, set keyframes at turns and recheck visually between them. Never treat a tracking jump as a syllable.
- For a profile, watch the lip silhouette, rounding, the lower lip approaching the teeth, and full closures. A hidden corner stays unknown. Behind glass, check which specks stay fixed while the head moves. Only use fixed-pattern reduction on a locked view. Always check the same unfiltered frame. Discard any clue that appears only after filtering. Never invent detail, interpolate mouth motion, or reconstruct a hidden frame.
- Review each speaking frame in order where available. Check transitions into and out of distinctive shapes, repeated sequences, pauses and relative duration. A closure can fit several sounds, including p, b and m. One opening need not equal one word. Mark hidden spans `[unclear]` rather than filling them for fluency.

## Compare the readings

Make an initial visual pass before using an optional visual speech model. Inspect the complete phrase, then overlapping shorter windows. Change crop scale or boundaries slightly and revisit the least stable word and the final syllable. Use a second reading as a cross-check. Outputs from the same model are correlated. A repeated guess is not a measured probability.

Separate visible cues from language-based guesses. A familiar quotation or a grammatical ending may fit even when the decisive motion is hidden. Keep the strongest alternative for a disputed word. If a visual model was actually run, name it and report meaningful disagreements. Never imply a visual decoder ran merely because the review helper worked.

## Return the result

Lead with **My best reading is “…”** in the speaker's language. Give source times for the phrase and the weakest word. Add one short observation and the strongest plausible alternative if useful. When only fragments are visible, give those fragments. If no reading is defensible, say so and identify the specific obstruction. Avoid exactness claims before a reveal.

Record that first guess in the reply. When local tools are available, provide a private `review.html` comparing the two views with the guess hidden until requested. Do not publish the viewer. After the participant supplies the actual sentence, compare the original prediction word by word, noting substitutions, omissions and additions. Report exact text separately from differences in case or punctuation. Never change the first prediction to match the answer.

## Local route

Run from a private working directory outside this skill with Python 3.10+ and the packages in `scripts/requirements.txt`. Replace the example script path and use a fresh output folder for each run. All numbers below are examples. Use the real clip's measurements.

```sh
python "/path/to/blind-lip-reading/scripts/review.py" clip.mov work/overview --overview
python "/path/to/blind-lip-reading/scripts/review.py" clip.mov work/detail --start 1.4 --end 4.2 --crop .25 .38 .66 .70
```

1. Inspect `sheet-*.jpg`. The overview samples up to 24 frames. Detail exports every source frame in the requested interval. Compare the corresponding `filtered-*.jpg` sheets to the originals. Seconds are start-inclusive and end-exclusive. Fractions are left, top, right, bottom in the upright frame. Use short windows that cover the utterance. Check `frames.json` for source indices and times. Audio presence is reported without decoding it.
2. For movement add `--track centers.csv` with rows `frame,x,y` and no header. Coordinates are normalized mouth centers. The crop supplies width and height. Linear interpolation moves only the crop. Check the end positions. Add `--glass` only for fixed glass, after comparing an untreated pass.
3. To add clickable phrases rerun into a fresh directory with `--notes notes.json`. Use actual source frame numbers for inclusive intervals. Store the guess exactly as first given. Keep `review.html` private. Its images and notes are embedded, including hidden words.

```json
{"guess":"[unclear]","phrases":[{"start":45,"end":63,"text":"[unclear]","note":"Lower lip hidden during the turn."}]}
```

Check that the viewer opens offline, steps in both directions, and shows the correct frames for each phrase. For an optional local CTC pass with compatible weights already available, see [visual speech](scripts/visual.py). The viewer and frame sheets work without weights. Keep original media intact and clean up temporary sheets after review.
