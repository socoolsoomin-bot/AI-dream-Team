"""Generate the six MAREON character sheets with the OpenAI Images API.

Usage: python3 generate_sheets.py [--model gpt-image-1] [--only lumen,nautil] [--dry-run]
Existing PNGs are kept; delete one to regenerate it.
"""
import argparse, base64, json, os, subprocess, tempfile
from pathlib import Path

OUT = Path(__file__).resolve().parent / "sheets"
API = "https://api.openai.com/v1/images/"
COMMON = (
    "Create one landscape 3:2 character reference sheet of an ORIGINAL robot design, not based on any "
    "existing franchise. Clean light gray background. Layout: large full-body front view, plus side view, "
    "back view, 3/4 view, vehicle mode view, head close-up, three facial expressions, hand/joint detail, "
    "and a color swatch row. Keep proportions, colors and parts identical in every view. Polished 3D "
    "animation style, rounded deep-sea engineering shapes, matte painted metal, brass rivets, porthole "
    "details, soft studio lighting. No logos, no watermark, no text except the robot's name. "
)
MATCH = " Match the art style and layout of the attached sheet, but draw this different robot."
ROBOTS = {
    "lumen": "Name: LUMEN. Transforms from a small lighthouse ship. Calm leader. Ivory body with amber accents. Lantern-shaped head with one wide glowing amber visor, spiral-striped tower on the back, round lens in the chest, ship-hull shoulder plates, slim and upright build.",
    "nautil": "Name: NAUTIL. Transforms from a nautilus-shaped submarine. Curious scout. Coral and cream. Large spiral shell on the right shoulder, two round porthole eyes, small propellers at the ankles, flexible segmented arms, compact and round build.",
    "clamp": "Name: CLAMP. Transforms from a salvage crane ship. Gruff but kind strongman. Olive green and copper. One oversized three-finger claw on the left arm, cable winch on the waist, low dome head with a horizontal slit visor, very wide shoulders.",
    "floe": "Name: FLOE. Transforms from an icebreaker ship. Brave and cheerful. Mint and white. Wedge-shaped bow forming the chest and knee guards, translucent ice-blue fins on the back, triangular eyes, long powerful legs.",
    "trench": "Name: TRENCH. Transforms from a deep-sea tracked excavator. Quiet engineer. Eggplant purple and lime. Tracks wrapped around the calves, drum-shaped cutter on the forearm, four small dot-shaped eyes, stocky and heavy build.",
}
MAREON = (
    "Name: MAREON. Use the five attached sheets as references. The five robots combine into one giant "
    "guardian: LUMEN forms the head and chest, NAUTIL the right arm with its spiral shell as a shield, "
    "CLAMP the left arm with its giant claw, FLOE the right leg, TRENCH the left leg. Each part keeps its "
    "own color and stays clearly recognizable. New crown-like lighthouse helmet with an amber visor. "
    "Replace the vehicle mode view with an exploded diagram showing how the five parts connect, and add a "
    "size comparison with the five individual robots."
)

def call(model, prompt, refs):
    # The session proxy replaces the placeholder with the saved credential.
    key = os.environ.get("OPENAI_API_KEY", "sk-placeholder")
    cmd = ["curl", "-sS", "-m", "550", "-H", f"Authorization: Bearer {key}"]
    fields = {"model": model, "prompt": prompt, "size": "1536x1024", "quality": "high"}
    with tempfile.TemporaryDirectory() as tmp:
        if refs:
            for k, v in fields.items():
                cmd += ["--form-string", f"{k}={v}"]
            for r in refs:
                cmd += ["-F", f"image[]=@{r};type=image/png"]
            cmd.append(API + "edits")
        else:
            body = Path(tmp) / "body.json"
            body.write_text(json.dumps(fields))
            cmd += ["-H", "Content-Type: application/json", "-d", f"@{body}", API + "generations"]
        res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode:
        raise SystemExit(f"request failed: {res.stderr.strip()}")
    data = json.loads(res.stdout)
    if "error" in data:
        raise SystemExit(f"API error: {data['error'].get('message')}")
    return base64.b64decode(data["data"][0]["b64_json"])

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="gpt-image-1")
    p.add_argument("--only", default="")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    path = {n: OUT / f"{i}_{n}.png" for i, n in enumerate([*ROBOTS, "mareon"], 1)}
    only = set(filter(None, a.only.split(","))) or set(path)
    if only - set(path):
        p.error(f"unknown names: {sorted(only - set(path))}")
    OUT.mkdir(exist_ok=True)
    for name, target in path.items():
        if name not in only or target.exists():
            continue
        if name == "mareon":
            prompt, refs = COMMON + MAREON, [path[n] for n in ROBOTS]
        elif name == "lumen":
            prompt, refs = COMMON + ROBOTS[name], []
        else:
            prompt, refs = COMMON + ROBOTS[name] + MATCH, [path["lumen"]]
        if a.dry_run:
            print(target.name, "refs:", [r.name for r in refs], "prompt chars:", len(prompt))
            continue
        missing = [r.name for r in refs if not r.exists()]
        if missing:
            raise SystemExit(f"{name}: generate {missing} first")
        target.write_bytes(call(a.model, prompt, refs))
        print("saved", target, flush=True)

if __name__ == "__main__":
    main()
