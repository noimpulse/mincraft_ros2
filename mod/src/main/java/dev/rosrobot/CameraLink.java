package dev.rosrobot;

import com.google.gson.JsonObject;
import java.io.ByteArrayOutputStream;
import java.util.*;
import net.fabricmc.fabric.api.networking.v1.*;
import net.minecraft.server.network.ServerPlayerEntity;
import net.minecraft.util.Identifier;

/** Only the server-selected operator can supply pixels. Bound both packet and frame sizes. */
final class CameraLink {
    static final Identifier REQUEST=new Identifier("rosrobot","expose");
    static final Identifier PART=new Identifier("rosrobot","pixels");
    static final int CHUNK=28000, LIMIT=8*1024*1024;
    private static UUID sender,robot;
    private static long receiving=-1,lastImage=-100;
    private static final ByteArrayOutputStream bytes=new ByteArrayOutputStream();
    private static String pixels;
    private static boolean png;
    private static double fov;

    static void reset(){
        sender=robot=null;receiving=-1;lastImage=-100;pixels=null;bytes.reset();
    }
    static void register(){
        ServerPlayNetworking.registerGlobalReceiver(PART,(server,player,handler,buf,reply)->{
            UUID id=buf.readUuid();
            long tick=buf.readLong();
            int offset=buf.readInt();
            double angle=buf.readDouble();
            boolean dataFormat=buf.readBoolean();
            boolean end=buf.readBoolean();
            byte[] data=buf.readByteArray(CHUNK);
            server.execute(()->{
                if(!player.getUuid().equals(sender) || !id.equals(robot) || tick<=lastImage ||
                    tick>RosRobotMod.ticks || RosRobotMod.ticks-tick>20 || !(angle>1 && angle<179))return;
                if(offset==0){bytes.reset();receiving=tick;}
                if(tick!=receiving || offset!=bytes.size() || offset+data.length>LIMIT)return;
                bytes.writeBytes(data);
                if(end){
                    png=dataFormat;
                    pixels=Base64.getEncoder().encodeToString(bytes.toByteArray());
                    lastImage=tick;fov=angle;receiving=-1;
                }
            });
        });
    }
}
