package dev.rosrobot;

import com.google.gson.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

/** Network thread only sees immutable snapshots; it never accesses a Minecraft world. */
public final class BridgeServer implements AutoCloseable {
    public record Command(UUID robot, double[] wheels, boolean headlights, long received) {}
    public volatile Command command;
    private volatile boolean camera,lossless;
    boolean lossless(){return lossless;}
    boolean connected(){return peer!=null;}
    boolean cameraRequested(){return connected() && camera;}
    public volatile String telemetry;
    private volatile boolean running = true;
    private volatile Socket peer;
    private ServerSocket listener;
    private Thread thread;

    public void start(String host, int port) throws IOException {
        listener = new ServerSocket();
        listener.bind(new InetSocketAddress(host, port));
        thread = new Thread(this::run, "rosrobot-tcp");
        thread.setDaemon(true);
        thread.start();
    }
    private void run() {
        while (running) {
            try (Socket socket = listener.accept()) {
                peer = socket; command = null;
                socket.setSoTimeout(20); socket.setTcpNoDelay(true);
                InputStream in = socket.getInputStream();
                OutputStream out = socket.getOutputStream();
                StringBuilder line = new StringBuilder();
                String last = null;
                while (running) {
                    try {
                        int b = in.read();
                        if (b < 0) break;
                        if (b == '\n') { parse(line.toString()); line.setLength(0); }
                        else if (line.length() < 4096) line.append((char)b);
                        else throw new IOException("Oversized command");
                    } catch (SocketTimeoutException ignored) {}
                    String frame = telemetry;
                    if (frame != null && frame != last) {
                        out.write((frame + "\n").getBytes(StandardCharsets.UTF_8)); out.flush(); last = frame;
                    }
                }
            } catch (IOException ex) {
                if (running) RosRobotMod.LOG.warn("ROS TCP disconnected: {}", ex.toString());
            } finally { command = null; peer = null; }
        }
    }
    private void parse(String line) throws IOException {
        try {
            JsonObject obj = JsonParser.parseString(line).getAsJsonObject();
            if (obj.get("v").getAsInt() != 1 || !obj.get("type").getAsString().equals("wheels"))
                throw new IllegalArgumentException("Protocol version/type");
            UUID id = UUID.fromString(obj.get("robot").getAsString());
            JsonArray a = obj.getAsJsonArray("velocity");
            if (a.size() != 4) throw new IllegalArgumentException("Expected four wheels");
            double[] w = new double[4];
            for (int i = 0; i < 4; i++) w[i] = Drive.clamp(a.get(i).getAsDouble());
            boolean lights = obj.has("headlights") && obj.get("headlights").getAsBoolean();
            if(obj.has("drive_mode") && !obj.get("drive_mode").getAsString().equals("velocity"))
                throw new IllegalArgumentException("Only encoder velocity control is supported");
            lossless=obj.has("lossless") && obj.get("lossless").getAsBoolean();
            camera=obj.has("camera") && obj.get("camera").getAsBoolean();
            command = new Command(id, w, lights, System.nanoTime());
        } catch (RuntimeException ex) { command = null; throw new IOException("Invalid command", ex); }
    }
    @Override public void close() {
        running = false; command = null;
        try { if (listener != null) listener.close(); } catch (IOException ignored) {}
        try { if (peer != null) peer.close(); } catch (IOException ignored) {}
    }
}
