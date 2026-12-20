import { readFileSync, writeFileSync, renameSync } from 'node:fs'
import { createHmac, randomBytes } from 'node:crypto'
import { isIP } from 'node:net'

// Single systemd process. Reserve synchronously before opening a model stream.
export function reserve(ip, now=Date.now()){
  if(!isIP(ip))throw Error('Missing proxy IP')
  const file=process.env.STATE_DIRECTORY+'/quota.json'
  const day=new Date(now+28800000).toISOString().slice(0,10)
  let state
  try{state=JSON.parse(readFileSync(file,'utf8'))}
  catch(e){if(e.code!=='ENOENT')throw e}
  if(!state||state.day!==day)state={day,salt:randomBytes(24).toString('hex'),total:0,users:{}}
  const id=createHmac('sha256',state.salt).update(ip).digest('hex')
  const count=state.users[id]||0
  if(state.total>=100)return '全站今日 100 次提问已用完，明天再来吧。'
  if(count>=20)return '此 IP 今日 20 次提问已用完，明天再来吧。'
  state.total++
  state.users[id]=count+1
  writeFileSync(file+'.tmp',JSON.stringify(state),{mode:0o600})
  renameSync(file+'.tmp',file)
}
