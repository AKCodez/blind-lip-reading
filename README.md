# Blind Lip Reading

**Can AI guess the sentence you just said with the sound off?** Film a short line, keep it to yourself, and see where the guess holds up. You can step through the original mouth movement and the filtered view together, right down to the frame.

[**Download the skill ZIP**](https://github.com/AKCodez/blind-lip-reading/releases/latest/download/blind-lip-reading.zip) · [Read the skill](blind-lip-reading/SKILL.md) · [Get the two prompts](https://ariacodez.ai/resources/lip-reading)

## Install

Send this to your coding agent.

```text
Install the blind-lip-reading skill from https://github.com/AKCodez/blind-lip-reading, using the blind-lip-reading folder inside the repo. Leave my videos outside the install folder.
```

Or unzip the download and put the inner `blind-lip-reading` folder in `.agents/skills/` inside your project or in `~/.codex/skills/`. Make sure `blind-lip-reading/SKILL.md` is directly inside the skills folder. Open a new chat there.

## Try it

Record yourself saying a new sentence for three to six seconds. Write down the answer privately. Remove the audio track, use a plain filename like `clip.mov` and keep captions out of the shot. Attach the clip or give your local agent its file path.

```text
$blind-lip-reading Read my lips in this clip using just the frames. Tell me your best guess and which word you're least sure of. Build the private HTML viewer so I can step through the original and filtered views. Wait for me to reveal the sentence.
```

Give the agent the real sentence **after** it commits to a guess. For a harder second round, turn sideways or try talking behind a window. Use a new sentence. Different words can look identical on the lips. Keep the misses, too.

### What I learned behind the glass

A speck on the window can look like part of your mouth. Watch what stays in place when you move your head. Make a second pass with a slightly wider crop, then check the original again. A word that changes with the crop deserves a question mark.

## Local tools

The skill can use an agent's visual inspection tools. For the downloadable viewer, use Python 3.10 or newer. In a private working directory, replace the sample paths with your own. Install the dependencies into an isolated environment.

```sh
python -m pip install -r "/path/to/blind-lip-reading/scripts/requirements.txt"
python "/path/to/blind-lip-reading/scripts/review.py" clip.mov overview --overview
python "/path/to/blind-lip-reading/scripts/review.py" clip.mov detail --start 1 --end 4 --crop .2 .4 .8 .8
```

Open `detail/review.html` locally. The first viewer works without notes. For a clickable reading, give the agent a fresh output directory and `--notes` using [the example format](blind-lip-reading/SKILL.md#local-route). Arrow keys step one source frame. Use **Play** for slow motion. `--track` follows mouth centers you mark. `--glass` reduces fine texture that stays fixed in the shot.

The review script decodes video only. It produces evidence for a visual agent to inspect. It does not transcribe speech on its own. [visual.py](blind-lip-reading/scripts/visual.py) is an optional second opinion for a compatible local ONNX visual speech model. Model weights, tokenizer and ONNX Runtime are separate. No accuracy guarantee.

Use your own harmless recording or a willing participant's test. The included scripts make no network requests. Your host may process attachments remotely. The HTML embeds private images and any supplied guess, even while hidden. Keep outputs out of public folders, issues and repositories.
