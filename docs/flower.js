import * as T from './three.js'
const stage=document.querySelector('.stage')
const canvas=stage.querySelector('canvas')
const renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:true,preserveDrawingBuffer:true})
const scene=new T.Scene(), camera=new T.OrthographicCamera(-1.26,1.26,1.26,-1.26,.1,10)
camera.position.z=4
const mesh=new T.SphereGeometry(1,192,120)
const pos=mesh.attributes.position
for(let i=0;i<pos.count;i++){
 const x=pos.getX(i),y=pos.getZ(i),z=pos.getY(i),r=Math.hypot(x,y),a=Math.atan2(y,x)
 const lobe=Math.sin(5*a+.55)
 const scale=.98+.144*lobe*r*r
 pos.setXYZ(i,x*scale,y*scale,-z*(.57+.15*lobe*r*r-.43*Math.exp(-12*r*r)))
}
mesh.computeVertexNormals()
const material=new T.ShaderMaterial({
 vertexShader:`varying vec3 n; varying vec3 p;
 void main(){n=normalMatrix*normal;p=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
 fragmentShader:`varying vec3 n; varying vec3 p;
 void main(){
 vec3 N=normalize(n);vec3 R=reflect(vec3(0.,0.,-1.),N);
 float v=clamp(N.z,0.,1.);
 float rim=pow(1.-v,2.);
 float t=clamp(.48+.36*p.y-.19*p.x+.28*N.y,0.,1.);
 vec3 c=mix(vec3(.83,.025,.29),vec3(1.,.36,.53),smoothstep(.0,.54,t));
 c=mix(c,vec3(1.,.76,.55),smoothstep(.52,1.,t));
 c+=vec3(.07,.06,.25)*smoothstep(.2,.8,p.x);
 c*=1.-.51*exp(-9.*dot(p.xy,p.xy));
 c+=vec3(.26,.19,.23)*pow(max(0.,dot(N,normalize(vec3(-.4,.55,.8)))),7.);
 c+=vec3(.07,.23,.29)*smoothstep(.2,.95,-N.y);
 c=mix(c,vec3(1.,.77,.84),.76*rim);
 float k=dot(R,normalize(vec3(-.5,.65,.6)));
 c=mix(c,vec3(1.,.99,.94),.78*smoothstep(.925,.97,k)+.21*smoothstep(.97,.999,k));
 c+=vec3(.6,.65,.6)*pow(max(0.,dot(R,normalize(vec3(.7,-.6,.05)))),22.);
 c+=.35*pow(max(0.,dot(R,normalize(vec3(-.65,-.3,-.7)))),10.);
 gl_FragColor=vec4(c,1.);
 }`})
const flower=new T.Mesh(mesh,material)
scene.add(flower)
let x=0,y=0,live=true,frame,prev=0
stage.onpointermove=e=>{
 const box=canvas.getBoundingClientRect()
 x=(e.clientX-box.left)/box.width-.5
 y=(e.clientY-box.top)/box.height-.5
}
stage.onpointerleave=()=>{x=y=0}
function draw(t){
 if(!live)return
 frame=requestAnimationFrame(draw)
 if(t-prev<32)return
 prev=t
 const f=t*.001
 flower.rotation.x+=(.12*Math.sin(f*1.45)+y*.55-flower.rotation.x)*.1
 flower.rotation.y+=(.21*Math.cos(f)+x*.65-flower.rotation.y)*.1
 flower.rotation.z=.13*Math.sin(f*.9)
 flower.scale.setScalar(1+.018*Math.sin(f*2)+(stage.matches(':hover')?.03:0))
 flower.position.y=.036*Math.sin(f*1.8)
 renderer.render(scene,camera)
 canvas.style.opacity=1
 stage.classList.add('ready')
}
renderer.setSize(960,960,false)
new IntersectionObserver(([entry])=>{
 cancelAnimationFrame(frame)
 live=entry.isIntersecting
 if(live)frame=requestAnimationFrame(draw)
}).observe(stage)

