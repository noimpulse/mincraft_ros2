package dev.rosrobot;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import net.minecraft.util.math.Box;
import net.minecraft.util.math.Vec3d;

class SensorsTest {
    @Test void oneRawDarknessChannel() {
        assertEquals(0,Reflectance.darkness(0xffffff));
        assertEquals(4095,Reflectance.darkness(0));
        int previous=4095;
        for(int i=0;i<256;i++) {
            int value=Reflectance.darkness(i*0x010101);
            assertTrue(value>=0 && value<=4095 && value<=previous);previous=value;
        }
        assertTrue(Reflectance.darkness(0x00ff00)<Reflectance.darkness(0x0000ff));
    }
    @Test void lidarNearestHitAndOcclusion() {
        var start=new Vec3d(0,.65,0);var end=new Vec3d(16,.65,0);
        var near=new Box(2,0,-.4,3,1.4,.4);var far=new Box(5,0,-.4,6,1.4,.4);
        assertEquals(2.,Lidar.nearest(start,end,null,List.of(far,near)),1e-9);
        assertEquals(1.,Lidar.nearest(start,end,1.,List.of(near)),1e-9);
        assertEquals(2.,Lidar.nearest(start,end,8.,List.of(near)),1e-9);
        assertNull(Lidar.nearest(start,end,null,List.of(new Box(2,0,-.4,3,.4,.4))));
        assertNull(Lidar.nearest(start,end,null,List.of(new Box(17,0,-1,18,2,1))));
    }
    @Test void encoderServoAcceleratesAndBrakes() {
        var drive=new DriveDynamics();boolean[] contact={true,true,true,true};
        drive.step(new double[]{10,10,10,10},contact,new Surface[]{Surface.FIRM,Surface.FIRM,Surface.FIRM,Surface.FIRM});
        assertTrue(drive.velocity[0]>0 && drive.velocity[0]<10);
        for(int i=0;i<300;i++)drive.step(new double[]{10,10,10,10},contact,new Surface[]{Surface.FIRM,Surface.FIRM,Surface.FIRM,Surface.FIRM});
        assertEquals(10,drive.velocity[0],.15);
        for(int i=0;i<100;i++)drive.step(new double[4],contact,new Surface[]{Surface.FIRM,Surface.FIRM,Surface.FIRM,Surface.FIRM});
        assertEquals(0,drive.velocity[0],.05);
    }
}
