package dev.rosrobot;

/** One reflectance sensor's raw 12-bit darkness reading: white=0, black=4095. */
public final class Reflectance {
    // Optical aperture in the robot frame, on the longitudinal centreline.
    static final float FORWARD = .70f, HEIGHT = .13f;
    private Reflectance() {}
    private static double linear(int channel) {
        double s=channel/255.0;
        return s<=.04045?s/12.92:Math.pow((s+.055)/1.055,2.4);
    }
    public static int darkness(int rgb) {
        double brightness=.2126*linear((rgb>>16)&255)+.7152*linear((rgb>>8)&255)+.0722*linear(rgb&255);
        return (int)Math.round(Math.max(0,Math.min(1,1-brightness))*4095);
    }
}
