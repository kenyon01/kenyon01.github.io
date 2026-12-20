import http from 'node:http'
import { randomBytes } from 'node:crypto'
import { answer } from './agent.mjs'
import { reserve } from './quota.mjs'
import { readFileSync } from 'node:fs'

const origin='https://qingyan.cc'
const sessions=new Map()
const id=()=>randomBytes(24).toString('hex')
const cookie='__Host-blogpi'
const keyFor=req=>req.headers.cookie?.split('; ').find(x=>x.startsWith(cookie+'='))?.slice(cookie.length+1)
const repo='kenyon01/blog-private'
const login=readFileSync('./login.html','utf8')
const secure='; Path=/; Secure; HttpOnly; SameSite=Strict'
let active=0,attempts=0
setInterval(()=>{
  attempts=0
  for(const [key,s] of sessions) if(s.until<Date.now()) sessions.delete(key)
},60000).unref()
function github(token,path,body){
  return fetch('https://api.github.com/'+path,{
    method:body?'PUT':'GET',redirect:'error',signal:AbortSignal.timeout(15000),
    headers:{Authorization:'Bearer '+token,'User-Agent':'qingyan-blog-pi','Content-Type':'application/json'},
    body:body?JSON.stringify(body):undefined
  })
}
http.createServer(async(req,res)=>{
  res.setHeader('Cache-Control','no-store')
  res.setHeader('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'")
  res.setHeader('Referrer-Policy','no-referrer')
  const send=(status,data,html=false)=>{
    res.writeHead(status,{'Content-Type':html?'text/html; charset=utf-8':'application/json; charset=utf-8'})
    res.end(html?data:JSON.stringify(data))
  }
  const error=(status,message)=>send(status,{error:message})
  const path=req.url
  if(req.method==='GET' && path==='/blog-pi/login') return send(200,login,true)
  const chat=path==='/blog-pi/chat'
  const publicHost=chat&&req.headers.host==='43.134.239.33'&&req.headers.origin==='http://43.134.239.33'
  if(req.method!=='POST'||(!publicHost&&req.headers.origin!==origin))return error(403,'请从博客页面操作')
  const key=keyFor(req), session=sessions.get(key)
  const signing=path==='/blog-pi/login'
  const owner=!publicHost&&session&&session.until>Date.now()
  if(!signing&&!owner&&(!chat||req.headers['x-pi-owner']==='1'))return error(401,'请先连接站主账号')
  if(signing && ++attempts>30)return error(429,'请稍后再试')
  if(active>=5)return error(429,'服务忙，请稍后再试')
  active++
  try{
    let raw=''
    req.setEncoding('utf8')
    for await(const chunk of req){
      raw+=chunk
      if(raw.length>120000)return error(413,'内容太长，请缩短选区')
    }
    if(signing){
      const token=new URLSearchParams(raw).get('token')?.trim()
      if(!/^[a-zA-Z0-9_]{20,256}$/.test(token))return send(400,'令牌格式错误，请返回重试。',true)
      const r=await github(token,'user')
      if(!r.ok || (await r.json()).id!==49362778)return send(403,'无法验证站主，请返回检查 GitHub 令牌。',true)
      const sid=id()
      sessions.delete(key)
      sessions.set(sid,{token,until:Date.now()+1800000})
      res.setHeader('Set-Cookie',cookie+'='+sid+secure+'; Max-Age=1800')
      return send(200,'<meta name="viewport" content="width=device-width"><p>已连接站主账号，有效期 30 分钟。请关闭此标签页，回到原文继续对话。</p>',true)
    }
    if(req.headers['content-type']!=='application/json')return error(415,'需要 JSON')
    const data=JSON.parse(raw)
    if(path==='/blog-pi/logout'){
      sessions.delete(key)
      res.setHeader('Set-Cookie',cookie+'='+secure+'; Max-Age=0')
      return send(200,{})
    }
    if(path==='/blog-pi/status')return send(200,{ok:true})
    if(chat){
      const {question,context,history}=data
      if(typeof question!=='string'||!question.trim()||question.length>4000||
        typeof context!=='string'||context.length>32000||typeof history!=='string'||history.length>12000)
        return error(400,'请缩短问题或选区')
      if(owner&&session.busy)return error(409,'请等待上一条回复')
      const limit=reserve(req.headers['x-pi-address'])
      if(limit)return error(429,limit+'（北京时间零点重置）')
      if(owner)session.busy=true
      const controller=new AbortController()
      res.on('close',()=>controller.abort())
      res.writeHead(200,{'Content-Type':'application/x-ndjson; charset=utf-8'})
      const emit=obj=>res.write(JSON.stringify(obj)+'\n')
      emit({start:true})
      try{
        const result=await answer({question,context:context.slice(0,owner?32000:16000),history},
          !!owner,delta=>emit({delta}),controller.signal)
        emit({done:true,...result})
      }catch{emit({error:'DeepSeek 暂时没有完成回答，请稍后重试。'})}
      finally{if(owner)session.busy=false;res.end()}
      return
    }
    if(path==='/blog-pi/preview'){
      const {title,body}=data
      if(typeof title!=='string'||!title.trim()||title.length>120||/[\u0000-\u001f\u007f-\u009f\u2028\u2029]/.test(title)||
        typeof body!=='string'||!body.trim()||body.length>80000)return error(400,'请检查标题及正文长度')
      const date=new Date(Date.now()+28800000).toISOString().slice(0,10)
      const file='_posts/'+date+'-pi-'+id().slice(0,12)+'.md'
      const content=['---','layout: post','title: '+JSON.stringify(title),'date: '+date,'topic: general','published: false','visibility: private','---','',body].join('\n')
      const nonce=id()
      session.preview={file,content,nonce}
      return send(200,{repo,file,content,nonce})
    }
    if(path==='/blog-pi/commit'){
      const p=session.preview
      if(!p||p.nonce!==data.nonce)return error(409,'预览已失效，请重新预览')
      delete session.preview
      const r=await github(session.token,'repos/'+repo+'/contents/'+p.file,{
        message:'保存 Pi 博客草稿',branch:'main',content:Buffer.from(p.content).toString('base64')})
      if(r.status!==201)return error(403,'提交未确认，请检查仓库与 Contents 写权限后再试')
      return send(200,{url:'https://github.com/'+repo+'/blob/main/'+p.file})
    }
    return error(404,'未知操作')
  }catch(e){return error(502,'请求未完成，请检查网络或稍后重试。提交超时时请先检查仓库。')}
  finally{active--}
}).listen(8097,'127.0.0.1')
