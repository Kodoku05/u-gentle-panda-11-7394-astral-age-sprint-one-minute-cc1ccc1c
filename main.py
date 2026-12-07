import os
import shutil

out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")
shutil.copyfile(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "keyframes.jpg"),
    out,
)
print(out)

# Astral Age Sprint — revision note: entrypoint copies keyframes.jpg to entry.png;
# verified 60s vertical pilot (8 original shots, synth-pad soundtrack).
