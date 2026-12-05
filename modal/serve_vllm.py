"""Serve an open tool-calling model with vLLM on Modal (OpenAI-compatible API).

Usage:
  MODEL_KEY=qwen3-8b modal deploy modal/serve_vllm.py
Adapted from https://modal.com/docs/examples/vllm_inference
"""
import os
import modal

MODELS = {
    # key: (hf repo, gpu, extra vllm args)
    "qwen3-8b": ("Qwen/Qwen3-8B", "L40S", ["--reasoning-parser", "qwen3"]),
    "qwen25-7b": ("Qwen/Qwen2.5-7B-Instruct", "L40S", []),
    "qwen3-32b": ("Qwen/Qwen3-32B-FP8", "H100", ["--reasoning-parser", "qwen3"]),
}
MODEL_KEY = os.environ.get("MODEL_KEY", "qwen3-8b")
MODEL_NAME, GPU, EXTRA = MODELS[MODEL_KEY]
VLLM_PORT = 8000
MINUTES = 60

vllm_image = (
    modal.Image.from_registry("nvidia/cuda:12.9.0-devel-ubuntu22.04", add_python="3.12")
    .entrypoint([])
    .uv_pip_install("vllm==0.21.0", "transformers==5.8.1")
    .env({"HF_XET_HIGH_PERFORMANCE": "1", "MODEL_KEY": MODEL_KEY})
)
hf_cache_vol = modal.Volume.from_name("huggingface-cache", create_if_missing=True)
vllm_cache_vol = modal.Volume.from_name("vllm-cache", create_if_missing=True)

app = modal.App(f"commitment-evals-{MODEL_KEY}")


@app.server(
    image=vllm_image,
    gpu=f"{GPU}:1",
    scaledown_window=5 * MINUTES,
    startup_timeout=20 * MINUTES,
    volumes={"/root/.cache/huggingface": hf_cache_vol, "/root/.cache/vllm": vllm_cache_vol},
    port=VLLM_PORT,
    target_concurrency=32,
    unauthenticated=True,
)
class Server:
    @modal.enter()
    def start(self):
        import subprocess
        cmd = [
            "vllm", "serve", MODEL_NAME,
            "--served-model-name", MODEL_KEY,
            "--host", "0.0.0.0", "--port", str(VLLM_PORT),
            "--max-model-len", "32768",
            "--enforce-eager",
            "--enable-auto-tool-choice", "--tool-call-parser", "hermes",
        ] + EXTRA
        print(*cmd)
        self.process = subprocess.Popen(cmd)

    @modal.exit()
    def stop(self):
        self.process.terminate()
