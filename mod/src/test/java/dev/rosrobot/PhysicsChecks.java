package dev.rosrobot;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Locale;

/** Standalone quantitative regression suite; also called by JUnit. No Minecraft runtime needed. */
public final class PhysicsChecks {
    private static int checks;
    private static final boolean[] CONTACT={true,true,true,true};
    private static final double[] DRIVE={8,8,8,8};
    public record Measurement(double earlyDistance,double distance,double encoderDistance,double speed,
                              double stoppingDistance,double stoppingTime) {}

    private static Surface[] all(Surface surface) { return new Surface[]{surface,surface,surface,surface}; }
    private static void check(boolean ok,String message) {
        if(!ok) throw new AssertionError(message);
        checks++;
    }
    public static Measurement measure(Surface surface) {
        DriveDynamics model=new DriveDynamics();double distance=0,early=0;
        for(int i=0;i<80;i++) {
            model.step(DRIVE,CONTACT,all(surface));distance+=model.forward*Drive.DT;
            if(i==7) early=distance;
        }
        double encoded=model.position[0]*Drive.RADIUS,speed=model.forward,stopping=0;
        int frames=0;
        for(;frames<400;frames++) {
            model.step(new double[4],CONTACT,all(surface));stopping+=Math.abs(model.forward)*Drive.DT;
            if(Math.abs(model.forward)<.02 && Math.abs(model.velocity[0])<.15) break;
        }
        return new Measurement(early,distance,encoded,speed,stopping,frames*Drive.DT);
    }

    public static void main(String[] args) throws Exception {
        checks=0;
        Measurement firm=measure(Surface.FIRM),mud=measure(Surface.MUD),ice=measure(Surface.ICE);
        check(mud.earlyDistance()<firm.earlyDistance()*.65,"Mud must reduce launch traction");
        check(ice.earlyDistance()<firm.earlyDistance()*.35,"Ice must strongly reduce launch traction");
        check(ice.stoppingDistance()>firm.stoppingDistance()*1.8,"Ice must increase braking distance");
        check(ice.encoderDistance()>ice.distance()*1.15,"Wheel slip must create encoder/ground-truth error");
        check(Math.abs(firm.encoderDistance()-firm.distance())<.15,"Firm surface should have small creep");
        check(Math.abs(firm.speed()-1.6)<.1,"Encoder servo should reach requested cruise speed");
        check(firm.stoppingDistance()>.1 && firm.stoppingTime()>.2,"Braking must not be instantaneous");

        DriveDynamics rest=new DriveDynamics();
        for(int i=0;i<500;i++)rest.step(new double[4],CONTACT,all(Surface.FIRM));
        check(rest.forward==0 && rest.angular==0,"No spontaneous motion at rest");

        DriveDynamics accelerated=new DriveDynamics();double previous=0;
        for(int i=0;i<80;i++) {
            accelerated.step(DRIVE,CONTACT,all(Surface.FIRM));
            check((accelerated.forward-previous)/Drive.DT<=Surface.FIRM.friction()*DriveDynamics.GRAVITY+.05,
                "Acceleration must obey the tyre friction limit");
            previous=accelerated.forward;
        }
        double before=accelerated.forward;
        accelerated.step(new double[]{-8,-8,-8,-8},CONTACT,all(Surface.FIRM));
        check(accelerated.forward>0 && accelerated.forward<before+.05,"Reversal must preserve chassis inertia");

        DriveDynamics air=new DriveDynamics();
        for(int i=0;i<80;i++)air.step(DRIVE,new boolean[4],all(Surface.FIRM));
        check(air.forward==0 && air.lateral==0 && air.angular==0,"Airborne wheels cannot propel chassis");
        check(air.position[0]>10,"Airborne encoder must still count shaft rotation");

        DriveDynamics pivot=new DriveDynamics();double heading=0;
        for(int i=0;i<120;i++) {
            pivot.step(new double[]{-4,4,-4,4},CONTACT,all(Surface.FIRM));heading+=pivot.angular*Drive.DT;
        }
        check(heading>2 && Math.abs(pivot.forward)<.02,"Differential drive must turn against lateral tyre scrub");

        DriveDynamics split=new DriveDynamics();double splitHeading=0;
        Surface[] splitSurface={Surface.ICE,Surface.FIRM,Surface.ICE,Surface.FIRM};
        for(int i=0;i<30;i++) { split.step(DRIVE,CONTACT,splitSurface);splitHeading+=split.angular*Drive.DT; }
        check(Math.abs(splitHeading)>.05,"Unequal wheel contact must influence heading");

        DriveDynamics wall=new DriveDynamics();
        for(int i=0;i<60;i++) { wall.step(DRIVE,CONTACT,all(Surface.ICE));wall.collide(0,0); }
        check(wall.forward==0 && wall.position[0]>1,"Wall collision must stop chassis, not erase encoder rotation");
        check(Surface.FIRM.wet().friction()<Surface.FIRM.friction(),"Rain reduces adhesion");

        DriveDynamics uphill=new DriveDynamics(), coast=new DriveDynamics();
        double grade=Math.atan(.25), climb=0;
        for(int i=0;i<100;i++){
            uphill.step(DRIVE,CONTACT,all(Surface.FIRM),grade,0);
            coast.step(new double[4],CONTACT,all(Surface.FIRM),grade,0);
            climb+=uphill.forward*Drive.DT*Math.sin(grade);
        }
        check(climb>1,"Motors must be able to climb the training ramp");
        check(coast.forward<0,"Shorted motors alone cannot park on the ramp");

        DriveDynamics stress=new DriveDynamics();
        for(int i=0;i<4000;i++) {
            double value=(i/70)%2==0?20:-20;
            stress.step(new double[]{value,-value,value,-value},CONTACT,all(i%2==0?Surface.MUD:Surface.ICE));
            check(Double.isFinite(stress.forward+stress.lateral+stress.angular+Arrays.stream(stress.velocity).sum()),
                "Long mixed-surface reversal test must remain finite");
        }
        System.out.printf(Locale.ROOT,"PASS %d physical invariants and stress steps%n",checks);
        System.out.println("surface,launch_0.4s_m,distance_4s_m,encoder_4s_m,speed_m_s,braking_m,braking_s");
        for(var item:new Object[][]{{"firm",firm},{"mud",mud},{"ice",ice}}) {
            var m=(Measurement)item[1];
            System.out.printf(Locale.ROOT,"%s,%.4f,%.4f,%.4f,%.4f,%.4f,%.3f%n",item[0],m.earlyDistance(),
                m.distance(),m.encoderDistance(),m.speed(),m.stoppingDistance(),m.stoppingTime());
        }
        if(args.length==1) writeTrace(Path.of(args[0]));
    }

    private static void writeTrace(Path output) throws Exception {
        StringBuilder csv=new StringBuilder("surface,time_s,body_speed_m_s,wheel_speed_rad_s,body_distance_m,encoder_distance_m\n");
        Surface[] surfaces={Surface.FIRM,Surface.MUD,Surface.ICE};String[] names={"firm","mud","ice"};
        for(int index=0;index<surfaces.length;index++) {
            DriveDynamics model=new DriveDynamics();double distance=0;
            for(int frame=0;frame<220;frame++) {
                model.step(frame<100?DRIVE:new double[4],CONTACT,all(surfaces[index]));
                distance+=model.forward*Drive.DT;
                csv.append(String.format(Locale.ROOT,"%s,%.3f,%.6f,%.6f,%.6f,%.6f%n",names[index],
                    (frame+1)*Drive.DT,model.forward,model.velocity[0],distance,model.position[0]*Drive.RADIUS));
            }
        }
        Files.createDirectories(output.toAbsolutePath().getParent());Files.writeString(output,csv);
    }
}
