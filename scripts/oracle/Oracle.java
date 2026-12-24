import java.io.*;
import java.lang.reflect.*;
import java.util.*;

/**
 * Drives the ORIGINAL Liquid-Foot editor's record classes as a behavioural oracle.
 * Contains no FAMC code: it loads the classes from a JAR you supply on the classpath and
 * reports what they do. No GUI and no MIDI device is ever opened. See scripts/oracle/README.md.
 *
 * stdin, one command per line:
 *   G <Class> <sysex-hex>                      -> {"getter": value | [values...]}
 *   S <Class> <sysex-hex> <Setter> [args...]   -> resulting SetToSysex() as hex
 */
public class Oracle {
    static byte[] unhex(String s) {
        byte[] b = new byte[s.length() / 2];
        for (int i = 0; i < b.length; i++) b[i] = (byte) Integer.parseInt(s.substring(2 * i, 2 * i + 2), 16);
        return b;
    }

    static String hex(byte[] b) {
        StringBuilder sb = new StringBuilder();
        for (byte x : b) sb.append(String.format("%02x", x & 0xff));
        return sb.toString();
    }

    static String json(Object v) {
        if (v == null) return "null";
        if (v instanceof Boolean || v instanceof Number) return v.toString();
        if (v instanceof java.awt.Color) {
            java.awt.Color c = (java.awt.Color) v;
            return "\"" + c.getRed() + "," + c.getGreen() + "," + c.getBlue() + "\"";
        }
        if (v instanceof short[]) return Arrays.toString((short[]) v);
        StringBuilder sb = new StringBuilder("\"");
        for (char c : v.toString().toCharArray())
            sb.append(c < 32 || c > 126 || c == '"' || c == '\\' ? String.format("\\u%04x", (int) c) : "" + c);
        return sb.append('"').toString();
    }

    static Object call(Method m, Object o, Object... a) {
        try { return m.invoke(o, a); } catch (Exception e) { return null; }
    }

    static Object load(Class<?> k, String hexs) throws Exception {
        Object o = k.getConstructor().newInstance();
        k.getMethod("SetFromSysex", byte[].class).invoke(o, (Object) unhex(hexs));
        return o;
    }

    static String getters(Class<?> k, Object o) {
        TreeMap<String, String> out = new TreeMap<>();
        for (Method m : k.getDeclaredMethods()) {
            if (!Modifier.isPublic(m.getModifiers()) || m.getReturnType() == void.class) continue;
            if (!m.getName().startsWith("Get") && !m.getName().startsWith("is")) continue;
            Class<?>[] p = m.getParameterTypes();
            if (p.length == 0) out.put(m.getName(), json(call(m, o)));
            else if (p.length == 1 && p[0] == int.class) {
                StringJoiner j = new StringJoiner(",", "[", "]");
                for (int i = 0; i < 64; i++) j.add(json(call(m, o, i)));
                out.put(m.getName(), j.toString());
            } else if (p.length == 2 && p[0] == int.class && p[1] == int.class) {
                StringJoiner j = new StringJoiner(",", "[", "]");
                for (int a = 0; a < 2; a++) {
                    StringJoiner q = new StringJoiner(",", "[", "]");
                    for (int i = 0; i < 20; i++) q.add(json(call(m, o, a, i)));
                    j.add(q.toString());
                }
                out.put(m.getName(), j.toString());
            }
        }
        StringJoiner j = new StringJoiner(",", "{", "}");
        out.forEach((n, v) -> j.add("\"" + n + "\":" + v));
        return j.toString();
    }

    static void set(Class<?> k, Object o, String name, String[] a) throws Exception {
        for (Method m : k.getDeclaredMethods()) {
            Class<?>[] p = m.getParameterTypes();
            if (!m.getName().equals(name) || p.length != a.length) continue;
            Object[] v = new Object[p.length];
            for (int i = 0; i < p.length; i++) {
                if (p[i] == int.class) v[i] = Integer.parseInt(a[i]);
                else if (p[i] == short.class) v[i] = Short.parseShort(a[i]);
                else if (p[i] == boolean.class) v[i] = a[i].equals("1") || a[i].equals("true");
                else if (p[i] == String.class) v[i] = a[i].replace('_', ' ');
                else throw new IllegalArgumentException("unsupported arg type " + p[i]);
            }
            m.invoke(o, v);
            return;
        }
        throw new NoSuchMethodException(name + "/" + a.length);
    }

    public static void main(String[] argv) throws Exception {
        PrintStream out = System.out;
        System.setOut(System.err); // the original classes print debug noise
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        for (String line; (line = in.readLine()) != null; ) {
            String[] t = line.trim().split(" ");
            if (t.length < 3) continue;
            Class<?> k = Class.forName("liquidfoot." + t[1]);
            Object o = load(k, t[2]);
            if (t[0].equals("G")) out.println(getters(k, o));
            else {
                String r;
                try {
                    set(k, o, t[3], Arrays.copyOfRange(t, 4, t.length));
                    r = hex((byte[]) k.getMethod("SetToSysex").invoke(o));
                } catch (Exception e) { r = "!" + (e.getCause() != null ? e.getCause() : e); }
                out.println(r);
            }
        }
    }
}
