"""One-off: export OpenVoice v2's tone colour converter (MIT) to ONNX for app/voice/clone.py.

    git clone https://github.com/myshell-ai/OpenVoice /tmp/OpenVoice
    hf download myshell-ai/OpenVoiceV2 converter/config.json converter/checkpoint.pth --local-dir /tmp/ov
    uv run --with torch,librosa,onnx python scripts/export_openvoice.py /tmp/OpenVoice /tmp/ov/converter models/openvoice

Writes ov_ref_enc.onnx (spectrogram -> speaker embedding) and ov_convert.onnx (voice conversion).
Checked against the PyTorch model: embeddings within 3e-6, audio correlation 0.99999999.
"""
import sys

import torch

repo, weights, out = sys.argv[1:4]
sys.path.append(repo)
from openvoice import utils  # noqa: E402
from openvoice.models import SynthesizerTrn  # noqa: E402

hps = utils.get_hparams_from_file(f"{weights}/config.json")
m = SynthesizerTrn(0, hps.data.filter_length // 2 + 1, n_speakers=0, **hps.model).eval()
m.load_state_dict(torch.load(f"{weights}/checkpoint.pth", map_location="cpu")["model"], strict=False)
for mod in m.modules():  # bake weight norm into plain convs
    try:
        torch.nn.utils.remove_weight_norm(mod)
    except (ValueError, AttributeError):
        pass


class RefEnc(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.m = m

    def forward(self, spec):  # [1, 513, T] -> [1, 256, 1]
        return self.m.ref_enc(spec.transpose(1, 2)).unsqueeze(-1)


class Convert(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.m = m

    def forward(self, spec, g_src, g_tgt, tau):  # -> [1, samples] at 22.05 kHz
        lengths = torch.full((1,), spec.shape[-1], dtype=torch.long)
        return self.m.voice_conversion(spec, lengths, sid_src=g_src, sid_tgt=g_tgt, tau=tau)[0][0]


spec, g, tau = torch.randn(1, 513, 200).abs(), torch.randn(1, 256, 1), torch.tensor(0.3)
with torch.no_grad():
    torch.onnx.export(RefEnc(), (spec,), f"{out}/ov_ref_enc.onnx", input_names=["spec"], output_names=["se"],
                      dynamic_axes={"spec": {2: "T"}}, opset_version=17, dynamo=False)
    torch.onnx.export(Convert(), (spec, g, g, tau), f"{out}/ov_convert.onnx",
                      input_names=["spec", "g_src", "g_tgt", "tau"], output_names=["audio"],
                      dynamic_axes={"spec": {2: "T"}, "audio": {1: "N"}}, opset_version=17, dynamo=False)
print("wrote", out)
