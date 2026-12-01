import dev.rosrobot.DriveDynamics;
import dev.rosrobot.Surface;
import java.util.Arrays;
import java.util.Locale;
import java.util.Scanner;

/** Advance the same motor model used by RobotEntity by one ROS control period. */
public class SchoolDrive {
    public static void main(String[] args) {
        Scanner input = new Scanner(System.in).useLocale(Locale.ROOT);
        DriveDynamics drive = new DriveDynamics();
        boolean[] contact = {true,true,true,true};
        Surface[] terrain = new Surface[4];
        Arrays.fill(terrain, Surface.FIRM);
        while (input.hasNextDouble()) {
            double left = input.nextDouble();
            double right = input.nextDouble();
            double pitch = input.nextDouble();
            double[] targets = {left,right,left,right};
            for (int tick=0; tick<2; tick++) drive.step(targets,contact,terrain,pitch,0);
            double angle = Arrays.stream(drive.position).average().getAsDouble();
            System.out.println(drive.forward+" "+drive.lateral+" "+drive.angular+" "+angle);
        }
    }
}
