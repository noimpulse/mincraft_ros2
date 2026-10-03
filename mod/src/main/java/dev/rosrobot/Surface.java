package dev.rosrobot;

/** Approximate rubber/surface coefficients, not measured material certification. */
public record Surface(double friction, double rollingResistance) {
    public static final Surface FIRM = new Surface(.85, .015);
    public static final Surface WOOD = new Surface(.78, .020);
    public static final Surface SOIL = new Surface(.64, .055);
    public static final Surface GRASS = new Surface(.58, .050);
    public static final Surface GRAVEL = new Surface(.50, .075);
    public static final Surface SAND = new Surface(.42, .100);
    public static final Surface MUD = new Surface(.28, .130);
    public static final Surface SNOW = new Surface(.25, .065);
    public static final Surface ICE = new Surface(.07, .004);
    public static final Surface BLUE_ICE = new Surface(.045, .003);
    public Surface {
        if(!Double.isFinite(friction) || !Double.isFinite(rollingResistance)
            || friction<0 || rollingResistance<0) throw new IllegalArgumentException("Surface coefficients");
    }
    public Surface wet() { return new Surface(friction*.72, rollingResistance*1.15); }
}
