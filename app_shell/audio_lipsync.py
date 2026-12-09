import time
import wave
import numpy as np
from kivy.clock import Clock
from characters.actor_rig import VOICE_PROFILES

try:
    import sounddevice as sd
except Exception:
    sd = None

try:
    from scipy.io.wavfile import write as scipy_wav_write
except Exception:
    scipy_wav_write = None


def write_wav_safe(filepath, sample_rate, samples_int16):
    if scipy_wav_write is not None:
        scipy_wav_write(filepath, sample_rate, samples_int16)
        return
    with wave.open(filepath, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sample_rate))
        wf.writeframes(samples_int16.tobytes())


class VoiceAndLipSyncEngine:
    """Handles microphone recording, clear live lip-sync mouth movement, and voice pitch changing."""

    def __init__(self, studio):
        self.studio = studio
        self.stream = None
        self.rec_tick_count = 0

    def audio_callback(self, indata, frames, time_info, status):
        if self.studio.is_recording:
            self.studio.audio_chunks.append(indata.copy())
            self.studio.current_volume = float(np.linalg.norm(indata) / np.sqrt(max(1, len(indata))))

    def start_hold_mic(self, actor):
        st = self.studio
        if st.is_recording:
            return
        st.is_recording = True
        st._rec_start_clock = max(0.0, time.time() - st._scene_start_clock)
        st.audio_chunks = []
        st.current_volume = 0.02
        self.rec_tick_count = 0
        actor.is_speaking = True
        actor.refresh_face()
        actor.layout_parts()
        self.stream = None
        if sd is not None:
            try:
                dev_info = sd.query_devices(kind='input')
                st.sample_rate = int(dev_info.get('default_samplerate', 44100))
                self.stream = sd.InputStream(samplerate=st.sample_rate, channels=1, callback=self.audio_callback)
                self.stream.start()
            except Exception as e:
                print("Mic fallback:", e)
                self.stream = None
        Clock.schedule_interval(self.live_record_tick, 0.07)

    def stop_hold_mic(self, actor):
        st = self.studio
        if not st.is_recording:
            return
        st.is_recording = False
        rec_end = max(st._rec_start_clock + 0.3, time.time() - st._scene_start_clock)
        st.dialogue_timeline.append({
            "char_id": actor.char_id,
            "start": round(st._rec_start_clock, 2),
            "end": round(rec_end, 2),
        })
        Clock.unschedule(self.live_record_tick)
        if self.stream:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception:
                pass
            self.stream = None
        actor.is_speaking = False
        st.current_volume = 0.0
        actor.refresh_face()
        actor.layout_parts()
        self.process_audio()

    def live_record_tick(self, dt):
        st = self.studio
        if not st.is_recording:
            return
        self.rec_tick_count += 1
        # Clear syllable-like lip-sync alternation with voice threshold
        speaking = (st.current_volume > 0.008) and ((self.rec_tick_count % 3) != 0)
        target_actor = st.active_actor or (st.actors[0] if st.actors else None)
        if target_actor:
            target_actor.is_speaking = speaking
            target_actor.refresh_face()

    def process_audio(self):
        st = self.studio
        if not st.audio_chunks:
            return
        audio = np.concatenate(st.audio_chunks, axis=0).astype(np.float32)
        vname, pitch_factor = VOICE_PROFILES[st.active_actor.voice_idx] if st.active_actor else ("Ladka", 1.0)

        if abs(pitch_factor - 1.0) > 0.01:
            old_len = len(audio)
            new_len = max(1, int(old_len / pitch_factor))
            src_x = np.arange(old_len, dtype=np.float32)
            dst_x = np.linspace(0, old_len - 1, new_len, dtype=np.float32)
            shifted = np.interp(dst_x, src_x, audio.flatten())
            audio = np.interp(np.linspace(0, new_len - 1, old_len, dtype=np.float32),
                              np.arange(new_len, dtype=np.float32), shifted).reshape(-1, 1)

        flat = audio.flatten()
        if vname in ("Dada", "Dadi"):
            t = np.arange(len(flat), dtype=np.float32) / float(max(1, st.sample_rate))
            flat = flat * (0.88 + 0.12 * np.sin(2.0 * np.pi * 5.5 * t))
        elif vname in ("Bacha", "Bachi", "Ladki", "Aunty"):
            flat = np.tanh(flat * 1.15) * 0.92

        out_wav = "temp_voice.wav"
        write_wav_safe(out_wav, st.sample_rate, np.int16(np.clip(flat, -1.0, 1.0) * 32767))
        st.last_voice_path = out_wav
        
