import java.io.*;
import java.util.concurrent.*;
import javax.sound.midi.*;
import liquidfoot.MidiFootController;

/**
 * Runs the ORIGINAL editor's MIDI code against a simulated pedal on stdin/stdout.
 *
 *   in:  CALL connect | CALL get <kind> <n> | CALL put <kind> <n> <hex> | CALL select <n>
 *        RX <hex>              bytes arriving from the pedal
 *   out: TX <nanos> <hex>      bytes the editor sent
 *        RET <nanos> <hex|null|!exception>
 */
public class MidiOracle {
    static final PrintStream OUT = System.out;

    static synchronized void say(String kind, String v) { OUT.println(kind + " " + System.nanoTime() + " " + v); OUT.flush(); }

    static String hex(byte[] b) {
        if (b == null) return "null";
        StringBuilder s = new StringBuilder();
        for (byte x : b) s.append(String.format("%02x", x & 0xff));
        return s.toString();
    }

    static byte[] unhex(String s) {
        byte[] b = new byte[s.length() / 2];
        for (int i = 0; i < b.length; i++) b[i] = (byte) Integer.parseInt(s.substring(2 * i, 2 * i + 2), 16);
        return b;
    }

    static byte[] get(MidiFootController c, String kind, int n) {
        switch (kind) {  // 2 = GET_FROM_DEVICE: hand back exactly what arrived
            case "Preset": return c.GetPreset(2, n);
            case "Song": return c.GetSong(2, n);
            case "Setlist": return c.GetSetList(2, n);
            case "IASwitch": return c.GetIASwitch(2, n);
            case "SysexMSG": return c.GetSysexMSG(2, n);
            default: return c.GetConfig(0);
        }
    }

    static void put(MidiFootController c, String kind, int n, byte[] b) throws Exception {
        switch (kind) {  // 0 = SET_TO_MEM_TO_DEVICE: parse, store, re-encode, send
            case "Preset": c.SetPreset(0, n, b); break;
            case "Song": c.SetSong(0, n, b); break;
            case "Setlist": c.SetSetList(0, n, b); break;
            case "IASwitch": c.SetIASwitch(0, n, b); break;
            case "SysexMSG": c.SetSysexMSG(0, n, b); break;
            default: c.SetConfig(0, b);
        }
    }

    public static void main(String[] a) throws Exception {
        System.setOut(System.err);
        MidiSystem.onSend = b -> say("TX", hex(b));
        BlockingQueue<String> calls = new LinkedBlockingQueue<>();
        Thread reader = new Thread(() -> {
            try {
                BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
                for (String l; (l = in.readLine()) != null; ) {
                    if (l.startsWith("RX ")) {
                        byte[] b = unhex(l.substring(3));
                        MidiSystem.toApp.send(new SysexMessage(b, b.length), -1);
                    } else calls.add(l);
                }
            } catch (Exception e) { e.printStackTrace(); }
            calls.add("QUIT");
        });
        reader.setDaemon(true);
        reader.start();
        MidiFootController c = new MidiFootController();
        say("RET", "ready");
        while (true) {
            String[] t = calls.take().split(" ");
            if (t[0].equals("QUIT")) return;
            String r;
            try {
                switch (t[1]) {
                    case "connect": r = hex(c.GetFootControllerConnected()); break;
                    case "get": r = hex(get(c, t[2], Integer.parseInt(t[3]))); break;
                    case "put": put(c, t[2], Integer.parseInt(t[3]), unhex(t[4])); r = "null"; break;
                    default: c.SendMsg(2, Integer.parseInt(t[2])); r = "null";
                }
            } catch (Throwable e) { r = "!" + e.getClass().getSimpleName(); }  // its error pop-ups land here
            say("RET", r);
        }
    }
}
