const {chromium}=require("playwright"),fs=require("fs")
const url=process.env.TEST_URL
;(async()=>{
const b=await chromium.launch()
try{
let p=await b.newPage({ignoreHTTPSErrors:true,viewport:{width:1440,height:960}})
let other=await b.newPage({ignoreHTTPSErrors:true})
for(const x of [p,other]){
 await x.goto(url)
 await x.locator('input').first().fill('admin')
 await x.locator('input[type=password]').fill(process.env.R1_PASS)
 const login=x.waitForResponse(r=>r.url().endsWith('/api/v1/sessions')&&r.request().method()==='POST')
 await x.locator('button[type=submit]').click()
 console.log("login",(await login).status())
 x.csrf=(await login).headers()['x-csrf-token']
 await x.locator('main.app-main').waitFor()
}
let proj=await p.request.get(url+'/api/v1/project')
console.log("project",proj.status())
let hash=(await proj.json()).base_digest
const target='/api/v1/admin/runtime/tasks?farm=simulation&table=task_collector&hash='+hash
p.on('response',r=>{if(r.url().includes('/runtime/')) console.log('UI',new URL(r.url()).pathname,r.status(),r.headers()['x-request-id'])})
await p.goto(url+'/#/admin/TaskConfig')
await p.waitForTimeout(1300)
for(const width of [1440,390]){
 await p.setViewportSize({width,height:900})
 await p.waitForTimeout(500)
 console.log('layout',width,await p.evaluate(()=>document.documentElement.scrollWidth))
 await p.screenshot({path:process.env.OUT+'/'+width+'.png'})
}
console.log('drawers', await p.locator('.el-drawer:visible').count())
fs.writeFileSync(process.env.OUT+'/view.txt',await p.locator('body').innerText())
const get=()=>p.evaluate(async path=>{const r=await fetch(path);return [r.status,await r.json()]},target)
const [status,data]=await get()
console.log('tasks',status,JSON.stringify(data).slice(0,600))
fs.writeFileSync(process.env.OUT+'/task.json',JSON.stringify(data))
const cp=require('child_process'),id=process.env.COLLECTOR
try{
 const view=async(label)=>{await p.waitForTimeout(900); console.log('PAGE91',label,p.url(),(await p.locator('body').innerText()).replace(/\s+/g,' ').slice(-1100))}
 await p.setViewportSize({width:1440,height:900})
 await p.goto(url+'/#/admin/TaskConfig/evaluation');await view('admin')
 const tv=await p.request.get(url+target.replace('task_collector','task_evaluation'))
 console.log('EEADMIN',tv.status(),(await tv.text()).slice(0,1000))
 await p.goto(url+'/#/energy/EnergyResults');await view('fleet')
 for(let label of ['近半年','近1月','近1周','近一年']){
  let q=p.getByText(label,{exact:true}).first()
  if(await q.isVisible()){await q.click({timeout:1800});await view(label)}
 }
 const exportBtn=p.getByText('导出筛选结果',{exact:false}).first()
 if(await exportBtn.isVisible()&&await exportBtn.isEnabled()){
  const x=p.waitForEvent('download',{timeout:4500}).catch(()=>null)
  await exportBtn.click({timeout:1600});const download=await x
  if(download)console.log("EXPORTED",fs.statSync(await download.path()).size)
 }
 for(let selector of ['.breakdown button','.units button','.el-table__body tr']){
  let q=(selector==='.units button'?p.locator(selector).filter({hasText:'WTG_ADS_SIM'}):p.locator(selector)).first()
  if(await q.isVisible()){await q.click({timeout:1800});await view(selector)}
 }
 const ref=p.getByText("加载参考曲线",{exact:true});if(await ref.isVisible()){await ref.click({timeout:1900});await p.waitForTimeout(4200);await view("reference")}
 await p.screenshot({path:process.env.OUT+'/event.png'})
 console.log('TRACE', (await p.locator('body').innerText()).slice(-700))
}catch(e){console.log('UI91',e.message)}
}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1})
