package dev.rosrobot;

/** Units: metres, radians, seconds. One Minecraft block is one metre. */
public final class Drive {
    public static final double RADIUS = 0.20, TRACK = 0.84, DT = 0.05, MAX_SPEED = 20;
    public static final int ENCODER_CPR = 1024;
    private Drive() {}
    public static double clamp(double x) {
        if (!Double.isFinite(x)) throw new IllegalArgumentException("Non-finite speed");
        return Math.max(-MAX_SPEED, Math.min(MAX_SPEED, x));
    }
}
