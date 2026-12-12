"""MiniMax H3 in two stages on the local ComfyUI: a cheap 864x480 draft, then a refine of the chosen draft.

    python h3gen.py draft KEYFRAME.png PROMPT.txt --seed 11 --seconds 5 --out drafts/wave-s11.mp4
    python h3gen.py refine PACKAGE_ID --width 1728 --height 960 --out wave-s11-master.mp4

The draft anchors KEYFRAME as first and last frame (add --open-end to anchor only the first) and saves
an H3 latent package (custom node h3_draft_master, see J:\\comfyui-h3-local-workflows). The draft
prints the package id and writes it next to --out as <out>.pkg. The refine upscales that package's
video latent and resamples the last sigmas with the draft's seed, so the motion stays the draft's.
Sampling settings follow the h3-draft-to-master workflows: res_multistep / simple, 20 steps, CFG 1;
refine 8 steps at denoise 0.25.
"""
import argparse, hashlib, json, shutil, sys, time, urllib.request, uuid
from pathlib import Path

SERVER = 'http://127.0.0.1:8188'
COMFY_OUT = Path('J:/comfyui/output')
PACKAGES = COMFY_OUT / 'h3_draft_master'
UNET = 'minimax_h3_fl2va_pruned_int8_convrot.safetensors'
CLIP = 'qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors'
VAE = 'minimax_h3_video_vae_fp16.safetensors'
UPSCALER = 'minimax_h3_latent_upscaler_3d_conv_v1_bf16.safetensors'


def post(path, data, headers):
    req = urllib.request.Request(SERVER + path, data=data, headers=headers)
    return json.load(urllib.request.urlopen(req))


def upload(image: Path) -> str:
    # ComfyUI reads the input file when the job runs, not when it is queued: a shared name such as
    # key-864x480.png lets a later upload replace the image of a job still waiting. Name by content.
    data = image.read_bytes()
    name = f'{image.stem}-{hashlib.sha1(data).hexdigest()[:12]}{image.suffix}'
    boundary = uuid.uuid4().hex
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\n'
            'Content-Type: image/png\r\n\r\n').encode() + data + \
           f'\r\n--{boundary}\r\nContent-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n--{boundary}--\r\n'.encode()
    return post('/upload/image', body, {'Content-Type': f'multipart/form-data; boundary={boundary}'})['name']


def draft_graph(image, prompt, width, height, length, seed, steps, prefix, open_end):
    return {
        '1': {'class_type': 'VAELoader', 'inputs': {'vae_name': VAE}},
        '2': {'class_type': 'UNETLoader', 'inputs': {'unet_name': UNET, 'weight_dtype': 'default'}},
        '3': {'class_type': 'CLIPLoader', 'inputs': {'clip_name': CLIP, 'type': 'minimax', 'device': 'default'}},
        '4': {'class_type': 'LoadImage', 'inputs': {'image': image}},
        '5': {'class_type': 'MiniMaxH3ImageToVideo', 'inputs': {
            'clip': ['3', 0], 'vae': ['1', 0], 'prompt': prompt, 'width': width, 'height': height,
            'length': length, 'first_frame': ['4', 0], **({} if open_end else {'last_frame': ['4', 0]})}},
        '6': {'class_type': 'RandomNoise', 'inputs': {'noise_seed': seed}},
        '7': {'class_type': 'KSamplerSelect', 'inputs': {'sampler_name': 'res_multistep'}},
        '8': {'class_type': 'BasicScheduler', 'inputs': {'model': ['2', 0], 'scheduler': 'simple', 'steps': steps, 'denoise': 1.0}},
        '9': {'class_type': 'BasicGuider', 'inputs': {'model': ['2', 0], 'conditioning': ['5', 0]}},
        '10': {'class_type': 'SamplerCustomAdvanced', 'inputs': {
            'noise': ['6', 0], 'guider': ['9', 0], 'sampler': ['7', 0], 'sigmas': ['8', 0], 'latent_image': ['5', 1]}},
        '11': {'class_type': 'VAEDecode', 'inputs': {'samples': ['10', 1], 'vae': ['1', 0]}},
        '12': {'class_type': 'CreateVideo', 'inputs': {'images': ['11', 0], 'fps': 24.0}},
        '13': {'class_type': 'SaveVideo', 'inputs': {'video': ['12', 0], 'filename_prefix': prefix, 'format': 'auto', 'codec': 'auto'}},
        '14': {'class_type': 'H3SaveDraftPackage', 'inputs': {
            'latent': ['10', 1], 'positive': ['5', 0], 'seed': seed, 'fps': 24.0}},
    }


def refine_graph(package, width, height, steps, denoise, prefix, key=None, prompt=None, length=None, open_end=False):
    g = {
        '1': {'class_type': 'H3LoadDraftPackage', 'inputs': {'package_id': package}},
        '2': {'class_type': 'LatentUpscaleModelLoader', 'inputs': {'model_name': UPSCALER}},
        '3': {'class_type': 'MiniMaxH3LatentUpscaleWithModel', 'inputs': {
            'model': ['2', 0], 'samples': ['1', 0], 'width': width, 'height': height}},
        '4': {'class_type': 'UNETLoader', 'inputs': {'unet_name': UNET, 'weight_dtype': 'default'}},
        '5': {'class_type': 'BasicScheduler', 'inputs': {'model': ['4', 0], 'scheduler': 'simple', 'steps': steps, 'denoise': denoise}},
        '6': {'class_type': 'H3PrepareRefinement', 'inputs': {
            'upscaled': ['3', 0], 'original': ['1', 0], 'positive': ['1', 1], 'seed': ['1', 2], 'sigmas': ['5', 0]}},
        '7': {'class_type': 'BasicGuider', 'inputs': {'model': ['4', 0], 'conditioning': ['6', 1]}},
        '8': {'class_type': 'KSamplerSelect', 'inputs': {'sampler_name': 'res_multistep'}},
        '9': {'class_type': 'SamplerCustomAdvanced', 'inputs': {
            'noise': ['6', 2], 'guider': ['7', 0], 'sampler': ['8', 0], 'sigmas': ['6', 3], 'latent_image': ['6', 0]}},
        '10': {'class_type': 'VAELoader', 'inputs': {'vae_name': VAE}},
        '11': {'class_type': 'VAEDecodeTiled', 'inputs': {
            'samples': ['9', 0], 'vae': ['10', 0], 'tile_size': 768, 'overlap': 128, 'temporal_size': 68, 'temporal_overlap': 16}},
        '12': {'class_type': 'CreateVideo', 'inputs': {'images': ['11', 0], 'fps': ['1', 3]}},
        '13': {'class_type': 'SaveVideo', 'inputs': {'video': ['12', 0], 'filename_prefix': prefix, 'format': 'auto', 'codec': 'auto'}},
    }
    if key:
        # The package's key-frame latents are 864x480; upscaled by interpolation they come out as a
        # blurred grid on the anchored frames. Encode the key image again at the target size instead.
        g['20'] = {'class_type': 'CLIPLoader', 'inputs': {'clip_name': CLIP, 'type': 'minimax', 'device': 'default'}}
        g['21'] = {'class_type': 'LoadImage', 'inputs': {'image': key}}
        g['22'] = {'class_type': 'MiniMaxH3ImageToVideo', 'inputs': {
            'clip': ['20', 0], 'vae': ['10', 0], 'prompt': prompt, 'width': width, 'height': height,
            'length': length, 'first_frame': ['21', 0], **({} if open_end else {'last_frame': ['21', 0]})}}
        g['6']['inputs']['positive'] = ['22', 0]
    return g


def run(graph, prefix, out: Path):
    pid = post('/prompt', json.dumps({'prompt': graph}).encode(), {'Content-Type': 'application/json'})['prompt_id']
    t0 = time.time()
    while True:
        time.sleep(5)
        hist = json.load(urllib.request.urlopen(f'{SERVER}/history/{pid}'))
        if pid in hist:
            status = hist[pid].get('status', {})
            if status.get('status_str') == 'error':
                sys.exit(f'ComfyUI error: {json.dumps(status.get("messages"))[:2000]}')
            break
    found = sorted(COMFY_OUT.glob(prefix + '*.mp4'), key=lambda p: p.stat().st_mtime)
    if not found:
        sys.exit(f'no output for {prefix}')
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(found[-1], out)
    print(f'done in {time.time() - t0:.0f}s -> {out}')
    return t0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    d = sub.add_parser('draft')
    d.add_argument('keyframe', type=Path)
    d.add_argument('prompt', type=Path, help='text file holding the prompt')
    d.add_argument('--seed', type=int, default=20261212)
    d.add_argument('--seconds', type=float, default=5)
    d.add_argument('--width', type=int, default=864)
    d.add_argument('--height', type=int, default=480)
    d.add_argument('--steps', type=int, default=20)
    d.add_argument('--open-end', action='store_true', help='anchor only the first frame')
    d.add_argument('--out', type=Path, required=True)
    r = sub.add_parser('refine')
    r.add_argument('package', help='package id, or a .pkg file written by draft')
    r.add_argument('--width', type=int, default=1728)
    r.add_argument('--height', type=int, default=960)
    r.add_argument('--steps', type=int, default=8)
    r.add_argument('--denoise', type=float, default=0.25)
    r.add_argument('--key', type=Path, help='the key frame image used by the draft; re-encoded at the target size')
    r.add_argument('--prompt', type=Path, help='the draft prompt file (needed with --key)')
    r.add_argument('--open-end', action='store_true')
    r.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    tag = uuid.uuid4().hex[:8]

    if a.cmd == 'draft':
        length = 17 * max(1, round((a.seconds * 24 - 5) / 17)) + 5
        prefix = f'video/h3gen_{tag}'
        start = time.time()
        run(draft_graph(upload(a.keyframe), a.prompt.read_text(encoding='utf-8').strip(), a.width, a.height,
                        length, a.seed, a.steps, prefix, a.open_end), prefix, a.out)
        new = [p for p in PACKAGES.glob('*/manifest.json') if p.stat().st_mtime >= start - 1]
        # several drafts may run at once: match seed, length and size, not just the newest folder
        new = [p for p in new if (lambda m: (m.get('seed'), m.get('frames'), m.get('width'), m.get('height'))
                                  == (a.seed, length, a.width, a.height))(json.loads(p.read_text(encoding='utf-8')))]
        if not new:
            sys.exit('draft saved no package')
        pkg = max(new, key=lambda p: p.stat().st_mtime).parent.name
        a.out.with_suffix('.pkg').write_text(pkg, encoding='utf-8')
        print(f'package {pkg}')
    else:
        pkg = Path(a.package).read_text(encoding='utf-8').strip() if a.package.endswith('.pkg') else a.package
        prefix = f'video/h3gen_{tag}_master'
        extra = {}
        if a.key:
            frames = json.loads((PACKAGES / pkg / 'manifest.json').read_text(encoding='utf-8'))['frames']
            extra = dict(key=upload(a.key), prompt=a.prompt.read_text(encoding='utf-8').strip(),
                         length=frames, open_end=a.open_end)
        run(refine_graph(pkg, a.width, a.height, a.steps, a.denoise, prefix, **extra), prefix, a.out)


if __name__ == '__main__':
    main()
