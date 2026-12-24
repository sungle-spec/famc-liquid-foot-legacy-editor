package javax.sound.midi;

import java.util.List;
import java.util.function.Consumer;

/**
 * Stand-in for Java's own MidiSystem (via --patch-module), so the original editor can only ever
 * see one simulated device. It cannot reach a real MIDI port.
 */
public class MidiSystem {
    public static volatile Consumer<byte[]> onSend = b -> { };
    public static volatile Receiver toApp;

    private static final MidiDevice.Info INFO =
        new MidiDevice.Info("Simulated Pedal", "none", "none", "0") { };

    private static final MidiDevice DEVICE = new MidiDevice() {
        private boolean open;
        public Info getDeviceInfo() { return INFO; }
        public void open() { open = true; }
        public void close() { open = false; }
        public boolean isOpen() { return open; }
        public long getMicrosecondPosition() { return -1; }
        public int getMaxReceivers() { return -1; }
        public int getMaxTransmitters() { return -1; }
        public Receiver getReceiver() {
            return new Receiver() {
                public void send(MidiMessage m, long t) { onSend.accept(m.getMessage()); }
                public void close() { }
            };
        }
        public List<Receiver> getReceivers() { return List.of(); }
        public Transmitter getTransmitter() {
            return new Transmitter() {
                public void setReceiver(Receiver r) { toApp = r; }
                public Receiver getReceiver() { return toApp; }
                public void close() { }
            };
        }
        public List<Transmitter> getTransmitters() { return List.of(); }
    };

    public static MidiDevice.Info[] getMidiDeviceInfo() { return new MidiDevice.Info[] {INFO}; }
    public static MidiDevice getMidiDevice(MidiDevice.Info i) { return DEVICE; }
}
