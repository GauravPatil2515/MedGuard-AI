"""Prepare scene audio for the corrected CIIA-6 trailer.

Scene 4 now plays English narration followed by the live Marathi warning.
Scene 8 narration is shortened to match the 16 s outro in the storyboard.
"""
import os
import subprocess
from pathlib import Path
from gtts import gTTS

BASE = Path(__file__).resolve().parent
AUDIO = BASE / "audio"

# Scene 4: English narration then the Marathi sample, sequential.
concat_list = BASE / "scene4_audio_concat.txt"
concat_list.write_text(
    "file 'audio/scene4_vernacular.mp3'\n"
    "file 'audio/scene4_vernacular_sample.mp3'\n",
    encoding="utf-8",
)
combined = AUDIO / "scene4_combined.mp3"
subprocess.run([
    "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
    "-i", str(concat_list), "-c", "copy", str(combined),
], check=True)

# Scene 8: concise outro (~16 s), no invented deployment claim.
outro = (
    "With zero costly hardware, sub-fifty paisa labels, and existing packaging lines, "
    "SAFE CAP PLUS is ready for hospitals, pharmacies and public health centres across India. "
    "Built for CIIA 6."
)
gTTS(text=outro, lang="en", slow=False).save(str(AUDIO / "scene8_short.mp3"))

for name in ["scene4_combined.mp3", "scene8_short.mp3"]:
    dur = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(AUDIO / name)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    print(name, dur, "seconds")
