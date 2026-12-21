// Synthetic geometry, not a reconstruction or an experimental result.
(() => {
  const canvas=document.getElementById('landscape');
  if (!canvas || !canvas.getContext('2d'))return;
  const c=canvas.getContext('2d');

  const {sin,cos,abs,pow,PI,max,min}=Math;
  let seed;
  const rnd=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
  const dark='#132e47',pine='#085d5e',jade='#1c9284',blue='#417b98',light='#92c8b8',copper='#ce6940';
  function draw(mesh){
    c.setTransform(2,0,0,2,0,0);
    c.clearRect(0,0,600,420);
    seed=1215;
    const project=(x,y,z)=>[307+.87*x-.49*z,303-y+.20*x+.355*z];
    function surface(f,nu,nv,col,alpha=.9,step=4){
      const points=[];
      for(let j=0;j<=nv;j++){
        let prev;
        for(let i=0;i<=nu;i++){
          let u=i/nu,v=j/nv;
          const p=f(u,v),q=project(...p);
          const ink=typeof col==='function'?col(u,v,p):col;
          if(mesh){
            c.lineWidth=.65;c.strokeStyle=ink;c.globalAlpha=alpha*.76;
            if(prev && j%step===0){c.beginPath();c.moveTo(...prev);c.lineTo(...q);c.stroke()}
            if(j && i%step===0){c.beginPath();c.moveTo(...points[i]);c.lineTo(...q);c.stroke()}
            prev=q;points[i]=q;
          }else{
            const size=.55+rnd()*1.25;
            c.fillStyle=ink;c.globalAlpha=alpha*(.4+.6*rnd());
            c.fillRect(q[0]+(rnd()-.5)*1.7,q[1]+(rnd()-.5)*1.7,size,size);
          }
        }
      }
    }
    // Mountain ridges in the distance.
    for(let layer=0;layer<3;layer++){
      for(let x=0;x<600;x+=1.5){
        const y=189+layer*22+25*sin(.027*x+layer*.7)+11*sin(.057*x+2*layer)+5*sin(.17*x)+rnd()*7;
        for(let n=0;n<42;n++){
          const t=rnd();
          c.fillStyle=layer===2?pine:blue;c.globalAlpha=(.19+layer*.07)*(1-t)*sin(PI*x/600);
          c.fillRect(x+rnd()*2,y+t*97,1.35,1.4);
        }
      }
    }
    const ground=(x,z)=>min(0,16-.27*Math.hypot(x,z)+8*sin(x*.041)*cos(z*.053)+4*sin(.113*x+.087*z));
    surface((u,v)=>{
      const angle=u*2*PI,rad=35+v*(188+21*sin(5*angle)+11*cos(7*angle));
      const x=rad*cos(angle),z=rad*sin(angle)*.70;
      return [x,ground(x,z),z];
    },595,122,(u,v,p)=>v>.83?light:p[2]>12?pine:jade,.70,7);
    // Conifers on a terraced slope. Each bough narrows towards the tip.
    function tree(x,z,h){
      const [sx,sy]=project(x,ground(x,z),z);
      c.strokeStyle=dark;c.lineWidth=1.1;c.globalAlpha=.58;c.beginPath();c.moveTo(sx,sy);c.lineTo(sx,sy-h);c.stroke();
      for(let i=1;i<19;i++){
        const spread=(.12+.009*i)*h*.73;
        const yy=sy-h+i*h*.043;
        for(let j=0;j<25;j++){
          let side=(rnd()-.5)*2,w=spread*(1-.42*rnd())*side;
          c.fillStyle=side<0?jade:pine;c.globalAlpha=.42+rnd()*.5;
          c.fillRect(sx+w,yy+abs(w)*.5+rnd()*3,1.7,1.9);
        }
      }
    }
    for(const [x,z,h] of [[-157,-35,87],[-126,16,110],[-100,48,63],[-161,69,96],[-195,45,47],[114,-34,76],[136,-51,109],[179,-26,70],[204,-35,50]])tree(x,z,h);
    function wall(r,y,h,color){
      for(let side=0;side<2;side++){
        const nu=Math.ceil(2*r),nv=max(3,Math.ceil(h));
        surface((u,v)=>side?[r,y+v*h,(u*2-1)*r]:[(2*u-1)*r,y+v*h,r],nu,nv,color,.96,4);
      }
    }
    for(let b=0;b<3;b++)wall(72-b*4,b*5,5,b===2?dark:blue);
    for(let level=0;level<4;level++){
      const r=51-level*6,base=15+level*54,edge=r+26;
      wall(r,base,33,(u,v)=>v>.93||v<.08?dark:abs(u*8-Math.round(u*8))<.14?copper:sin(u*PI*48)>.04?dark:'#98b9b5');
      wall(r+9,base,4,dark);
      for(let b=0;b<2;b++)wall(r+9,base+7+b*5,1,copper);
      for(let s=-1;s<=1;s+=2)for(let k=-2;k<=2;k++) {
        let x=s*r,z=k*r/2;
        surface((u,v)=>[x+u*3,base+v*34,z],4,35,copper,.95,2);
        surface((u,v)=>[z,base+v*34,x+u*3],4,35,copper,.95,2);
      }
      for(let side=0;side<4;side++){
        const a=side*PI/2;
        const roof=(u,v)=>{
          const d=edge*(1-v)+(level===3?0:r-9)*v;
          const t=2*u-1,lip=13*pow(abs(t),5)*pow(1-v,2);
          return [d*(cos(a)*t-sin(a)),base+30+lip+(level===3?42:26)*v*v+4*v,d*(sin(a)*t+cos(a))];
        };
        if(side<=1 || side===3)surface(roof,Math.round(edge*2.6),54,(u,v)=>v<.06?dark:side===0?pine:side===3?blue:jade,.96,4);
        for(const slope of [0,1])surface((u,v)=>{
          let q=roof(slope,u);q[1]+=v*4;return q;
        },66,5,dark,.99,2);
        surface((u,v)=>{let q=roof(u,0);q[1]+=v*3;return q},150,4,dark,.96,2);
      }
    }
    surface((u,v)=>{const r=1+3*pow(cos(v*26),6)*(1-v);return [r*cos(u*6.28),252+v*31,r*sin(u*6.28)]},14,44,dark,.93,2);
    for(const [x,z,h] of [[125,6,81],[130,54,66],[168,39,103],[-107,84,83],[-62,99,70],[102,88,54]])tree(x,z,h);
    c.globalAlpha=1;
  }
  const figure=canvas.closest('figure'), viewer=document.getElementById('scene-viewer');
  const zoom=figure.querySelector('.enlarge'), large=viewer.querySelector('canvas');
  const controls=document.querySelectorAll('[data-view]');
  const compact=matchMedia('(max-width: 880px)');
  function place(){
    if(compact.matches)document.getElementById('about').appendChild(figure);
    else document.querySelector('aside').appendChild(figure);
  }
  function enlarge(){
    const ctx=large.getContext('2d');
    ctx.clearRect(0,0,large.width,large.height);
    ctx.drawImage(canvas,0,0);
  }
  function render(mode){
    draw(mode==='mesh');
    if(viewer.open)enlarge();
    controls.forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.view===mode)));
  }
  controls.forEach(button=>button.onclick=()=>{
    if(button.getAttribute('aria-pressed')!=='true')render(button.dataset.view);
  });
  if(viewer.showModal){
    zoom.onclick=()=>{enlarge();viewer.showModal()};
    viewer.onclick=e=>{if(e.target===viewer)viewer.close()};
  }else{
    zoom.disabled=true;
  }
  place();
  compact.addListener(place);
  render('points');
  figure.hidden=false;
})();
