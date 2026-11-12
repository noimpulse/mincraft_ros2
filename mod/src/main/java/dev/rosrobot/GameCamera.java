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
    static void register(){
        ClientPlayNetworking.registerGlobalReceiver(CameraLink.REQUEST,(client,handler,buf,reply)->{
            UUID id=buf.readUuid();int entity=buf.readInt();long tick=buf.readLong();boolean lossless=buf.readBoolean();
            client.execute(()->{
                if(client.world==null || client.player==null || busy || System.nanoTime()<retryAfter)return;
                if(!(client.world.getEntityById(entity) instanceof RobotEntity r) || !id.equals(r.getUuid()))return;
                try{capture(client,r,tick,lossless);}
                catch(RuntimeException ex){
                    retryAfter=System.nanoTime()+10_000_000_000L;
                    RosRobotMod.LOG.warn("Robot camera render failed; using server camera",ex);
                }
            });
        });
    }
    private static void capture(MinecraftClient c,RobotEntity robot,long tick,boolean lossless){
        var renderer=c.gameRenderer;
        var original=c.framebuffer;
        double scale=Math.min(1,Math.min(1920.0/original.textureWidth,1080.0/original.textureHeight));
        int w=(int)Math.round(original.textureWidth*scale),h=(int)Math.round(original.textureHeight*scale);
        if(w<2 || h<2)return;
        if(target==null)target=new SimpleFramebuffer(w,h,true,MinecraftClient.IS_SYSTEM_MAC);
        else if(target.textureWidth!=w || target.textureHeight!=h)target.resize(w,h,MinecraftClient.IS_SYSTEM_MAC);
        var previous=renderer.camera;
        var entity=c.cameraEntity;
        var hit=c.crosshairTarget;
        var selected=c.targetedEntity;
        var handler=c.getNetworkHandler();
        var id=robot.getUuid();
        var camera=new GameCamera(robot);
        NativeImage image;
        double fov;
        try{
            c.framebuffer=target;c.cameraEntity=robot;renderer.camera=camera;
            renderer.setRenderHand(false);renderer.setBlockOutlineEnabled(false);
            target.clear(MinecraftClient.IS_SYSTEM_MAC);target.beginWrite(true);
            camera.update(c.world,robot,false,false,1);
            fov=renderer.getFov(camera,1,true);
            MatrixStack view=new MatrixStack();
            view.multiply(RotationAxis.POSITIVE_Z.rotation(-robot.bank()));
            renderer.renderWorld(1,System.nanoTime(),view);
            image=ScreenshotRecorder.takeScreenshot(target);
        }finally{
            renderer.camera=previous;c.cameraEntity=entity;c.crosshairTarget=hit;c.targetedEntity=selected;
            renderer.setRenderHand(true);renderer.setBlockOutlineEnabled(true);
            c.framebuffer=original;original.beginWrite(true);
        }
        busy=true;
        encoder.execute(()->{
            try(image){
                byte[] bytes=encode(image,lossless);
                if(bytes.length<=CameraLink.LIMIT)c.execute(()->{
                    if(c.getNetworkHandler()!=handler)return;
                    for(int i=0;i<bytes.length;i+=CameraLink.CHUNK){
                        int end=Math.min(i+CameraLink.CHUNK,bytes.length);
                        var buf=PacketByteBufs.create();
                        buf.writeUuid(id);buf.writeLong(tick);buf.writeInt(i);buf.writeDouble(fov);
                        buf.writeBoolean(lossless);buf.writeBoolean(end==bytes.length);
                        buf.writeByteArray(java.util.Arrays.copyOfRange(bytes,i,end));
                        ClientPlayNetworking.send(CameraLink.PART,buf);
                    }
                });
            }catch(IOException|RuntimeException ex){RosRobotMod.LOG.warn("Camera encoding failed",ex);}
            finally{c.execute(()->busy=false);}
        });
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
