package dev.rosrobot;

import java.awt.image.BufferedImage;
import java.io.*;
import java.util.UUID;
import java.util.concurrent.*;
import javax.imageio.*;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.networking.v1.PacketByteBufs;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gl.SimpleFramebuffer;
import net.minecraft.client.render.Camera;
import net.minecraft.client.texture.NativeImage;
import net.minecraft.client.util.ScreenshotRecorder;
import net.minecraft.client.util.math.MatrixStack;
import net.minecraft.entity.Entity;
import net.minecraft.util.math.*;
import net.minecraft.world.BlockView;

/** Render a second world pass without changing the player's viewpoint or capturing their desktop. */
final class GameCamera extends Camera {
    private static final ExecutorService encoder=Executors.newSingleThreadExecutor(task->{
        Thread t=new Thread(task,"robot-camera-encoder");t.setDaemon(true);return t;
    });
    private static SimpleFramebuffer target;
    private static boolean busy;
    private static long retryAfter;
    private final RobotEntity robot;
    GameCamera(RobotEntity robot){this.robot=robot;}

    @Override public void update(BlockView world,Entity ignored,boolean third,boolean inverse,float dt){
        super.update(world,robot,false,false,dt);
        double h=robot.heading(),p=robot.tilt(),b=robot.bank();
        double x=.47*Math.cos(p)-.64*Math.sin(p)*Math.cos(b), y=-.64*Math.sin(b);
        double z=.47*Math.sin(p)+.64*Math.cos(p)*Math.cos(b);
        setPos(robot.getPos().add(Math.cos(h)*x-Math.sin(h)*y,robot.lift()+z,-Math.sin(h)*x-Math.cos(h)*y));
        setRotation(robot.getYaw(),(float)-Math.toDegrees(p));
    }
    private static byte[] encode(NativeImage image,boolean lossless)throws IOException{
        int w=image.getWidth(),h=image.getHeight();
        BufferedImage rgb=new BufferedImage(w,h,BufferedImage.TYPE_INT_RGB);
        int[] row=new int[w];
        for(int y=0;y<h;y++){
            for(int x=0;x<w;x++){
                int abgr=image.getColor(x,y);
                row[x]=Integer.reverseBytes(abgr)>>>8;
            }
            rgb.setRGB(0,y,w,1,row,0,w);
        }
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        if(lossless){
            if(!ImageIO.write(rgb,"png",out))throw new IOException("No PNG encoder");
            return out.toByteArray();
        }
        var writer=ImageIO.getImageWritersByFormatName("jpeg").next();
        try(var stream=new javax.imageio.stream.MemoryCacheImageOutputStream(out)){
            var params=writer.getDefaultWriteParam();
            params.setCompressionMode(ImageWriteParam.MODE_EXPLICIT);params.setCompressionQuality(.96f);
            writer.setOutput(stream);writer.write(null,new IIOImage(rgb,null,null),params);
        }finally{writer.dispose();}
        return out.toByteArray();
    }
}
