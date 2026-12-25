const find = selector => document.querySelector(selector)
const reduced = matchMedia('(prefers-reduced-motion: reduce)')
const password = find('#id_password')
if(password){
  password.placeholder = 'Enter your password'
  find('.reveal').onclick = event => {
    const hidden = password.type === 'password'
    password.type = hidden ? 'text' : 'password'
    event.currentTarget.setAttribute('aria-label',hidden ? 'Hide password' : 'Show password')
  }
}
const username = find('#id_username')
if(username) username.placeholder = 'Username or email'
const stage = find('.stage')
if(stage){
  const box = find('.parcel'), toggle = find('.pause'), orbit = find('.foreground')
  stage.tabIndex = 0
  stage.setAttribute('role','group')
  stage.setAttribute('aria-label','Rotate parcel using left and right arrow keys')
  let paused = reduced.matches, yaw = -37, target = yaw, tilt = -21, goal = tilt
  let drag = null, last = performance.now(), time = 0, frame
  function draw(now){
    const dt = Math.max(0, Math.min(now-last,48))
    last = now
    if(!paused && !drag) time += dt/1000
    const spring = paused ? 1 : 1-Math.exp(-dt/(drag ? 45 : 145))
    yaw += (target-yaw)*spring
    tilt += (goal-tilt)*spring
    const bob = Math.sin(time*1.42)
    const intro = reduced.matches || paused ? 0 : Math.exp(-time*4.6)
    box.style.transform = 'translateY('+(bob*3+intro*18)+'%) rotateZ('+(-6+2*Math.sin(time*.82))+'deg) rotateX('+(tilt+bob*2)+'deg) rotateY('+(yaw+Math.sin(time*.73)*12-intro*60)+'deg)'
    find('.shadow').style.opacity = .8+bob*.18
    cancelAnimationFrame(frame)
    if(!paused) frame = requestAnimationFrame(draw)
  }
  function update(){
    toggle.setAttribute('aria-label',paused?'Play animation':'Pause animation')
    toggle.querySelector('use').setAttribute('href',paused?'#play':'#pause')
    if(paused) orbit.pauseAnimations()
    else orbit.unpauseAnimations()
    draw(performance.now())
  }
  toggle.onclick=()=>{paused=!paused;update()}
  reduced.onchange=()=>{paused=reduced.matches;update()}
  stage.onpointerdown=e=>{
    stage.setPointerCapture(e.pointerId)
    drag={x:e.clientX,y:e.clientY,yaw:target}
  }
  stage.onpointermove=e=>{
    if(drag) target=drag.yaw+(e.clientX-drag.x)*.55
    else if(!paused && e.pointerType==='mouse') goal=-21+(e.clientY-stage.getBoundingClientRect().top-stage.clientHeight/2)*.025
    if(paused && drag) draw(performance.now())
  }
  stage.onlostpointercapture=()=>{drag=null;goal=-21}
  stage.onpointerleave=()=>{goal=-21}
  stage.onkeydown=e=>{
    if(!['ArrowRight','ArrowLeft'].includes(e.key))return
    e.preventDefault()
    target += e.key==='ArrowLeft'?-45:45
    draw(performance.now())
  }
  update()
}

for(const form of document.querySelectorAll('[data-price]')){
  const input=form.querySelector('[name=qty]')
  const stepper=document.createElement('div')
  stepper.className='stepper'
  input.before(stepper)
  stepper.append(input)
  const add=form.querySelector('button')
  const refresh=()=>{
    add.textContent=input.valueAsNumber>1?'Add · '+(input.valueAsNumber*Number(form.dataset.price)).toLocaleString('en-IN',{style:'currency',currency:'INR',minimumFractionDigits:0}):'+ Add to cart'
  }
  for(const delta of [-1,1]){
    const button=document.createElement('button')
    button.type='button'
    button.textContent=delta<0?'−':'+'
    button.setAttribute('aria-label',delta<0?'Decrease units':'Increase units')
    button.onclick=()=>{input.stepUp(delta);refresh()}
    delta<0?stepper.prepend(button):stepper.append(button)
  }
  input.oninput=refresh
  refresh()
}
for(const art of document.querySelectorAll('.art')){
  art.onpointermove = event=>{
    if(reduced.matches || event.pointerType!=='mouse')return
    const r=art.getBoundingClientRect()
    art.querySelector('img').style.transform='perspective(650px) rotateY('+((event.clientX-r.left)/r.width-.5)*24+'deg) rotateX('+(.5-(event.clientY-r.top)/r.height)*16+'deg) scale(1.08)'
  }
  art.onpointerleave=()=>{art.querySelector('img').style.transform=''}
}