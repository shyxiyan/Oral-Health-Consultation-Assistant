"""Download and check the two public BGE artifacts before activating them."""
import hashlib
from pathlib import Path
import requests

ROOT = Path(__file__).parent / "models"
REVISION = "75c43b069aac4d136ba6bc1122f995fedcfd2781"
FILES = {
    "onnx/model_quantized.onnx": "15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc",
    "tokenizer.json": "cdb3043fc938fc918c06e66cf704c2ba58f88747",
}


def valid(data, expected):
    if len(expected) == 40:
        header = f"blob {len(data)}\0".encode()
        return hashlib.sha1(header + data).hexdigest() == expected
    return hashlib.sha256(data).hexdigest() == expected


def download():
    ROOT.mkdir(exist_ok=True)
    for name, digest in FILES.items():
        target = ROOT / Path(name).name
        if target.exists() and valid(target.read_bytes(), digest):
            continue
        for host, revision in [("hf-mirror.com", REVISION), ("modelscope.cn/models", "master"),
                               ("huggingface.co", REVISION)]:
            url = f"https://{host}/Xenova/bge-small-zh-v1.5/resolve/{revision}/{name}"
            try:
                response = requests.get(url, timeout=(12, 60))
                response.raise_for_status()
                if not valid(response.content, digest):
                    continue
                tmp = target.with_suffix(".part")
                tmp.write_bytes(response.content)
                tmp.replace(target)
                print("Verified", target.name, len(response.content))
                break
            except requests.RequestException as exc:
                print(host, type(exc).__name__)
        else:
            raise RuntimeError(f"Could not verify {name}")


if __name__ == "__main__":
    download()
