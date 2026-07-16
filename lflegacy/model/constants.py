"""Device capability tables and static name lists that don't belong to any one record type.
Transcribed from the manuals (LiquidFoot_PRO_v190.pdf, LiquidFoot_JR_v158b.pdf) and
MidiFootController.java. See docs/LEGACY_PROTOCOL.md."""
from __future__ import annotations

from dataclasses import dataclass

from .config import MODEL_JR, MODEL_PRO


@dataclass(frozen=True)
class DeviceProfile:
    """Pro/Junior differ only in physical control count -- the record layout and counts
    (252 presets, 100 songs, 20 setlists, 64 IA switches, 140 sysex messages) are identical.
    Switching profile in the UI is display-only."""

    name: str
    model_flag: int
    footswitch_count: int
    ia_led_count: int
    expression_pedal_count: int
    has_to_rig_ethernet: bool
    button_modes: tuple[int, ...]  # valid Config.preset_select values on this model


PRO_PROFILE = DeviceProfile(
    name="Pro",
    model_flag=MODEL_PRO,
    footswitch_count=26,
    ia_led_count=25,
    expression_pedal_count=4,
    has_to_rig_ethernet=True,
    button_modes=(6, 12),
)

JR_PROFILE = DeviceProfile(
    name="Junior",
    model_flag=MODEL_JR,
    footswitch_count=9,
    ia_led_count=9,
    expression_pedal_count=2,
    has_to_rig_ethernet=False,
    button_modes=(3, 4, 8),
)


def profile_for_model_flag(flag: int) -> DeviceProfile:
    return JR_PROFILE if flag == MODEL_JR else PRO_PROFILE


# Record counts, for UI range pickers / partial-dump dialogs (same on Pro and Junior).
RECORD_COUNTS = {
    1: 252,  # Preset
    2: 100,  # Song
    3: 64,  # IASwitch
    4: 1,  # Config
    5: 20,  # Setlist
    6: 140,  # SysexMsg
}

# MidiFootController.java GetSyncDevicesEffects(n).
SYNC_DEVICE_NAMES = {
    0: "None",
    1: "Axe-FX",
    2: "Line6 POD xt",
    3: "Liquid-Tracks",
}

SYNC_DEVICE_EFFECTS: dict[int, list[str]] = {
    0: ["NO EFFECTS"],
    1: [
        "Compressor 1", "Compressor 2", "Graphic EQ 1", "Graphic EQ 2", "ParametrEQ 1",
        "ParametrEQ 2", "Amp 1", "Amp 2", "Cabinet 1", "Cabinet 2", "Reverb 1", "Reverb 2",
        "Delay 1", "Delay 2", "Multidelay 1", "Multidelay 2", "Chorus 1", "Chorus 2",
        "Flanger 1", "Flanger 2", "Rotary 1", "Rotary 2", "Phaser 1", "Phaser 2",
        "Wahwah 1", "Wahwah 2", "Formant", "Vol/Pan", "Trem/Pan 1", "Trem/Pan 2", "Pitch",
        "Filter 1", "Filter 2", "Drive 1", "Drive 2", "Enhancer", "Loop", "Mixer 1",
        "Mixer 2", "NoiseGate", "Output", "Controllers", "FeedbackSend", "FeedbackRtrn",
        "Synth 1", "Synth 2", "Vocoder", "Megatap Dly", "Crossover 1", "Crossover 2",
        "Gate/Exp 1", "Gate/Exp 2", "Ring Mod", "Pitch 2", "MultBandCmp1", "MultBandCmp2",
        "Quad Chor 1", "Quad Chor 2", "Resonator 1", "Resonator 2", "GraphicEQ 3",
        "GraphicEQ 4", "Param  EQ 3", "Param  EQ 4", "Filter 3", "Filter 4", "Vol/Pan 2",
        "Vol/Pan 3", "Vol/Pan 4",
    ],
    2: ["Noise Gate", "Stomp Effect", "Compression", "EQ Control", "Delay", "Modulation", "AMP Section"],
    3: ["STOP // PLAY", "MUTE", "TRIGGER LINK"],
}

# Config.java MIDI-device "personality" names that trigger special device-aware handling
# (e.g. Axe-FX gets 14-bit Program Change addressing). See ComboMidiChanEditor.java.
PERSONALITY_NAMES = ("LIQTRKS", "LIQPOD", "AXE-FX", "LINEPOD", "ECLIPSE")

# Expression-pedal per-pedal modes (LiquidFoot_PRO_v190.pdf p66-67).
EXPRESSION_MODES = (
    "Continuous",
    "Latch (Stomp)",
    "Momentary",
    "One-Shot",
    "Broadcast",
    "Trigger IA-Switch",
)

# Global tuner data source options (Config.tuner_data_source).
TUNER_SOURCES = ("Internal", "Liquid-Tracks", "TC G-Force / Axe-FX")

# Expression-pedal override command names, shared by Preset.expression_cmd/Config.expression_cmd
# (both use the same cmd+7 nibble scheme). LiquidFootView.java L2336 jComboBoxPresetExpCmd1.
EXPRESSION_CMD_NAMES = (
    "NONE", "Note Off", "Note On", "Pressure", "Controller Change", "Program Change",
    "0xD-Message", "0xE-Message", "F-(Sysex) Message",
)

# Preset.preset_type_is_ia_switch dropdown. LiquidFootView.java L2387 jComboBoxPresetType.
PRESET_TYPE_NAMES = ("Normal Preset", "ACT like IA Switch")

# Preset.guitar_tuning dropdown (4-bit field; only 5 are named in the JAR, rest are "Tuning N").
# LiquidFootView.java L1475 jComboBoxPresetGuitarTuning.
GUITAR_TUNING_NAMES = ("Standard", "1/2 Step Down", "1 Step Down", "1/2 Step up", "1 step up")
