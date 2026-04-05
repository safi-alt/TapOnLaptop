#!/usr/bin/env python3
"""
TapDetect - Detects taps on your MacBook and says "I love you baby"
Uses the built-in microphone to pick up tap vibrations on the chassis.
"""

import sounddevice as sd
import numpy as np
import subprocess
import time
import sys
import signal
import threading

SAMPLE_RATE = 44100
BLOCK_SIZE = 1024
TAP_THRESHOLD = 0.15
COOLDOWN_SECONDS = 1.5
ENERGY_RATIO_THRESHOLD = 5.0

LOVE_MESSAGE = "I love you baby"

COLORS = {
    "red": "\033[91m",
    "green": "\033[92m",
    "yellow": "\033[93m",
    "magenta": "\033[95m",
    "cyan": "\033[96m",
    "bold": "\033[1m",
    "dim": "\033[2m",
    "reset": "\033[0m",
}

HEART = f"""{COLORS['red']}
    @@@@     @@@@
  @@@@@@@@  @@@@@@@@
 @@@@@@@@@@@@@@@@@@@
  @@@@@@@@@@@@@@@@@
    @@@@@@@@@@@@@
      @@@@@@@@@
        @@@@@
          @
{COLORS['reset']}"""

BANNER = f"""{COLORS['magenta']}{COLORS['bold']}
  ╔══════════════════════════════════════════╗
  ║          TapDetect                       ║
  ║    Tap your MacBook = "I love you baby"  ║
  ╚══════════════════════════════════════════╝
{COLORS['reset']}"""


class TapDetector:
    def __init__(self):
        self.last_tap_time = 0
        self.tap_count = 0
        self.running = True
        self.ambient_level = 0.01
        self.calibration_frames = 0
        self.calibrated = False
        self.speaking = False
        self.peak_history = []

    def speak(self, message):
        """Use macOS text-to-speech."""
        if self.speaking:
            return
        self.speaking = True

        def _speak():
            try:
                subprocess.run(
                    ["say", "-v", "Samantha", "-r", "180", message],
                    capture_output=True,
                    timeout=10,
                )
            except Exception:
                pass
            finally:
                self.speaking = False

        threading.Thread(target=_speak, daemon=True).start()

    def show_tap_detected(self):
        """Display visual feedback when a tap is detected."""
        self.tap_count += 1
        sys.stdout.write(f"\r{COLORS['cyan']}{COLORS['bold']}")
        sys.stdout.write(f"  ♥  TAP #{self.tap_count} detected! ")
        sys.stdout.write(f"Saying: \"{LOVE_MESSAGE}\" ♥  ")
        sys.stdout.write(COLORS['reset'])
        sys.stdout.write("\n")
        sys.stdout.flush()

    def audio_callback(self, indata, frames, time_info, status):
        """Process each audio block from the microphone."""
        if status:
            return

        audio = indata[:, 0]
        peak = np.max(np.abs(audio))
        rms = np.sqrt(np.mean(audio ** 2))

        if not self.calibrated:
            self.calibration_frames += 1
            self.ambient_level = max(self.ambient_level, rms * 2)
            if self.calibration_frames >= 40:
                self.calibrated = True
                self.ambient_level = max(self.ambient_level, 0.005)
                sys.stdout.write(
                    f"\r{COLORS['green']}  ✓ Calibrated! "
                    f"Ambient noise level: {self.ambient_level:.4f}  "
                    f"{COLORS['reset']}\n\n"
                )
                sys.stdout.write(
                    f"  {COLORS['dim']}Listening... "
                    f"tap your MacBook to hear the magic!{COLORS['reset']}\n\n"
                )
                sys.stdout.flush()
            return

        self.peak_history.append(rms)
        if len(self.peak_history) > 10:
            self.peak_history.pop(0)

        avg_recent = np.mean(self.peak_history) if self.peak_history else self.ambient_level
        energy_ratio = rms / max(avg_recent, 0.0001)

        now = time.time()
        is_tap = (
            peak > TAP_THRESHOLD
            and energy_ratio > ENERGY_RATIO_THRESHOLD
            and rms > self.ambient_level * 3
            and (now - self.last_tap_time) > COOLDOWN_SECONDS
        )

        if is_tap:
            self.last_tap_time = now
            self.show_tap_detected()
            self.speak(LOVE_MESSAGE)

        level = int(min(peak * 50, 30))
        bar = "█" * level + "░" * (30 - level)
        color = COLORS['red'] if is_tap else (COLORS['yellow'] if peak > TAP_THRESHOLD * 0.5 else COLORS['green'])
        sys.stdout.write(
            f"\r  {color}▐{bar}▌{COLORS['reset']} "
            f"{COLORS['dim']}peak:{peak:.3f} "
            f"thresh:{TAP_THRESHOLD:.2f}{COLORS['reset']}  "
        )
        sys.stdout.flush()

    def run(self):
        print(BANNER)
        print(HEART)

        print(f"  {COLORS['yellow']}⏳ Calibrating ambient noise... "
              f"stay quiet for a moment...{COLORS['reset']}")

        signal.signal(signal.SIGINT, lambda *_: self.stop())

        try:
            with sd.InputStream(
                samplerate=SAMPLE_RATE,
                blocksize=BLOCK_SIZE,
                channels=1,
                callback=self.audio_callback,
            ):
                while self.running:
                    time.sleep(0.1)
        except sd.PortAudioError as e:
            print(f"\n{COLORS['red']}  ✗ Microphone error: {e}{COLORS['reset']}")
            print(f"  {COLORS['yellow']}Make sure Terminal/Cursor has microphone "
                  f"access in System Settings > Privacy & Security > Microphone{COLORS['reset']}")
            sys.exit(1)
        except Exception as e:
            print(f"\n{COLORS['red']}  ✗ Error: {e}{COLORS['reset']}")
            sys.exit(1)

    def stop(self):
        self.running = False
        print(f"\n\n{COLORS['magenta']}  ♥ Goodbye! {self.tap_count} taps detected. "
              f"Stay lovely! ♥{COLORS['reset']}\n")
        sys.exit(0)


if __name__ == "__main__":
    detector = TapDetector()
    detector.run()
