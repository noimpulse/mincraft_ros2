package dev.rosrobot;

/** Planar rigid-body dynamics driven by four DC gearmotors and tyre forces. SI units. */
public final class DriveDynamics {
    public static final double MASS=18, YAW_INERTIA=2.5, WHEEL_INERTIA=.045;
    public static final double WHEELBASE=.72, COM_HEIGHT=.28, GRAVITY=9.81;
    public static final double VOLTAGE=12, STALL_TORQUE=8, NO_LOAD_SPEED=22;
    private static final int SUBSTEPS=20;
    private static final double TYRE_STIFFNESS=3500, LATERAL_STIFFNESS=2800;
    public final double[] velocity=new double[4], position=new double[4];
    public final double[] slip=new double[4];
    private final double[] integral=new double[4], controlVoltage=new double[4];
    private final double[] longitudinalDeflection=new double[4], lateralDeflection=new double[4];
    private final long[] measuredCount=new long[4];
    public double forward, lateral, angular;
    private double longitudinalAcceleration, lateralAcceleration;

    public void step(double[] target, boolean[] contacts, Surface[] surfaces) {
        step(target,contacts,surfaces,0,0);
    }

    public void step(double[] target, boolean[] contacts, Surface[] surfaces, double pitch, double roll) {
        for(int i=0;i<4;i++) {
            double desired=Drive.clamp(target[i]);
            long count=Math.round(position[i]*Drive.ENCODER_CPR/(2*Math.PI));
            double measured=(count-measuredCount[i])*(2*Math.PI/Drive.ENCODER_CPR)/Drive.DT;
            measuredCount[i]=count;
            double error=desired-measured;
            // Zero speed shorts the H-bridge: back-EMF braking, never an artificial velocity reset.
            if(Math.abs(desired)<.001) { integral[i]=0;controlVoltage[i]=0;continue; }
            double output=VOLTAGE*desired/NO_LOAD_SPEED+2*error+4*integral[i];
            if(Math.abs(output)<VOLTAGE || Math.signum(error)!=Math.signum(output))
                integral[i]=clamp(integral[i]+error*Drive.DT,-3,3);
            double requested=clamp(VOLTAGE*desired/NO_LOAD_SPEED+2*error+4*integral[i],-VOLTAGE,VOLTAGE);
            controlVoltage[i]+=clamp(requested-controlVoltage[i],-36*Drive.DT,36*Drive.DT);
        }
        double dt=Drive.DT/SUBSTEPS;
        for(int step=0;step<SUBSTEPS;step++) integrate(contacts,surfaces,pitch,roll,dt);
    }

    private void integrate(boolean[] contacts, Surface[] surfaces, double pitch, double roll, double dt) {
        double[] weights=new double[4];double weightSum=0;
        for(int i=0;i<4;i++) if(contacts[i]) {
            double front=i<2?1:-1, left=i%2==0?1:-1;
            // Longitudinal/lateral load transfer; normalize over supported wheels.
            weights[i]=Math.max(.01,.25-front*longitudinalAcceleration*COM_HEIGHT/(2*WHEELBASE*GRAVITY)
                -left*lateralAcceleration*COM_HEIGHT/(2*Drive.TRACK*GRAVITY));
            weightSum+=weights[i];
        }
        double fxTotal=0,fyTotal=0,moment=0;
        double normalTotal=MASS*GRAVITY*Math.cos(pitch)*Math.cos(roll);
        for(int i=0;i<4;i++) {
            double x=i<2?WHEELBASE/2:-WHEELBASE/2, y=i%2==0?Drive.TRACK/2:-Drive.TRACK/2;
            double pointForward=forward-angular*y,pointLateral=lateral+angular*x;
            double fx=0,fy=0,rolling=0;
            slip[i]=velocity[i]*Drive.RADIUS-pointForward;
            if(contacts[i]) {
                Surface material=surfaces[i];
                double normal=normalTotal*weights[i]/weightSum;
                double limit=material.friction()*normal;
                longitudinalDeflection[i]+=slip[i]*dt;
                lateralDeflection[i]+=pointLateral*dt;
                fx=TYRE_STIFFNESS*longitudinalDeflection[i]+35*slip[i];
                fy=-LATERAL_STIFFNESS*lateralDeflection[i]-40*pointLateral;
                double demand=Math.hypot(fx,fy);
                if(demand>limit && demand>0) {
                    fx*=limit/demand;fy*=limit/demand;
                    // Sliding releases excess stored elastic tyre deflection.
                    longitudinalDeflection[i]=fx/TYRE_STIFFNESS;
                    lateralDeflection[i]=-fy/LATERAL_STIFFNESS;
                }
                rolling=-material.rollingResistance()*normal*Math.tanh(pointForward/.03);
            } else longitudinalDeflection[i]=lateralDeflection[i]=0;
            double motor=STALL_TORQUE*(controlVoltage[i]/VOLTAGE-velocity[i]/NO_LOAD_SPEED);
            motor=clamp(motor,-STALL_TORQUE,STALL_TORQUE);
            double bearing=.008*velocity[i]+.015*Math.tanh(velocity[i]/.1);
            velocity[i]+=(motor-fx*Drive.RADIUS-bearing)/WHEEL_INERTIA*dt;
            position[i]+=velocity[i]*dt;
            fxTotal+=fx+rolling;fyTotal+=fy;
            moment+=x*fy-y*(fx+rolling);
        }
        // Drag is dissipative. Gravity acts downhill only while supported.
        fxTotal-=.147*forward*Math.abs(forward);
        fyTotal-=.147*lateral*Math.abs(lateral);
        longitudinalAcceleration=fxTotal/MASS;
        lateralAcceleration=fyTotal/MASS;
        double slopeForward=weightSum>0?-GRAVITY*Math.sin(pitch):0;
        double slopeLateral=weightSum>0?-GRAVITY*Math.sin(roll):0;
        double oldForward=forward;
        forward+=(longitudinalAcceleration+slopeForward+angular*lateral)*dt;
        lateral+=(lateralAcceleration+slopeLateral-angular*oldForward)*dt;
        angular+=(moment-.025*angular)/YAW_INERTIA*dt;
    }

    /** Inelastic wall impulse from the actual Minecraft collision displacement. Wheels keep rotating. */
    public void collide(double actualForward,double actualLateral) {
        forward=actualForward;lateral=actualLateral;
    }

    public void reset() {
        java.util.Arrays.fill(velocity,0);java.util.Arrays.fill(integral,0);
        java.util.Arrays.fill(controlVoltage,0);java.util.Arrays.fill(slip,0);
        java.util.Arrays.fill(longitudinalDeflection,0);java.util.Arrays.fill(lateralDeflection,0);
        for(int i=0;i<4;i++) measuredCount[i]=Math.round(position[i]*Drive.ENCODER_CPR/(2*Math.PI));
        forward=lateral=angular=longitudinalAcceleration=lateralAcceleration=0;
    }

    private static double clamp(double value,double low,double high) { return Math.max(low,Math.min(high,value)); }
}
