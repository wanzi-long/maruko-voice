"""recorder.py — 麦克风采集：音频块入队 + 实时音量（驱动呼吸灯）"""
import queue
import numpy as np
import sounddevice as sd


class MicRecorder:
    def __init__(self, sample_rate: int = 16000, blocksize: int = 1600):
        self.sample_rate = sample_rate
        self.blocksize = blocksize
        self.device = None                    # None = 系统默认输入设备
        self.q: "queue.Queue[np.ndarray]" = queue.Queue()
        self.level = 0.0
        self._peak = 0.01                     # 滚动峰值（自适应增益）
        self._stream = None

    def _callback(self, indata, frames, time_info, status):
        mono = indata[:, 0].astype(np.float32)
        self.q.put(mono.copy())
        rms = float(np.sqrt(np.mean(mono * mono))) if mono.size else 0.0
        self.level = 0.6 * self.level + 0.4 * rms
        # 滚动峰值：快速跟踪说话音量、缓慢回落（自适应增益的分母）
        self._peak = max(rms, self._peak * 0.985)

    @property
    def norm_level(self) -> float:
        """自适应增益后的归一化音量 0~1：麦克风音量再小也能驱动动画。"""
        return max(0.0, min(1.0, self.level / max(self._peak, 0.015)))

    def start(self):
        with self.q.mutex:                    # 清空上一轮残留
            self.q.queue.clear()
        self.level = 0.0
        self._peak = 0.01
        self._stream = sd.InputStream(
            samplerate=self.sample_rate, channels=1, dtype="float32",
            blocksize=self.blocksize, callback=self._callback,
            device=self.device,
        )
        self._stream.start()

    def stop(self):
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            finally:
                self._stream = None

    def drain(self) -> list:
        chunks = []
        while True:
            try:
                chunks.append(self.q.get_nowait())
            except queue.Empty:
                break
        return chunks


def list_input_devices() -> list:
    """返回 [(index, name), ...] 可用输入设备。"""
    devices = []
    for i, d in enumerate(sd.query_devices()):
        if d.get("max_input_channels", 0) > 0:
            devices.append((i, d["name"]))
    return devices
