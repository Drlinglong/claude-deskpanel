"""Submit a MiniMax H3 first/last-frame loop to the local ComfyUI and wait for the video.

The same image is anchored as the first and the last frame, so the clip ends where it starts
and plays as a seamless loop.

    python run_fl2va.py KEYFRAME.png PROMPT.txt --seed 1 --seconds 10 --out ../public/h3/name.mp4
"""
import argparse, json, shutil, sys, time, urllib.request, uuid
from pathlib import Path

SERVER = 'http://127.0.0.1:8188'
COMFY_OUT = Path('J:/comfyui/output')


def post(path, data, headers):
    req = urllib.request.Request(SERVER + path, data=data, headers=headers)
    return json.load(urllib.request.urlopen(req))


def upload(image: Path) -> str:
    boundary = uuid.uuid4().hex
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{image.name}"\r\n'
            'Content-Type: image/png\r\n\r\n').encode() + image.read_bytes() + \
           f'\r\n--{boundary}\r\nContent-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n--{boundary}--\r\n'.encode()
    return post('/upload/image', body, {'Content-Type': f'multipart/form-data; boundary={boundary}'})['name']


def graph(image, prompt, width, height, length, seed, steps, prefix, open_end=False):
    return {
        '1': {'class_type': 'VAELoader', 'inputs': {'vae_name': 'minimax_h3_video_vae_fp16.safetensors'}},
        '2': {'class_type': 'UNETLoader', 'inputs': {'unet_name': 'minimax_h3_fl2va_pruned_int8_convrot.safetensors', 'weight_dtype': 'default'}},
        '3': {'class_type': 'CLIPLoader', 'inputs': {'clip_name': 'qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors', 'type': 'minimax', 'device': 'default'}},
        '4': {'class_type': 'LoadImage', 'inputs': {'image': image}},
        '5': {'class_type': 'MiniMaxH3ImageToVideo', 'inputs': {
            'clip': ['3', 0], 'vae': ['1', 0], 'prompt': prompt, 'width': width, 'height': height,
            'length': length, 'first_frame': ['4', 0], **({} if open_end else {'last_frame': ['4', 0]})}},
        '6': {'class_type': 'RandomNoise', 'inputs': {'noise_seed': seed}},
        '7': {'class_type': 'KSamplerSelect', 'inputs': {'sampler_name': 'res_multistep'}},
        '8': {'class_type': 'BasicScheduler', 'inputs': {'model': ['2', 0], 'scheduler': 'beta', 'steps': steps, 'denoise': 1.0}},
        '9': {'class_type': 'BasicGuider', 'inputs': {'model': ['2', 0], 'conditioning': ['5', 0]}},
        '10': {'class_type': 'SamplerCustomAdvanced', 'inputs': {
            'noise': ['6', 0], 'guider': ['9', 0], 'sampler': ['7', 0], 'sigmas': ['8', 0], 'latent_image': ['5', 1]}},
        '11': {'class_type': 'VAEDecode', 'inputs': {'samples': ['10', 0], 'vae': ['1', 0]}},
        '12': {'class_type': 'CreateVideo', 'inputs': {'images': ['11', 0], 'fps': 24.0}},
        '13': {'class_type': 'SaveVideo', 'inputs': {'video': ['12', 0], 'filename_prefix': prefix, 'format': 'auto', 'codec': 'auto'}},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('keyframe', type=Path)
    ap.add_argument('prompt', type=Path)
    ap.add_argument('--seed', type=int, default=20261211)
    ap.add_argument('--seconds', type=float, default=10)
    ap.add_argument('--width', type=int, default=864)
    ap.add_argument('--height', type=int, default=480)
    ap.add_argument('--steps', type=int, default=20)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()

    length = 17 * round((a.seconds * 24 - 5) / 17) + 5  # model grid: 17k + 5 frames
    prefix = f'video/turzx/{a.out.stem}'
    g = graph(upload(a.keyframe), a.prompt.read_text(encoding='utf-8').strip(),
              a.width, a.height, length, a.seed, a.steps, prefix)
    pid = post('/prompt', json.dumps({'prompt': g, 'client_id': uuid.uuid4().hex}).encode(),
               {'Content-Type': 'application/json'})['prompt_id']
    print(f'queued {pid}: {length} frames, {a.width}x{a.height}, seed {a.seed}', flush=True)

    t0 = time.time()
    while True:
        time.sleep(10)
        h = json.load(urllib.request.urlopen(f'{SERVER}/history/{pid}')).get(pid)
        if not h:
            continue
        st = h.get('status', {})
        if st.get('status_str') == 'error':
            sys.exit('ComfyUI error: ' + json.dumps(st.get('messages', [])[-1:], ensure_ascii=False)[:2000])
        if st.get('completed'):
            break
    for node in h['outputs'].values():
        for key in ('images', 'videos', 'gifs'):
            for f in node.get(key, []):
                src = COMFY_OUT / f.get('subfolder', '') / f['filename']
                a.out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, a.out)
                print(f'done in {time.time() - t0:.0f}s -> {a.out}')
                return
    sys.exit('no output found: ' + json.dumps(h['outputs'])[:1000])


if __name__ == '__main__':
    main()
