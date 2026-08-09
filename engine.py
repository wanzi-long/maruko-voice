"""engine.py — sherpa-onnx 流式 Paraformer 识别 + CT-Transformer 标点恢复"""
import os
import numpy as np
import sherpa_onnx

SAMPLE_RATE = 16000


class StreamingASR:
    """流式语音识别器。create_stream() 开一路，accept() 持续喂音频，finish() 取最终结果（自动补标点）。"""

    def __init__(self, model_dir: str, punct_model: str = None, num_threads: int = 4):
        self.recognizer = sherpa_onnx.OnlineRecognizer.from_paraformer(
            encoder=os.path.join(model_dir, "encoder.int8.onnx"),
            decoder=os.path.join(model_dir, "decoder.int8.onnx"),
            tokens=os.path.join(model_dir, "tokens.txt"),
            num_threads=num_threads,
            sample_rate=SAMPLE_RATE,
            feature_dim=80,
            enable_endpoint_detection=False,   # 切换模式：手动停止，不做端点截断
            decoding_method="greedy_search",
            provider="cpu",
        )
        self.punct = None
        if punct_model and os.path.exists(punct_model):
            cfg = sherpa_onnx.OfflinePunctuationConfig(
                model=sherpa_onnx.OfflinePunctuationModelConfig(
                    ct_transformer=punct_model,
                    num_threads=2,
                    debug=False,
                    provider="cpu",
                )
            )
            if cfg.validate():
                self.punct = sherpa_onnx.OfflinePunctuation(cfg)

    def create_stream(self):
        return self.recognizer.create_stream()

    def accept(self, stream, samples: np.ndarray):
        """喂入 float32 [-1,1] 的 16kHz 单声道音频块，并推进解码。"""
        stream.accept_waveform(SAMPLE_RATE, samples.astype(np.float32))
        while self.recognizer.is_ready(stream):
            self.recognizer.decode_stream(stream)

    def finish(self, stream) -> str:
        """标记输入结束，flush 剩余音频，返回带标点的最终文本。"""
        stream.input_finished()
        while self.recognizer.is_ready(stream):
            self.recognizer.decode_stream(stream)
        text = self._text_of(self.recognizer.get_result(stream)).strip()
        if text and self.punct:
            try:
                text = self.punct.add_punctuation(text)
            except Exception:
                pass  # 标点失败不影响原文
        return text

    @staticmethod
    def _text_of(result) -> str:
        return result if isinstance(result, str) else getattr(result, "text", str(result))


def _load_wav_float32(path: str) -> np.ndarray:
    import wave
    with wave.open(path, "rb") as w:
        assert w.getframerate() == SAMPLE_RATE and w.getsampwidth() == 2 and w.getnchannels() == 1
        frames = w.readframes(w.getnframes())
    return np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0


if __name__ == "__main__":
    import glob, sys, time
    base = os.path.dirname(os.path.abspath(__file__))
    asr = StreamingASR(os.path.join(base, "model"),
                       os.path.join(base, "model_punct", "model.int8.onnx"))
    print("engine ready (with punctuation)")
    wavs = sys.argv[1:] or sorted(glob.glob(os.path.join(base, "model", "test_wavs", "[0-9]*.wav")))
    for wav in wavs:
        samples = _load_wav_float32(wav)
        stream = asr.create_stream()
        t0 = time.time()
        chunk = SAMPLE_RATE // 10
        for i in range(0, len(samples), chunk):
            asr.accept(stream, samples[i:i + chunk])
        print(f"{os.path.basename(wav)} ({time.time()-t0:.2f}s) → {asr.finish(stream)}")
