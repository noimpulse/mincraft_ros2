package dev.rosrobot;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keybinding.v1.KeyBindingHelper;
import net.fabricmc.fabric.api.client.rendering.v1.EntityRendererRegistry;
import net.minecraft.client.*;
import net.minecraft.client.option.*;
import net.minecraft.client.util.InputUtil;
import net.minecraft.client.render.*;
import net.minecraft.client.render.entity.*;
import net.minecraft.client.util.math.MatrixStack;
import net.minecraft.text.Text;
import net.minecraft.util.Identifier;
import net.minecraft.util.math.RotationAxis;
import org.lwjgl.glfw.GLFW;

public final class RobotClient implements ClientModInitializer {
    private RobotEntity camera;
    private Perspective previous;
    @Override public void onInitializeClient() {
        net.fabricmc.fabric.api.client.model.loading.v1.ModelLoadingPlugin.register(ctx ->
            ctx.modifyModelAfterBake().register((model,info)->{
                if(model==null || info.id()==null || !"rosrobot".equals(info.id().getNamespace()))return model;
                String path=info.id().getPath();
                if(model instanceof RampModel)return model;
                if(path.equals("ramp") && info.id() instanceof net.minecraft.client.util.ModelIdentifier id){
                    var variant=java.util.regex.Pattern.compile("facing=(north|south|east|west),part=([0-3])").matcher(id.getVariant());
                    if(variant.matches())return RampModel.bake(model,net.minecraft.util.math.Direction.byName(variant.group(1)),Integer.parseInt(variant.group(2)));
                }
                if(!path.startsWith("block/ramp_"))return model;
                String[] parts=path.split("_");
                return RampModel.bake(model,net.minecraft.util.math.Direction.byName(parts[1]),Integer.parseInt(parts[2]));
            }));
        GameCamera.register();
        EntityRendererRegistry.register(RosRobotMod.ROBOT,Renderer::new);
        var key=KeyBindingHelper.registerKeyBinding(new KeyBinding("key.rosrobot.camera",InputUtil.Type.KEYSYM,GLFW.GLFW_KEY_R,"category.rosrobot"));
        ClientTickEvents.END_CLIENT_TICK.register(client->{
            if(camera!=null && (client.world==null || camera.isRemoved() || client.player==null))exit(client);
            while(key.wasPressed()) {
                if(camera!=null) { exit(client); continue; }
                if(client.world==null || client.player==null)continue;
                RobotEntity nearest=null;double best=24*24;
                for(var r:client.world.getEntitiesByClass(RobotEntity.class,client.player.getBoundingBox().expand(24),r->true)) {
                    double d=r.squaredDistanceTo(client.player);if(d<best) { best=d;nearest=r; }
                }
                if(nearest!=null) {
                    previous=client.options.getPerspective();camera=nearest;
                    client.options.setPerspective(Perspective.FIRST_PERSON);client.setCameraEntity(camera);
                    client.player.sendMessage(Text.literal("Robot FPV | R: exit | control from ROS / Studio"),true);
                } else client.player.sendMessage(Text.literal("No robot within 24 blocks"),true);
            }
        });
    }
    private void exit(MinecraftClient c) { c.setCameraEntity(c.player);if(previous!=null)c.options.setPerspective(previous);camera=null; }
    private static final class Renderer extends EntityRenderer<RobotEntity> {
        private static final Identifier TEX=new Identifier("rosrobot","textures/entity/white.png");
        Renderer(EntityRendererFactory.Context c) { super(c);shadowRadius=.6f; }
        private void vertex(MatrixStack m,VertexConsumer v,int l,float x,float y,float z,int color,float nx,float ny,float nz) {
            var e=m.peek();v.vertex(e.getPositionMatrix(),x,y,z).color((color>>16)&255,(color>>8)&255,color&255,255)
                .texture(0,0).overlay(OverlayTexture.DEFAULT_UV).light(l).normal(e.getNormalMatrix(),nx,ny,nz).next();
        }
        private void quad(MatrixStack m,VertexConsumer v,int l,int c,float nx,float ny,float nz,float... p) {
            for(int i=0;i<12;i+=3)vertex(m,v,l,p[i],p[i+1],p[i+2],c,nx,ny,nz);
        }
        private void box(MatrixStack m,VertexConsumer v,int l,int c,float x,float y,float z,float a,float b,float d) {
            float X=x+a/2,Y=y+b/2,Z=z+d/2;x-=a/2;y-=b/2;z-=d/2;
            quad(m,v,l,c,0,1,0,x,Y,z,X,Y,z,X,Y,Z,x,Y,Z);
            quad(m,v,l,c,0,-1,0,x,y,z,x,y,Z,X,y,Z,X,y,z);
            quad(m,v,l,c,1,0,0,X,y,z,X,y,Z,X,Y,Z,X,Y,z);
            quad(m,v,l,c,-1,0,0,x,y,z,x,Y,z,x,Y,Z,x,y,Z);
            quad(m,v,l,c,0,0,1,x,y,Z,x,Y,Z,X,Y,Z,X,y,Z);
            quad(m,v,l,c,0,0,-1,x,y,z,X,y,z,X,Y,z,x,Y,z);
        }
        private void wheel(MatrixStack m,VertexConsumer v,int l,float phase) {
            m.multiply(RotationAxis.POSITIVE_Z.rotation(-phase));
            for(int i=0;i<20;i++) {
                double a=i*2*Math.PI/20,b=(i+1)*2*Math.PI/20;
                float x=(float)Math.cos(a)*.2f,y=(float)Math.sin(a)*.2f,X=(float)Math.cos(b)*.2f,Y=(float)Math.sin(b)*.2f;
                quad(m,v,l,i%2==0?0x202831:0x34404b,(float)Math.cos(a),(float)Math.sin(a),0,x,y,-.09f,X,Y,-.09f,X,Y,.09f,x,y,.09f);
                for(float side:new float[]{-.091f,.091f})quad(m,v,l,i%5==0?0x32c8c0:0x596573,0,0,Math.signum(side),0,0,side,x*.7f,y*.7f,side,X*.7f,Y*.7f,side,0,0,side);
            }
            box(m,v,l,0xb7cad8,0,0,0,.10f,.10f,.20f);
        }
        @Override public void render(RobotEntity r,float yaw,float delta,MatrixStack m,VertexConsumerProvider provider,int light) {
            if(MinecraftClient.getInstance().getCameraEntity()==r && (MinecraftClient.getInstance().gameRenderer.getCamera() instanceof GameCamera || MinecraftClient.getInstance().options.getPerspective()==Perspective.FIRST_PERSON))return;
            VertexConsumer v=provider.getBuffer(RenderLayer.getEntityCutoutNoCull(TEX));m.push();m.multiply(RotationAxis.POSITIVE_Y.rotationDegrees(-yaw-90));
            m.translate(0,r.lift(),0);
            m.multiply(RotationAxis.POSITIVE_Z.rotation(r.tilt()));
            m.multiply(RotationAxis.POSITIVE_X.rotation(r.bank()));
            box(m,v,light,0x202b3a,0,.32f,0,1.21f,.18f,.69f);
            box(m,v,light,0x192331,.40f,.60f,0,.13f,.16f,.19f);
            box(m,v,light,0x419ee5,.468f,.64f,0,.01f,.08f,.08f);
            box(m,v,light,0x090f17,.476f,.64f,0,.01f,.045f,.045f);
            float sensorX = Reflectance.FORWARD, aperture = Reflectance.HEIGHT;
            box(m,v,light,0x8497a4,sensorX-.055f,aperture+.09f,0,.19f,.045f,.055f);
            box(m,v,light,0xf5aa39,sensorX,aperture+.05f,0,.13f,.08f,.16f);
            box(m,v,light,0x172232,sensorX,aperture+.014f,0,.11f,.022f,.14f);
            box(m,v,15728880,0xee365c,sensorX,aperture+.003f,0,.045f,.006f,.045f);
            box(m,v,light,0x287d88,-.03f,.45f,0,.82f,.18f,.60f);
            box(m,v,light,0x4ce1cf,0,.55f,0,.76f,.025f,.52f);
            box(m,v,light,0x151d2b,.12f,.60f,0,.38f,.10f,.40f);
            for(float s:new float[]{-.31f,.31f}) {
                box(m,v,light,0x182331,0,.43f,s,.98f,.05f,.055f);
                box(m,v,light,0x8298a8,.36f,.24f,s,.07f,.07f,.22f);box(m,v,light,0x8298a8,-.36f,.24f,s,.07f,.07f,.22f);
            }
            for(int i=0;i<4;i++) { m.push();m.translate(i<2?.36:-.36,.20,i%2==0?-.42:.42);wheel(m,v,light,r.phase(i));m.pop(); }
            box(m,v,light,0x151d2b,.61f,.28f,0,.09f,.10f,.96f);box(m,v,light,0x151d2b,-.61f,.28f,0,.09f,.10f,.96f);
            for(float s:new float[]{-.22f,.22f}) {
                box(m,v,light,0x151d2b,.46f,.46f,s,.12f,.15f,.15f);
                box(m,v,r.headlights()?15728880:light,r.headlights()?0xfff4bb:0x8f9da4,.53f,.46f,s,.02f,.10f,.11f);
                box(m,v,light,0xc43143,-.49f,.42f,s,.025f,.08f,.12f);
            }
            box(m,v,light,0x8298a8,-.14f,.69f,0,.06f,.30f,.06f);
            m.push();m.translate(-.14,.84,0);m.multiply(RotationAxis.POSITIVE_Y.rotation((r.age+delta)*.12f));
            box(m,v,light,0x1c2938,0,0,0,.24f,.10f,.24f);box(m,v,15728880,0x36e0bb,0,.01f,0,.25f,.025f,.25f);m.pop();
            m.pop();super.render(r,yaw,delta,m,provider,light);
        }
        @Override public Identifier getTexture(RobotEntity r) { return TEX; }
    }
}
